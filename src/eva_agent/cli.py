"""Command line: eva <command>. Commands marked (API) call Claude and cost money."""

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "data" / "results"
MEMOS = ROOT / "reports"


def _companies(selected: str | None) -> dict:
    from eva_agent.config import load_companies

    companies = load_companies()
    if selected:
        if selected not in companies:
            sys.exit(f"unknown company {selected}; choose from {', '.join(companies)}")
        return {selected: companies[selected]}
    return companies


def _source(name: str, conn=None):
    from eva_agent.sources import ExtractionSource, GoldSource

    return GoldSource() if name == "gold" else ExtractionSource(conn)


def cmd_init_db(args) -> None:
    from eva_agent.db import connect, init_schema

    with connect() as conn:
        init_schema(conn)
    print("schema ready")


def cmd_ingest(args) -> None:
    from eva_agent.db import connect, init_schema
    from eva_agent.ingest.store import ingest

    with connect() as conn:
        init_schema(conn)
        for key, c in _companies(args.company).items():
            pdf = ROOT / "data" / "raw" / c.report_file
            if not pdf.exists():
                print(f"{key}: missing {pdf.relative_to(ROOT)} (see README for the download link)")
                continue
            report_id = ingest(conn, key, pdf)
            print(f"{key}: ingested as report {report_id}")


def cmd_extract(args) -> None:
    from eva_agent.db import connect
    from eva_agent.extract.extractor import extract_company, save

    total = 0.0
    with connect() as conn:
        for key, c in _companies(args.company).items():
            values, usage, pages = extract_company(conn, key, c.fiscal_years)
            run_id = save(conn, key, values, usage, pages)
            valid = sum(v.valid for v in values)
            total += usage.cost_usd
            print(
                f"{key}: run {run_id}, {valid}/{len(values)} values passed validation, "
                f"{len(pages)} pages sent, ${usage.cost_usd:.3f}"
            )
            for v in values:
                if not v.valid:
                    print(f"   {v.metric} {v.year}: {v.value} {', '.join(v.issues)}")
    print(f"total cost ${total:.3f}")


def cmd_analyze(args) -> None:
    from eva_agent.analysis import MissingMetricError, analyze
    from eva_agent.config import load_market
    from eva_agent.db import connect
    from eva_agent.sources import metrics_of

    conn = connect() if args.source == "extraction" else None
    source = _source(args.source, conn)
    market = load_market()
    print(f"inputs: {source.label}")
    print(
        f"{'company':22} {'year':>4} {'NOPAT':>8} {'capital':>8} {'ROIC':>6} {'WACC':>6} {'EVA':>7}"
    )
    for key, c in _companies(args.company).items():
        try:
            a = analyze(key, c, market, metrics_of(source, key))
        except MissingMetricError as exc:
            print(f"{key:22} cannot calculate: {exc}")
            continue
        for y in a.years:
            print(
                f"{key:22} {y.year:>4} {y.nopat:>8,.0f} {y.capital_base:>8,.0f} "
                f"{y.eva.roic:>6.1%} {y.wacc.wacc:>6.2%} {y.eva.eva:>+7,.0f}"
            )


def cmd_memo(args) -> None:
    from eva_agent.analysis import MissingMetricError, analyze
    from eva_agent.config import load_market
    from eva_agent.db import connect
    from eva_agent.report import render_memo
    from eva_agent.sources import metrics_of

    conn = connect() if args.source == "extraction" else None
    source = _source(args.source, conn)
    market = load_market()
    out_dir = MEMOS / args.source
    out_dir.mkdir(parents=True, exist_ok=True)
    for key, c in _companies(args.company).items():
        evidence = {k: (e.value, e.page, e.quote) for k, e in source.evidence(key).items()}
        try:
            analysis = analyze(key, c, market, metrics_of(source, key))
        except MissingMetricError as exc:
            print(f"{key}: no memo, {exc} (run eva extract, or use --source gold)")
            continue
        memo = render_memo(analysis, c, market, evidence, source.label)
        path = out_dir / f"{key}.md"
        path.write_text(memo)
        print(f"wrote {path.relative_to(ROOT)}")


def cmd_ask(args) -> None:
    from eva_agent.db import connect

    with connect() as conn:
        if args.rag:
            from eva_agent.agent.rag import ask_rag

            if not args.company:
                sys.exit("--rag needs --company, because retrieval searches one report")
            answer = ask_rag(args.question, args.company, conn)
        else:
            from eva_agent.agent.agent import ask
            from eva_agent.agent.tools import Tools

            answer = ask(args.question, Tools(conn, _source(args.source, conn)))
    for call in answer.tool_calls:
        print(f"  [{call['tool']}] {json.dumps(call.get('input', call.get('pages')))}")
    print(answer.answer)
    print(
        f"value: {answer.value} {answer.unit} | pages: {answer.pages} | ${answer.usage.cost_usd:.3f} | {answer.seconds:.1f}s"
    )


def _write(name: str, data, markdown: str) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(data, indent=2, default=str))
    (RESULTS / f"{name}.md").write_text(markdown)
    print(markdown)
    print(f"wrote data/results/{name}.json and .md")


