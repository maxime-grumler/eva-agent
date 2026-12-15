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


def test_assumptions_file_is_valid():
    companies = load_companies()
    sap = companies["sap"]
    assert sap.fiscal_years == [2025, 2024]
    assert sap.currency == "EUR"


def test_metrics_file_has_the_ten_metrics():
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
    }
