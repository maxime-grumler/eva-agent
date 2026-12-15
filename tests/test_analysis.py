import pytest

from eva_agent.analysis import MissingMetricError, analyze, scenarios
from eva_agent.config import CompanyConfig, MarketInputs, SourcedValue, WaccInputs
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
}


def test_analysis_by_hand():
    a = analyze("test", COMPANY, MARKET, METRICS)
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


def test_prior_year_uses_closing_capital():
    y = analyze("test", COMPANY, MARKET, METRICS).year(2024)
    assert y.capital_basis == "closing"
    assert y.capital_base == pytest.approx(6000)


def test_missing_metric_is_an_error_not_a_guess():
    incomplete = {k: v for k, v in METRICS.items() if k != "cash"}
    with pytest.raises(MissingMetricError):
        analyze("test", COMPANY, MARKET, incomplete)


def test_margin_scenario_on_analysis():
    y = analyze("test", COMPANY, MARKET, METRICS).year(2025)
    # +1 pp of 10,000 revenue = +100 EBIT = +70 NOPAT
    assert scenarios(y)["EBIT margin +1 pp"] == pytest.approx(70)


def test_memo_renders_key_numbers():
    a = analyze("test", COMPANY, MARKET, METRICS)
    evidence = {(m, y): (v, 10, "quote") for m, ys in METRICS.items() for y, v in ys.items()}
    memo = render_memo(a, COMPANY, MARKET, evidence, "unit test")
    assert "# Test AG: value creation 2025" in memo
    assert "| ROIC | 11.2 % |" in memo  # 700 / 6250
    assert "not available" in memo  # R&D and total assets are not in the test metrics
