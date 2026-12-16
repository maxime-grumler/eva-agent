"""Extract the 10 metrics for one company with one LLM call, then validate in Python."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import psycopg

from eva_agent import llm
from eva_agent.config import MetricDefinition, load_metrics
from eva_agent.extract.schema import OUTPUT_SCHEMA, ExtractionOutput, MetricValue
from eva_agent.extract.validate import build_value, plausibility
from eva_agent.ingest.store import latest_report_id, search

RESULTS_DIR = Path(__file__).resolve().parents[3] / "data" / "results"


@dataclass
class ReportContext:
    """What the model sees and what validation checks against."""

    pages: dict[int, str]
    statement_values: dict[int, dict[int, set[float]]]
    statement_kind: dict[int, str]
    statement_rows_text: dict[int, str]


def load_context(conn: psycopg.Connection, company: str) -> ReportContext:
    report_id = latest_report_id(conn, company)
    pages = dict(
        conn.execute("SELECT number, text FROM pages WHERE report_id = %s", (report_id,)).fetchall()
    )
    values: dict[int, dict[int, set[float]]] = {}
    kind: dict[int, str] = {}
    rows_text: dict[int, list[str]] = {}
    for statement, page, label, notes, year, value, source in conn.execute(
        "SELECT statement, page, label, notes, year, value, source_text FROM statement_rows"
        " WHERE report_id = %s ORDER BY id",
        (report_id,),
    ):
        values.setdefault(page, {}).setdefault(year, set()).add(abs(value))
        kind[page] = statement
        lines = rows_text.setdefault(page, [])
        if source not in lines:
            lines.append(source)
    return ReportContext(
        pages=pages,
        statement_values=values,
        statement_kind=kind,
        statement_rows_text={p: "\n".join(lines) for p, lines in rows_text.items()},
    )


def select_pages(
    conn: psycopg.Connection,
    company: str,
    ctx: ReportContext,
    definitions: dict[str, MetricDefinition],
    per_metric: int = 4,
    limit: int = 36,
) -> list[int]:
    """Primary statement pages first, then the best search hits per metric.

    Metrics that live in the notes get more hits and also the page after each hit, because
    note tables often continue on the next page (SAP's financial debt table starts on 271
    and ends on 272).
    """
    chosen: list[int] = sorted(ctx.statement_kind)
    ranked: list[list[int]] = []
    for name, d in definitions.items():
        in_notes = d.statement == "notes"
        deep = in_notes or name == "rd_expense"  # often only in a note, worth more hits
        query = f"{name.replace('_', ' ')}: {d.definition} {' '.join(d.labels)}"
        hits = search(
            conn, company, query, k=per_metric * 2 if deep else per_metric, keywords=d.labels
        )
        pages: list[int] = []
        for hit in hits:
            for page in [hit.page, hit.page + 1] if in_notes else [hit.page]:
                if page in ctx.pages and page not in pages:
                    pages.append(page)
        ranked.append(pages)
    # Round robin over metrics, so every metric gets its best pages before any gets its fifth.
    for rank in range(max(map(len, ranked), default=0)):
        for pages in ranked:
            if rank < len(pages) and pages[rank] not in chosen and len(chosen) < limit:
                chosen.append(pages[rank])
    return sorted(chosen)


SYSTEM = """You extract financial metrics from an annual report for a value analysis.

Rules:
- Use only the pages provided. Never estimate, infer or recall numbers from memory.
- For every metric and every fiscal year requested, return one item.
- Copy numbers exactly as printed (keep thousands separators, decimals and minus signs) into
  `value_as_printed`. Do not convert, round, change signs or add numbers yourself.
- If a metric is the sum of printed parts (for example current plus non-current), return each
  part as its own component. The sum is calculated afterwards.
- `source_text` must be copied verbatim from the cited page: the table row or the sentence
  containing the number, at most 200 characters.
- Choose the column of the right fiscal year. Tables can list the older year first.
- Make sure income statement metrics come from the income statement and balance sheet
  metrics from the balance sheet, even when line items share a name.
- If a metric is not on the pages, set `found` to false, leave `components` empty and say why
  in `comment`.
- `unit` is the unit as printed, for example "€ millions".

