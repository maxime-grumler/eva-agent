"""Validation rules and the extraction flow with a fake Claude client (no API calls)."""

import json
from types import SimpleNamespace

import psycopg
import pytest

from eva_agent import llm
from eva_agent.config import MetricDefinition
from eva_agent.evals.faults import perfect_output
from eva_agent.extract.schema import OUTPUT_SCHEMA, Component, ExtractedItem
from eva_agent.extract.validate import (
    build_value,
    plausibility,
    quote_matches_row,
    quote_on_page,
    to_number,
    value_in_quote,
)

REVENUE = MetricDefinition(
    statement="income_statement", sign="positive", definition="Revenue.", labels=["Revenue"]
)
TAX = MetricDefinition(
    statement="income_statement",
    sign="expense_positive",
    definition="Income tax expense.",
    labels=["Income taxes"],
)
LEASES = MetricDefinition(
    statement="notes", sign="positive", definition="Lease liabilities.", labels=["Lease"]
)

PAGE_211 = "Consolidated Income Statements\nTotal revenue (A.1) 36,800 34,176 31,207\nIncome tax expense (2,944) (1,614)"
PAGE_263 = "Lease liabilities\nCurrent 254 295\nNon-current 1,430 1,420"


def _item(metric, year, *components, unit="€ millions", found=True):
    return ExtractedItem(
        metric=metric,
        year=year,
        found=found,
        unit=unit,
        components=[
            Component(label="x", value_as_printed=v, page=p, source_text=q)
            for v, p, q in components
        ],
        comment="",
    )


STATEMENT_VALUES = {211: {2025: {36800.0, 2944.0}, 2024: {34176.0, 1614.0}}}
KIND = {211: "income_statement", 213: "balance_sheet"}
PAGES = {
    211: PAGE_211,
    213: "Consolidated Statements of Financial Position\nIncome taxes 357 300",
    263: PAGE_263,
}


def test_number_parsing_and_quote_checks():
    assert to_number("(2,944)") == -2944
    assert to_number("€1,192.8 million") == 1192.8
    assert to_number("n/a") is None
    assert value_in_quote("36,800", "Total revenue (A.1) 36,800 34,176")
    assert not value_in_quote("36,880", "Total revenue (A.1) 36,800 34,176")
    assert quote_on_page("Total revenue (A.1) 36,800 34,176", PAGE_211)
    assert quote_on_page(
        "Total revenue 36,800 34,176 31,207", PAGE_211
    )  # word missing, numbers all there
    assert not quote_on_page("Total revenue 36,900 34,176", PAGE_211)  # a number not on the page


def test_quote_must_match_the_label_of_its_row():
    rows = ["Net sales 36 24,811 23,683 4.8%", "Operating profit 2,056 1,337 53.8%"]
    assert quote_matches_row("Operating profit 2,056 1,337", rows)
    assert quote_matches_row("Group operating profit 2,056 1,337", rows)  # wrapped label
    assert not quote_matches_row("Revenue 2,056 1,337", rows)  # invented label
    assert not quote_matches_row("Operating profit 24,811 1,337", rows)  # numbers of two rows


def test_invented_label_with_real_numbers_is_rejected():
    rows = ["Net sales 36 24,811 23,683 4.8%", "Operating profit 2,056 1,337 53.8%"]
    page = "\n".join(rows) + "\nRevenue growth"  # every word of the fake quote is on the page
    values = {311: {2025: {24811.0, 2056.0}, 2024: {23683.0, 1337.0}}}
    item = _item("revenue", 2025, ("2,056", 311, "Revenue 2,056 1,337"))
    args = (item, REVENUE, {311: page}, values, {311: "income_statement"})
    assert build_value(*args).valid  # without rows the page check alone accepts it
    assert build_value(*args, {311: rows}).issues == ["quote_not_on_page"]


def test_correct_value_is_valid():
    v = build_value(
        _item("revenue", 2025, ("36,800", 211, "Total revenue (A.1) 36,800 34,176")),
        REVENUE,
        PAGES,
        STATEMENT_VALUES,
        KIND,
    )
    assert v.value == 36800 and v.valid and v.page == 211


def test_prior_year_column_is_caught():
    v = build_value(
        _item("revenue", 2025, ("34,176", 211, "Total revenue (A.1) 36,800 34,176")),
        REVENUE,
        PAGES,
        STATEMENT_VALUES,
        KIND,
    )
    assert "not_in_statement" in v.issues


def test_expense_sign_is_normalized_by_python():
    v = build_value(
        _item("income_tax_expense", 2025, ("(2,944)", 211, "Income tax expense (2,944) (1,614)")),
        TAX,
        PAGES,
        STATEMENT_VALUES,
        KIND,
    )
    assert v.value == 2944 and v.valid


def test_balance_sheet_line_with_same_name_is_wrong_statement():
    v = build_value(
        _item("income_tax_expense", 2025, ("357", 213, "Income taxes 357 300")),
        TAX,
        PAGES,
        STATEMENT_VALUES,
        KIND,
    )
    assert "wrong_statement" in v.issues


def test_components_are_summed_in_python():
    v = build_value(
        _item(
            "lease_liabilities",
            2025,
            ("254", 263, "Current 254 295"),
            ("1,430", 263, "Non-current 1,430 1,420"),
        ),
        LEASES,
        PAGES,
        STATEMENT_VALUES,
        KIND,
    )
    assert v.value == 1684 and v.valid


