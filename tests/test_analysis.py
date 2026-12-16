import pytest

from eva_agent.analysis import MissingMetricError, analyze, scenarios
from eva_agent.config import (
    Adjustments,
    CompanyConfig,
    MarketInputs,
    MarketYear,
    SourcedValue,
    WaccInputs,
    load_companies,
    load_market,
)
from eva_agent.gold import gold_absent, gold_metrics
from eva_agent.report import render_memo


def _sv(v):
    return SourcedValue(value=v, source="test")


MARKET = MarketInputs(risk_free_rate=_sv(0.03), market_risk_premium=_sv(0.06))
COMPANY = CompanyConfig(
    name="Test AG",
    report_file="x.pdf",
    currency="EUR",
    scale="millions",
    fiscal_years=[2025, 2024],
    wacc=WaccInputs(
        unlevered_beta=_sv(0.9), industry_debt_to_equity=_sv(0.25), credit_spread=_sv(0.01)
    ),
)
METRICS = {
    "revenue": {2025: 10_000, 2024: 9_000},
    "ebit": {2025: 1_000, 2024: 800},
    "profit_before_tax": {2025: 1_000, 2024: 800},
    "income_tax_expense": {2025: 300, 2024: 240},
    "total_equity": {2025: 5_000, 2024: 4_600},
    "financial_debt": {2025: 2_000, 2024: 2_000},
    "lease_liabilities": {2025: 500, 2024: 400},
    "cash": {2025: 1_000, 2024: 1_000},
    "non_operating_investments": {2025: 0, 2024: 0},
}
NO_HISTORY: dict = {}
# The test company's report has no one-off line and no R&D.
ABSENT = {(m, y) for m in ("one_off_result", "rd_expense") for y in (2025, 2024)}


def _analyze(metrics=METRICS, company=COMPANY, history=NO_HISTORY, absent=ABSENT):
    return analyze("test", company, MARKET, metrics, history=history, absent=absent)


def test_analysis_by_hand():
    a = _analyze()
    y = a.year(2025)
    # tax 30 %, NOPAT 700; IC 2025 = 5000 + 2000 + 500 - 1000 = 6500, IC 2024 = 6000
    # average capital 6250; WACC from test_wacc_from_industry = 8.036 %
    assert y.tax_rate == pytest.approx(0.30)
    assert y.nopat == pytest.approx(700)
    assert y.invested_capital_closing == pytest.approx(6500)
    assert y.capital_base == pytest.approx(6250)
    assert y.capital_basis == "average"
    assert y.wacc.wacc == pytest.approx(0.08036)
    assert y.eva.eva == pytest.approx(700 - 0.08036 * 6250)
    # no adjustments apply: reported equals adjusted
    assert y.reported.eva == pytest.approx(y.eva.eva)
    assert sum(b.eva_change for b in y.bridge) == pytest.approx(0)


def test_prior_year_uses_closing_capital():
    y = _analyze().year(2024)
    assert y.capital_basis == "closing"
    assert y.capital_base == pytest.approx(6000)


def test_missing_metric_is_an_error_not_a_guess():
    incomplete = {k: v for k, v in METRICS.items() if k != "cash"}
    with pytest.raises(MissingMetricError):
        _analyze(incomplete)


@pytest.mark.parametrize("metric", ["one_off_result", "rd_expense"])
def test_optional_metric_is_zero_only_if_confirmed_absent(metric):
    other = ABSENT - {(metric, 2025), (metric, 2024)}
    # Rejected or lost values: nothing says the report has no such line.
    with pytest.raises(MissingMetricError, match=metric):
        _analyze(absent=other)
    # Found for one year only: the line exists, so the other year must not become zero.
    with pytest.raises(MissingMetricError, match=f"{metric} 2024"):
        _analyze(_with(**{metric: {2025: 100}}))


def test_confirmed_absent_metrics_are_noted_in_the_memo():
    a = _analyze()
    assert len(a.notes) == 2 and "counted as 0" in a.notes[0]
    evidence = {(m, y): (v, 10, "quote") for m, ys in METRICS.items() for y, v in ys.items()}
    assert a.notes[0] in render_memo(a, COMPANY, MARKET, evidence, "unit test")


def test_sap_one_off_cannot_vanish_silently():
    metrics = {k: v for k, v in gold_metrics("sap").items() if k != "one_off_result"}
    with pytest.raises(MissingMetricError, match="one_off_result"):
        analyze("sap", load_companies()["sap"], load_market(), metrics, absent=gold_absent("sap"))


