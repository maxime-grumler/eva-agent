"""Hand-computed examples for the finance module. Each expected value is worked out in the
comment next to it, so the test doubles as documentation."""

import pytest

from eva_agent.finance import (
    BaseCase,
    Scenario,
    average_capital,
    calculate_eva,
    capitalize_rd,
    effective_tax_rate,
    invested_capital,
    nopat,
    run_scenario,
)

# --- tax rate and NOPAT ---------------------------------------------------------------


def test_effective_tax_rate():
    assert effective_tax_rate(300, 1000) == pytest.approx(0.30)


def test_effective_tax_rate_rejects_loss():
    with pytest.raises(ValueError):
        effective_tax_rate(50, -200)


def test_effective_tax_rate_rejects_implausible_rate():
    # Tax larger than profit gives a rate above 100 %, which signals bad input.
    with pytest.raises(ValueError):
        effective_tax_rate(1200, 1000)


def test_nopat():
    # 1000 x (1 - 0.30) = 700
    assert nopat(1000, 0.30) == pytest.approx(700)


# --- invested capital -----------------------------------------------------------------


def test_invested_capital_financing_view():
    # 5000 + 2000 + 500 - 1000 = 6500
    assert invested_capital(5000, 2000, 500, 1000) == pytest.approx(6500)


def test_invested_capital_keeps_operating_cash():
    # Only 1000 - 200 = 800 is excess cash: 5000 + 2000 + 500 - 800 = 6700
    assert invested_capital(5000, 2000, 500, 1000, operating_cash=200) == pytest.approx(6700)


def test_invested_capital_rejects_operating_cash_above_cash():
    with pytest.raises(ValueError):
        invested_capital(5000, 2000, 500, 1000, operating_cash=1500)


def test_average_capital():
    assert average_capital(6000, 7000) == pytest.approx(6500)


# --- ROIC and EVA ---------------------------------------------------------------------


def test_calculate_eva():
    # ROIC = 700 / 6500 = 10.77 %; capital charge = 0.08 x 6500 = 520; EVA = 700 - 520 = 180
    result = calculate_eva(700, 6500, 0.08)
    assert result.roic == pytest.approx(700 / 6500)
    assert result.capital_charge == pytest.approx(520)
    assert result.eva == pytest.approx(180)


@pytest.mark.parametrize("nopat_value,capital,wacc", [(700, 6500, 0.08), (-50, 3000, 0.09)])
def test_eva_equals_spread_times_capital(nopat_value, capital, wacc):
    # The two textbook definitions of EVA must agree.
    result = calculate_eva(nopat_value, capital, wacc)
    assert result.eva == pytest.approx(result.spread * capital)


def test_negative_eva_when_roic_below_wacc():
    # ROIC = 200 / 4000 = 5 % < 8 % WACC -> EVA = 200 - 320 = -120
    assert calculate_eva(200, 4000, 0.08).eva == pytest.approx(-120)


def test_calculate_eva_rejects_non_positive_capital():
    with pytest.raises(ValueError):
        calculate_eva(700, 0, 0.08)


def test_wacc_given_as_percent_is_rejected():
    # A common input mistake: 8 instead of 0.08.
    with pytest.raises(ValueError):
        calculate_eva(700, 6500, 8)


# --- R&D capitalization ---------------------------------------------------------------


def test_rd_capitalization_steady_state():
    # Flat R&D of 100, 3-year life:
    # asset = 100 x 3/3 + 100 x 2/3 + 100 x 1/3 = 200
    # amortization = 3 x 100 / 3 = 100, so the add-back is 100 - 100 = 0
    adj = capitalize_rd([100, 100, 100, 100], useful_life_years=3)
    assert adj.rd_asset == pytest.approx(200)
    assert adj.amortization == pytest.approx(100)
    assert adj.pre_tax_addback == pytest.approx(0)


def test_rd_capitalization_growing_budget():
    # R&D 90, 100, 110, 120 (oldest first), 3-year life:
    # asset = 120 + 110 x 2/3 + 100 x 1/3 = 226.67
    # amortization = (110 + 100 + 90) / 3 = 100, add-back = 120 - 100 = 20
    adj = capitalize_rd([90, 100, 110, 120], useful_life_years=3)
    assert adj.rd_asset == pytest.approx(120 + 110 * 2 / 3 + 100 / 3)
    assert adj.amortization == pytest.approx(100)
    assert adj.pre_tax_addback == pytest.approx(20)


def test_rd_capitalization_needs_enough_history():
    with pytest.raises(ValueError):
        capitalize_rd([100, 100, 100], useful_life_years=3)


# --- scenarios ------------------------------------------------------------------------

BASE = BaseCase(revenue=10_000, ebit=1000, tax_rate=0.30, invested_capital=6500, wacc=0.08)


def test_empty_scenario_changes_nothing():
    result = run_scenario(BASE, Scenario())
    assert result.eva_change == pytest.approx(0)
    assert result.scenario.eva == pytest.approx(180)


def test_margin_scenario():
    # +1 pp margin on 10,000 revenue = +100 EBIT = +70 NOPAT = +70 EVA
    result = run_scenario(BASE, Scenario(ebit_margin_change_pp=1))
    assert result.eva_change == pytest.approx(70)


def test_wacc_scenario():
    # +1 pp WACC costs 0.01 x 6500 = 65 of EVA
    result = run_scenario(BASE, Scenario(wacc_change_pp=1))
    assert result.eva_change == pytest.approx(-65)


def test_revenue_growth_keeps_margin():
    # +10 % revenue at a constant 10 % margin: EBIT 1100, NOPAT 770, EVA 770 - 520 = 250
    result = run_scenario(BASE, Scenario(revenue_change_pct=10))
    assert result.scenario.nopat == pytest.approx(770)
    assert result.eva_change == pytest.approx(70)


def test_capital_scenario():
    # +10 % invested capital: charge rises by 0.08 x 650 = 52
    result = run_scenario(BASE, Scenario(invested_capital_change_pct=10))
    assert result.eva_change == pytest.approx(-52)


def test_rd_asset_and_breakeven_and_momentum():
    from eva_agent.finance import (
        BaseCase,
        breakeven_ebit_margin,
        calculate_eva,
        eva_momentum,
        nopat,
        rd_asset,
    )

    assert rd_asset([300, 600, 900], 3) == pytest.approx(900 + 600 * 2 / 3 + 300 / 3)
    case = BaseCase(revenue=1_000, ebit=150, tax_rate=0.25, invested_capital=800, wacc=0.09)
    margin = breakeven_ebit_margin(case)
    eva = calculate_eva(nopat(margin * 1_000, 0.25), 800, 0.09).eva
    assert eva == pytest.approx(0, abs=1e-9)
    assert eva_momentum(120, 100, 2_000) == pytest.approx(0.01)