@pytest.mark.parametrize("unit", ["€m", "€ million", "€ millions", "EUR m", "in EURm"])
def test_million_units_as_printed_are_accepted(unit):
    v = build_value(
        _item("lease_liabilities", 2025, ("254", 263, "Current 254 295"), unit=unit),
        LEASES,
        PAGES,
        STATEMENT_VALUES,
        KIND,
    )
    assert "wrong_scale" not in v.issues


def test_invented_quote_and_scale_are_flagged():
    v = build_value(
        _item("revenue", 2025, ("36.8", 211, "Revenue grew to €36.8 billion"), unit="€ billions"),
        REVENUE,
        PAGES,
        STATEMENT_VALUES,
        KIND,
    )
    assert {"quote_not_on_page", "wrong_scale", "not_in_statement"} <= set(v.issues)


def test_not_found_is_kept_as_missing_not_guessed():
    v = build_value(_item("revenue", 2025, found=False), REVENUE, PAGES, STATEMENT_VALUES, KIND)
    assert v.value is None and v.issues == ["not_found"]


def test_plausibility_checks():
    from eva_agent.extract.schema import MetricValue

    values = [
        MetricValue("total_assets", 2025, 100, "", 1, "", []),
        MetricValue("total_equity", 2025, 150, "", 1, "", []),
        MetricValue("profit_before_tax", 2025, 10, "", 1, "", []),
        MetricValue("income_tax_expense", 2025, 12, "", 1, "", []),
    ]
    issues = plausibility(values)
    assert issues[("total_equity", 2025)] == ["equity_above_assets"]
    assert issues[("income_tax_expense", 2025)] == ["tax_above_profit"]


def test_output_schema_is_strict():
    item = OUTPUT_SCHEMA["properties"]["values"]["items"]
    assert item["additionalProperties"] is False
    assert set(item["required"]) == set(item["properties"])
    assert "value_as_printed" in item["properties"]["components"]["items"]["required"]


def _fake_response(payload: dict, input_tokens=1000, output_tokens=200):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=json.dumps(payload))],
        stop_reason="end_turn",
        model="claude-opus-5-5",
        usage=SimpleNamespace(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=0,
        ),
    )


class FakeClient:
    def __init__(self, payload):
        self.calls = []
        self.payload = payload
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return _fake_response(self.payload)


def test_usage_cost_and_request_defaults():
    client = FakeClient({"values": []})
    usage = llm.Usage(model="claude-opus-5-5")
    llm.create(client, usage, max_tokens=10, messages=[])
    call = client.calls[0]
    assert call["fallbacks"] == "default" and llm.FALLBACK_BETA in call["betas"]
    assert call["output_config"]["effort"] == "high"
    # 1000 input at $4/M + 200 output at $20/M
    assert usage.cost_usd == pytest.approx(0.004 + 0.004)


def test_refusal_raises():
    client = FakeClient({})
    client.beta.messages.create = lambda **kw: SimpleNamespace(
        **{**vars(_fake_response({})), "stop_reason": "refusal"}
    )
    with pytest.raises(llm.RefusalError):
        llm.create(client, llm.Usage(model="claude-opus-5-5"), max_tokens=10, messages=[])


def _db_with_reports() -> bool:
    try:
        from eva_agent.db import connect

        with connect() as conn:
            return conn.execute("SELECT count(*) FROM reports").fetchone()[0] >= 4
    except psycopg.Error:
        return False


@pytest.mark.skipif(not _db_with_reports(), reason="needs Postgres with the reports ingested")
@pytest.mark.parametrize("company", ["sap", "adidas", "heidelberg_materials", "beiersdorf"])
def test_extraction_flow_accepts_every_gold_value(company):
    """End to end without API calls: page selection covers every gold page, and no correct
    value is rejected by validation (no false alarms)."""
    from eva_agent.config import load_metrics
    from eva_agent.db import connect
    from eva_agent.extract.extractor import extract_company
    from eva_agent.gold import gold_metrics, load_gold

    client = FakeClient(perfect_output(company))
    with connect() as conn:
        values, usage, pages = extract_company(conn, company, [2025, 2024], client=client)
    gold_pages = {page for g in load_gold(company) for _, page in g.parts}
    assert gold_pages <= set(pages), sorted(gold_pages - set(pages))
    gold = gold_metrics(company)
    assert len(values) == len(load_metrics()) * 2
    for v in values:
        if v.metric not in gold or v.year not in gold[v.metric]:
            assert v.issues == ["not_found"]  # the report has no such line
            continue
        assert v.valid, (v.metric, v.year, v.issues)
        assert v.value == pytest.approx(gold[v.metric][v.year])
    assert usage.calls == 1


@pytest.mark.skipif(not _db_with_reports(), reason="needs Postgres with the reports ingested")
def test_fault_injection_catches_format_errors_but_not_wrong_lines():
    from eva_agent.db import connect
    from eva_agent.evals.faults import run_faults

    with connect() as conn:
        summary = run_faults(conn, "adidas", [2025, 2024]).summary()
    for fault in ("thousands", "wrong_unit", "invented_quote"):
        caught, tried = summary[fault]
        assert caught == tried > 0, fault
    assert summary["wrong_line"][0] == 0  # a known blind spot, reported in the README