def test_unavailable_year_is_a_clear_error():
    with pytest.raises(ValueError, match="fiscal year 2022 is not analyzed"):
        _analyze().year(2022)


def test_margin_scenario_on_analysis():
    y = _analyze().year(2025)
    # +1 pp of 10,000 revenue = +100 EBIT = +70 NOPAT
    assert scenarios(y)["EBIT margin +1 pp"] == pytest.approx(70)


def test_memo_renders_key_numbers():
    a = _analyze()
    evidence = {(m, y): (v, 10, "quote") for m, ys in METRICS.items() for y, v in ys.items()}
    memo = render_memo(a, COMPANY, MARKET, evidence, "unit test")
    assert "# Test AG: value creation 2025" in memo
    assert "| **ROIC adjusted** | **11.2 %** |" in memo  # 700 / 6250
    assert "not available" in memo  # R&D and total assets are not in the test metrics


def _with(**extra):
    return {**METRICS, **extra}


def test_non_operating_investments_leave_capital():
    y = _analyze(_with(non_operating_investments={2025: 400, 2024: 200})).year(2025)
    # average capital 6250 - average investments 300 = 5950
    assert y.capital_base == pytest.approx(5950)
    assert y.reported.invested_capital == pytest.approx(6250)
    assert y.bridge[0].capital_change == pytest.approx(-300)
    assert y.bridge[0].eva_change == pytest.approx(0.08036 * 300)


def test_one_off_is_added_back_after_tax_and_kept_in_capital():
    y = _analyze(_with(one_off_result={2025: -100, 2024: 0})).year(2025)
    step = y.bridge[1]
    # +100 before tax at 30 % = +70 NOPAT; capital: closing 70, opening 0 -> average 35
    assert step.nopat_change == pytest.approx(70)
    assert step.capital_change == pytest.approx(35)
    assert y.adjusted_ebit == pytest.approx(1_100)


def test_rd_is_capitalized_only_when_material():
    rd = {2021: 100, 2022: 100, 2023: 100, 2024: 100, 2025: 100}
    small = _analyze(_with(rd_expense=rd))  # 1 % of revenue
    assert not small.rd_capitalized and small.year(2025).rd is None
    big = {y: 1_000 for y in rd}  # 10 % of revenue, flat: add-back zero, asset 2 x 1000
    a = _analyze(_with(rd_expense=big))
    y = a.year(2025)
    assert a.rd_capitalized
    assert y.bridge[2].nopat_change == pytest.approx(0)
    assert y.bridge[2].capital_change == pytest.approx(2_000)


def test_material_rd_without_history_is_not_capitalized():
    a = _analyze(_with(rd_expense={2025: 1_000, 2024: 1_000}))
    assert not a.rd_capitalized and a.notes


def test_history_gives_opening_capital_for_the_prior_year():
    history = {
        "revenue": {2023: 8_000},
        "total_equity": {2023: 4_400},
        "financial_debt": {2023: 2_000},
        "lease_liabilities": {2023: 400},
        "cash": {2023: 1_200},
        "non_operating_investments": {2023: 0},
    }
    a = _analyze(history=history)
    y = a.year(2024)
    assert y.capital_basis == "average"
    assert y.capital_base == pytest.approx((5_600 + 6_000) / 2)
    assert a.momentum == pytest.approx((a.year(2025).eva.eva - y.eva.eva) / 9_000)


def test_market_view():
    company = COMPANY.model_copy(
        update={
            "market_values": {
                2025: MarketYear(market_cap=10_000, non_controlling_interests=0, page=1, source="t")
            }
        }
    )
    y = _analyze(company=company).year(2025)
    m = y.market
    # EV = 10000 + 2000 + 500 - 1000 = 11500; MVA = 11500 - 6500
    assert m.enterprise_value == pytest.approx(11_500)
    assert m.mva == pytest.approx(5_000)
    assert m.current_operations_value == pytest.approx(6_500 + y.eva.eva / y.wacc.wacc)
    assert m.future_growth_value == pytest.approx(11_500 - m.current_operations_value)


def test_operating_cash_stays_in_capital():
    company = COMPANY.model_copy(
        update={"adjustments": Adjustments(operating_cash_share_of_revenue=0.02)}
    )
    y = _analyze(company=company).year(2025)
    assert y.invested_capital_closing == pytest.approx(6_700)  # 200 of cash is operating
