import pytest

from eva_agent.config import (
    SourcedValue,
    UnsourcedAssumptionError,
    load_companies,
    load_metrics,
)
from eva_agent.finance.wacc import cost_of_equity, wacc

# --- WACC -----------------------------------------------------------------------------


def test_cost_of_equity_capm():
    # 3 % + 1.2 x 6 % = 10.2 %
    assert cost_of_equity(0.03, 1.2, 0.06) == pytest.approx(0.102)


def test_wacc():
    # r_e = 10.2 %; r_d after tax = 4 % x (1 - 0.30) = 2.8 %
    # WACC = 0.8 x 10.2 % + 0.2 x 2.8 % = 8.16 % + 0.56 % = 8.72 %
    result = wacc(0.03, 1.2, 0.06, 0.04, debt_weight=0.2, tax_rate=0.30)
    assert result.cost_of_debt_after_tax == pytest.approx(0.028)
    assert result.wacc == pytest.approx(0.0872)


def test_wacc_without_debt_is_cost_of_equity():
    result = wacc(0.03, 1.2, 0.06, 0.04, debt_weight=0.0, tax_rate=0.30)
    assert result.wacc == pytest.approx(result.cost_of_equity)


def test_wacc_rejects_percent_input():
    with pytest.raises(ValueError):
        wacc(3, 1.2, 0.06, 0.04, debt_weight=0.2, tax_rate=0.30)


# --- sourced assumptions --------------------------------------------------------------


def test_sourced_value_returns_value():
    item = SourcedValue(value=0.03, source="Bundesbank yield curve, 2025-12-31")
    assert item.require("risk_free_rate") == 0.03


@pytest.mark.parametrize(
    "item",
    [
        SourcedValue(),
        SourcedValue(value=0.03),
        SourcedValue(value=0.03, source="  "),
        SourcedValue(source="somewhere"),
    ],
)
def test_unsourced_value_is_refused(item):
    with pytest.raises(UnsourcedAssumptionError):
        item.require("risk_free_rate")


# --- the real config files ------------------------------------------------------------


def test_assumptions_file_is_valid_and_fully_sourced():
    from eva_agent.config import load_market

    companies = load_companies()
    assert set(companies) == {"sap", "adidas", "heidelberg_materials", "beiersdorf"}
    assert [k for k, c in companies.items() if c.held_out] == ["beiersdorf"]
    for company in companies.values():
        assert company.fiscal_years == [2025, 2024]
        assert company.wacc.missing() == []
    market = load_market()
    assert market.risk_free_rate.require("risk_free_rate") == pytest.approx(0.0285)


def test_relever_beta():
    from eva_agent.finance.wacc import relever_beta

    # 0.9 x (1 + 0.7 x 0.25) = 0.9 x 1.175 = 1.0575
    assert relever_beta(0.9, 0.25, 0.30) == pytest.approx(1.0575)


def test_wacc_from_industry():
    from eva_agent.finance.wacc import wacc_from_industry

    # beta_L = 1.0575; r_e = 3 % + 1.0575 x 6 % = 9.345 %
    # r_d after tax = (3 % + 1 %) x 0.7 = 2.8 %; D/(D+E) = 0.25 / 1.25 = 20 %
    # WACC = 0.8 x 9.345 % + 0.2 x 2.8 % = 7.476 % + 0.56 % = 8.036 %
    result = wacc_from_industry(0.03, 0.06, 0.9, 0.25, 0.01, 0.30)
    assert result.cost_of_equity == pytest.approx(0.09345)
    assert result.wacc == pytest.approx(0.08036)


def test_metrics_file_has_the_twelve_metrics():
    metrics = load_metrics()
    assert set(metrics) == {
        "revenue",
        "ebit",
        "profit_before_tax",
        "income_tax_expense",
        "rd_expense",
        "total_assets",
        "total_equity",
        "financial_debt",
        "lease_liabilities",
        "cash",
        "non_operating_investments",
        "one_off_result",
    }


def test_impairment_rates_are_a_sourced_range_for_every_company():
    from eva_agent.config import load_companies

    for key, c in load_companies().items():
        r = c.impairment_test_rates
        assert r is not None, key
        assert 0 < r.low <= r.high < 0.4 and r.source.strip() and r.page > 0