Metric definitions:
{definitions}
"""


def _definitions_text(definitions: dict[str, MetricDefinition]) -> str:
    return "\n".join(
        f"- {name} ({d.statement}): {d.definition} Typical labels: {', '.join(d.labels)}."
        for name, d in definitions.items()
    )


def _page_block(number: int, ctx: ReportContext) -> str:
    text = ctx.pages[number]
    rows = ctx.statement_rows_text.get(number)
    if rows:
        text += f"\n\n[Table rows of this page, one printed row per line]\n{rows}"
    return f'<page number="{number}">\n{text}\n</page>'


def build_request(
    conn: psycopg.Connection, company: str, years: list[int]
) -> tuple[str, str, list[int]]:
    """System prompt, user message and the pages sent. The same request is used with the API
    and in offline mode, so results are comparable."""
    definitions = load_metrics()
    ctx = load_context(conn, company)
    page_numbers = select_pages(conn, company, ctx, definitions)
    pages_text = "\n\n".join(_page_block(n, ctx) for n in page_numbers)
    user = (
        f"Fiscal years: {', '.join(map(str, years))}. Metrics: {', '.join(definitions)}.\n\n"
        f"{pages_text}"
    )
    return SYSTEM.format(definitions=_definitions_text(definitions)), user, page_numbers


def validate_output(
    conn: psycopg.Connection, company: str, years: list[int], raw: dict
) -> list[MetricValue]:
    """Parse, sum and check a model answer. Works the same for every model and provider."""
    definitions = load_metrics()
    ctx = load_context(conn, company)
    output = ExtractionOutput.model_validate(raw)
    validation_pages = {
        n: t + "\n" + ctx.statement_rows_text.get(n, "") for n, t in ctx.pages.items()
    }
    values = [
        build_value(
            item,
            definitions[item.metric],
            validation_pages,
            ctx.statement_values,
            ctx.statement_kind,
            {n: rows.splitlines() for n, rows in ctx.statement_rows_text.items()},
        )
        for item in output.values
        if item.metric in definitions and item.year in years
    ]
    for (metric, year), extra in plausibility(values).items():
        for v in values:
            if v.metric == metric and v.year == year:
                v.issues = sorted(set(v.issues + extra))
    seen = {(v.metric, v.year) for v in values}
    for name in definitions:
        for year in years:
            if (name, year) not in seen:
                values.append(MetricValue(name, year, None, "", None, "", [], ["not_returned"]))
    return values


def extract_company(
    conn: psycopg.Connection,
    company: str,
    years: list[int],
    client=None,
    usage: llm.Usage | None = None,
) -> tuple[list[MetricValue], llm.Usage, list[int]]:
    system, user, page_numbers = build_request(conn, company, years)
    usage = usage or llm.Usage(model=llm.model())
    client = client or llm.make_client()
    response = llm.create(
        client,
        usage,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
    )
    values = validate_output(conn, company, years, llm.response_json(response))
    return values, usage, page_numbers


def save(
    conn: psycopg.Connection,
    company: str,
    values: list[MetricValue],
    usage: llm.Usage,
    pages: list[int],
    kind: str = "extraction",
    details: dict | None = None,
) -> int:
    run_id = conn.execute(
        "INSERT INTO runs (kind, company, model, input_tokens, output_tokens, cost_usd, details)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (
            kind,
            company,
            usage.model,
            usage.input_tokens + usage.cache_read_tokens + usage.cache_write_tokens,
            usage.output_tokens,
            usage.cost_usd,
            json.dumps({"pages_sent": pages, **usage.to_dict(), **(details or {})}),
        ),
    ).fetchone()[0]
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO metrics (run_id, company, metric, year, value, unit, page, source_text, valid, issues)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    run_id,
                    company,
                    v.metric,
                    v.year,
                    v.value,
                    v.unit,
                    v.page,
                    v.source_text,
                    v.valid,
                    json.dumps(v.issues),
                )
                for v in values
            ],
        )
    out = RESULTS_DIR / "extraction" / f"{company}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "company": company,
                "run_id": run_id,
                "usage": usage.to_dict(),
                "pages_sent": pages,
                "values": [
                    {
                        **asdict(v),
                        "components": [c.model_dump() for c in v.components],
                        "valid": v.valid,
                    }
                    for v in sorted(values, key=lambda v: (v.metric, -v.year))
                ],
            },
            indent=2,
        )
    )
    return run_id


def latest_values(conn: psycopg.Connection, company: str, valid_only: bool = True) -> list[dict]:
    """Values of the newest extraction run, as dicts."""
    run = conn.execute(
        "SELECT id FROM runs WHERE company = %s AND kind = 'extraction' ORDER BY id DESC LIMIT 1",
        (company,),
    ).fetchone()
    if run is None:
        return []
    rows = conn.execute(
        "SELECT metric, year, value, unit, page, source_text, valid, issues FROM metrics"
        " WHERE run_id = %s" + (" AND valid" if valid_only else ""),
        (run[0],),
    ).fetchall()
    keys = ["metric", "year", "value", "unit", "page", "source_text", "valid", "issues"]
    return [dict(zip(keys, r, strict=True)) for r in rows]