def cmd_eval_extraction(args) -> None:
    from eva_agent.db import connect
    from eva_agent.evals.extraction import score_extraction

    lines = ["# Extraction vs gold", "", f"Scored {datetime.now(UTC):%Y-%m-%d %H:%M} UTC.", ""]
    lines += [
        "| Company | Accuracy | Accepted & correct | Errors caught by validation | False alarms | Cost (USD) | Model |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    data, outcomes = [], Counter()
    with connect() as conn:
        for key in _companies(args.company):
            run = conn.execute(
                "SELECT id, model, cost_usd FROM runs WHERE company = %s AND kind = 'extraction' ORDER BY id DESC LIMIT 1",
                (key,),
            ).fetchone()
            if run is None:
                print(f"{key}: no extraction run yet (eva extract)")
                continue
            rows = conn.execute(
                "SELECT metric, year, value, valid, issues, page FROM metrics WHERE run_id = %s",
                (run[0],),
            ).fetchall()
            keys = ["metric", "year", "value", "valid", "issues", "page"]
            score = score_extraction(key, [dict(zip(keys, r, strict=True)) for r in rows])
            caught, wrong = score.errors_caught
            alarms, right = score.false_alarms
            outcomes += score.outcomes
            lines.append(
                f"| {key} | {score.accuracy:.0%} | {score.accepted_accuracy:.0%} | {caught}/{wrong} | "
                f"{alarms}/{right} | {float(run[2]):.3f} | {run[1]} |"
            )
            data.append(
                {"company": key, "run_id": run[0], "cost_usd": float(run[2]), "rows": score.rows}
            )
    lines += [
        "",
        "Outcomes over all values: " + ", ".join(f"{k} {v}" for k, v in sorted(outcomes.items())),
        "",
    ]
    _write("eval_extraction", data, "\n".join(lines))


def cmd_eval_qa(args) -> None:
    from eva_agent.agent.agent import ask
    from eva_agent.agent.rag import ask_rag
    from eva_agent.agent.tools import Tools
    from eva_agent.db import connect
    from eva_agent.evals.qa import expected_value, is_correct, load_questions

    questions = load_questions()[: args.limit] if args.limit else load_questions()
    results = []
    with connect() as conn:
        tools = Tools(conn, _source(args.source, conn))
        for q in questions:
            expected = expected_value(q)
            for system in ("rag", "agent"):
                a = (
                    ask_rag(q.question, q.company, conn)
                    if system == "rag"
                    else ask(q.question, tools)
                )
                ok = is_correct(q, a.value, expected)
                results.append(
                    {
                        "id": q.id,
                        "kind": q.kind,
                        "system": system,
                        "expected": expected,
                        "correct": ok,
                        **a.to_dict(),
                    }
                )
                print(
                    f"{q.id:24} {system:5} {'ok ' if ok else 'BAD'} got {a.value} expected {expected:,.2f}"
                )

    def summary(system: str, kind: str | None = None) -> str:
        rs = [r for r in results if r["system"] == system and (kind is None or r["kind"] == kind)]
        return f"{sum(r['correct'] for r in rs)}/{len(rs)}" if rs else "–"

    kinds = sorted({q.kind for q in questions})
    lines = [
        "# Plain RAG vs agent",
        "",
        f"{len(questions)} questions, agent inputs: {tools.source.label}. Run {datetime.now(UTC):%Y-%m-%d %H:%M} UTC.",
        "",
        "| | " + " | ".join(kinds) + " | All | Cost per question (USD) | Seconds per question |",
        "|---|" + "---:|" * (len(kinds) + 3),
    ]
    for system in ("rag", "agent"):
        rs = [r for r in results if r["system"] == system]
        cost = sum(r["usage_cost_usd"] for r in rs) / len(rs)
        secs = sum(r["seconds"] for r in rs) / len(rs)
        lines.append(
            f"| {system} | "
            + " | ".join(summary(system, k) for k in kinds)
            + f" | {summary(system)} | {cost:.4f} | {secs:.1f} |"
        )
    lines.append("")
    _write("eval_qa", results, "\n".join(lines))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="eva", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="create tables in Postgres").set_defaults(func=cmd_init_db)

    p = sub.add_parser("ingest", help="parse PDFs, store pages, rows, chunks and embeddings")
    p.add_argument("--company")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("extract", help="(API) extract and validate the 10 metrics")
    p.add_argument("--company")
    p.set_defaults(func=cmd_extract)

    for name, func, text in [
        ("analyze", cmd_analyze, "print ROIC, WACC and EVA"),
        ("memo", cmd_memo, "write the one-page memo per company to reports/"),
    ]:
        p = sub.add_parser(name, help=text)
        p.add_argument("--company")
        p.add_argument("--source", choices=["extraction", "gold"], default="extraction")
        p.set_defaults(func=func)

    p = sub.add_parser("ask", help="(API) ask the agent, or plain RAG with --rag")
    p.add_argument("question")
    p.add_argument("--rag", action="store_true")
    p.add_argument("--company", help="report to search, needed with --rag")
    p.add_argument("--source", choices=["extraction", "gold"], default="extraction")
    p.set_defaults(func=cmd_ask)

    p = sub.add_parser("eval-extraction", help="score the latest extraction runs against gold")
    p.add_argument("--company")
    p.set_defaults(func=cmd_eval_extraction)

    p = sub.add_parser("eval-qa", help="(API) run the question set with plain RAG and the agent")
    p.add_argument("--limit", type=int)
    p.add_argument("--source", choices=["extraction", "gold"], default="extraction")
    p.set_defaults(func=cmd_eval_qa)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
