"""The agent tools. Each is plain Python; the model only decides which to call.

search_report      find passages in a report (hybrid search over Postgres)
get_metric         one validated input value, with page and quote
calculate_eva      NOPAT, capital, WACC, ROIC and EVA (reported and adjusted) for a company-year
run_scenario       EVA change for a what-if on revenue, margin, capital or WACC
compare_companies  one figure for every company, ranked
breakeven_margin   the EBIT margin at which EVA would be zero
calculate_change   difference of one input or result between two years

The first four existed in the first evaluation (v1). The last three were added afterwards,
together with harder questions; see docs/methodology.md, section 5.
"""

import json
from collections.abc import Callable

import psycopg

from eva_agent.analysis import MissingMetricError, analyze, base_case
from eva_agent.config import load_companies, load_market, load_metrics
from eva_agent.finance import Scenario, breakeven_ebit_margin, run_scenario
from eva_agent.ingest.store import search
from eva_agent.sources import MetricSource, metrics_of

# Calculated figures that compare_companies and calculate_change can use.
COMPARABLE: dict[str, Callable] = {
    "roic_adjusted": lambda a, y: y.eva.roic * 100,
    "roic_reported": lambda a, y: y.reported.roic * 100,
    "wacc": lambda a, y: y.wacc.wacc * 100,
    "spread_adjusted": lambda a, y: y.eva.spread * 100,
    "eva_adjusted": lambda a, y: y.eva.eva,
    "eva_reported": lambda a, y: y.reported.eva,
    "nopat_adjusted": lambda a, y: y.nopat,
    "ebit_margin": lambda a, y: y.ebit_margin * 100,
    "eva_momentum": lambda a, y: _momentum(a, y),
    "future_growth_share": lambda a, y: _growth_share(y),
}
UNITS = {
    **{k: "percent" for k in COMPARABLE},
    "eva_adjusted": "EUR m",
    "eva_reported": "EUR m",
    "nopat_adjusted": "EUR m",
}


def _momentum(analysis, year) -> float:
    if year.year != analysis.years[0].year or analysis.momentum is None:
        raise ValueError("EVA Momentum is only available for the latest year")
    return analysis.momentum * 100


def _growth_share(year) -> float:
    if year.market is None:
        raise ValueError("no market value for that year")
    return year.market.growth_share * 100


def _schema(properties: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": required if required is not None else list(properties),
        "additionalProperties": False,
    }


class Tools:
    def __init__(self, conn: psycopg.Connection | None, source: MetricSource):
        self.conn = conn
        self.source = source
        self.companies = load_companies()
        self.market = load_market()
        self.metric_names = list(load_metrics())

    # Definitions sent to the model --------------------------------------------------------

    def definitions(self) -> list[dict]:
        company = {"type": "string", "enum": list(self.companies), "description": "Company key."}
        year = {"type": "integer", "description": "Fiscal year, for example 2025."}
        pct = {"type": "number"}
        return [
            {
                "name": "search_report",
                "description": (
                    "Search a company's annual report. Returns the best matching passages with "
                    "page numbers. Use it for qualitative questions and to check context; use "
                    "get_metric for the standard input values."
                ),
                "input_schema": _schema(
                    {
                        "company": company,
                        "query": {"type": "string", "description": "What to look for."},
                    }
                ),
                "strict": True,
            },
            {
                "name": "get_metric",
                "description": (
                    "Get one validated input value from the annual report, in EUR millions, with "
                    "source page and verbatim quote. Expenses are positive numbers. Metrics: "
                    + ", ".join(self.metric_names)
                    + "."
                ),
                "input_schema": _schema(
                    {
                        "company": company,
                        "metric": {"type": "string", "enum": self.metric_names},
                        "year": year,
                    }
                ),
                "strict": True,
            },
            {
                "name": "calculate_eva",
                "description": (
                    "Calculate effective tax rate, NOPAT, invested capital, WACC, ROIC and EVA for "
                    "a company and fiscal year with the project's documented method. Always use "
                    "this instead of calculating yourself."
                ),
                "input_schema": _schema({"company": company, "year": year}),
                "strict": True,
            },
            {
                "name": "run_scenario",
                "description": (
                    "What-if analysis on a company's EVA for a fiscal year. Give changes relative to "
                    "the actual year; leave the others at 0. Returns base EVA, scenario EVA and the "
                    "change, in EUR millions."
                ),
                "input_schema": _schema(
                    {
                        "company": company,
                        "year": year,
                        "revenue_change_pct": {
                            **pct,
                            "description": "Revenue change in percent at constant margin.",
                        },
                        "ebit_margin_change_pp": {
                            **pct,
                            "description": "EBIT margin change in percentage points.",
                        },
                        "invested_capital_change_pct": {
                            **pct,
                            "description": "Invested capital change in percent.",
                        },
                        "wacc_change_pp": {
                            **pct,
                            "description": "WACC change in percentage points.",
                        },
                    }
                ),
                "strict": True,
            },
            {
                "name": "compare_companies",
                "description": (
                    "One figure for every company in a fiscal year, ranked from highest to "
                    "lowest. Use it for questions that compare companies."
                ),
                "input_schema": _schema(
                    {
                        "figure": {"type": "string", "enum": list(COMPARABLE)},
                        "year": year,
                    }
                ),
                "strict": True,
            },
            {
                "name": "breakeven_margin",
                "description": (
                    "The adjusted EBIT margin at which EVA would be exactly zero, with revenue, "
                    "tax rate, capital and WACC unchanged. Also returns the actual margin."
                ),
                "input_schema": _schema({"company": company, "year": year}),
                "strict": True,
            },
            {
                "name": "calculate_change",
                "description": (
                    "Change of one input metric or calculated figure from one fiscal year to "
                    "another: absolute difference and percent change."
                ),
                "input_schema": _schema(
                    {
                        "company": company,
                        "figure": {
                            "type": "string",
                            "enum": self.metric_names + list(COMPARABLE),
                        },
                        "from_year": year,
                        "to_year": year,
                    }
                ),
                "strict": True,
            },
        ]

    # Execution ----------------------------------------------------------------------------

    def run(self, name: str, args: dict) -> str:
        """Run one tool call. Errors come back as text so the model can react to them."""
        handlers: dict[str, Callable[..., dict | list]] = {
            "search_report": self.search_report,
            "get_metric": self.get_metric,
            "calculate_eva": self.calculate_eva,
            "run_scenario": self.run_scenario,
            "compare_companies": self.compare_companies,
            "breakeven_margin": self.breakeven_margin,
            "calculate_change": self.calculate_change,
        }
        if name not in handlers:
            return json.dumps({"error": f"unknown tool {name}"})
        try:
            return json.dumps(handlers[name](**args))
        except (KeyError, ValueError, MissingMetricError) as exc:
            return json.dumps({"error": str(exc)})

    def search_report(self, company: str, query: str) -> list[dict]:
        if self.conn is None:
            raise ValueError("report search needs the database")
        return [
            {"page": h.page, "section": h.section, "text": h.content}
            for h in search(self.conn, company, query, k=6)
        ]

    def get_metric(self, company: str, metric: str, year: int) -> dict:
        e = self.source.evidence(company).get((metric, year))
        if e is None:
            raise ValueError(f"no validated value for {metric} {year} of {company}")
        return {
            "metric": metric,
            "year": year,
            "value_eur_m": e.value,
            "page": e.page,
            "quote": e.quote,
        }

    def _analysis(self, company: str):
        if company not in self.companies:
            raise ValueError(f"unknown company {company}")
        return analyze(
            company, self.companies[company], self.market, metrics_of(self.source, company)
        )

    def _analysis_year(self, company: str, year: int):
        analysis = self._analysis(company)
        if year not in [y.year for y in analysis.years]:
            raise ValueError(f"fiscal year {year} is not analyzed for {company}")
        return analysis.year(year)

    def calculate_eva(self, company: str, year: int) -> dict:
        analysis = self._analysis(company)
        y = analysis.year(year)
        out = {
            "company": company,
            "year": year,
            "effective_tax_rate_pct": round(y.tax_rate * 100, 2),
            "wacc_pct": round(y.wacc.wacc * 100, 2),
            "reported": {
                "nopat_eur_m": round(y.reported.nopat, 1),
                "capital_base_eur_m": round(y.reported.invested_capital, 1),
                "roic_pct": round(y.reported.roic * 100, 2),
                "eva_eur_m": round(y.reported.eva, 1),
            },
            "adjustments": [
                {
                    "step": b.name,
                    "nopat_change_eur_m": round(b.nopat_change, 1),
                    "capital_change_eur_m": round(b.capital_change, 1),
                    "eva_change_eur_m": round(b.eva_change, 1),
                }
                for b in y.bridge
            ],
            "adjusted": {
                "nopat_eur_m": round(y.nopat, 1),
                "capital_base_eur_m": round(y.capital_base, 1),
                "capital_base_is": y.capital_basis,
                "invested_capital_year_end_eur_m": round(y.invested_capital_closing, 1),
                "roic_pct": round(y.eva.roic * 100, 2),
                "spread_pp": round(y.eva.spread * 100, 2),
                "capital_charge_eur_m": round(y.eva.capital_charge, 1),
                "eva_eur_m": round(y.eva.eva, 1),
            },
            "method": "Headline figures are the adjusted ones. Reported: NOPAT = EBIT x (1 - "
            "effective tax rate), capital = equity + financial debt + leases - cash. Adjusted: "
            "non-operating investments out of capital, one-off results above EBIT normalized, "
            "material R&D capitalized. Capital is the average of opening and closing.",
        }
        if year == analysis.years[0].year and analysis.momentum is not None:
            out["eva_momentum_pct"] = round(analysis.momentum * 100, 2)
        if y.market:
            out["market"] = {
                "enterprise_value_eur_m": round(y.market.enterprise_value, 1),
                "mva_eur_m": round(y.market.mva, 1),
                "current_operations_value_eur_m": round(y.market.current_operations_value, 1),
                "future_growth_value_eur_m": round(y.market.future_growth_value, 1),
                "future_growth_share_pct": round(y.market.growth_share * 100, 1),
            }
        return out

    def _figure(self, company: str, figure: str, year: int) -> float:
        if figure in COMPARABLE:
            analysis = self._analysis(company)
            return COMPARABLE[figure](analysis, analysis.year(year))
        e = self.source.evidence(company).get((figure, year))
        if e is None:
            raise ValueError(f"no validated value for {figure} {year} of {company}")
        return e.value

    def compare_companies(self, figure: str, year: int) -> dict:
        values = []
        for key in self.companies:
            try:
                values.append({"company": key, "value": round(self._figure(key, figure, year), 2)})
            except (KeyError, ValueError, MissingMetricError, StopIteration) as exc:
                values.append({"company": key, "value": None, "error": str(exc)})
        ranked = sorted(values, key=lambda v: (v["value"] is None, -(v["value"] or 0)))
        return {"figure": figure, "unit": UNITS[figure], "year": year, "ranking": ranked}

    def breakeven_margin(self, company: str, year: int) -> dict:
        y = self._analysis_year(company, year)
        case = base_case(y)
        return {
            "company": company,
            "year": year,
            "breakeven_adjusted_ebit_margin_pct": round(breakeven_ebit_margin(case) * 100, 2),
            "actual_adjusted_ebit_margin_pct": round(case.ebit / case.revenue * 100, 2),
            "actual_reported_ebit_margin_pct": round(y.ebit_margin * 100, 2),
        }

    def calculate_change(self, company: str, figure: str, from_year: int, to_year: int) -> dict:
        a = self._figure(company, figure, from_year)
        b = self._figure(company, figure, to_year)
        unit = UNITS.get(figure, "EUR m")
        return {
            "company": company,
            "figure": figure,
            "unit": unit,
            "from": round(a, 2),
            "to": round(b, 2),
            "change": round(b - a, 2),
            "change_unit": "pp" if unit == "percent" else unit,
            "change_pct": round((b - a) / abs(a) * 100, 2) if a else None,
        }

    def run_scenario(
        self,
        company: str,
        year: int,
        revenue_change_pct: float = 0,
        ebit_margin_change_pp: float = 0,
        invested_capital_change_pct: float = 0,
        wacc_change_pp: float = 0,
    ) -> dict:
        y = self._analysis_year(company, year)
        result = run_scenario(
            base_case(y),
            Scenario(
                revenue_change_pct=revenue_change_pct,
                ebit_margin_change_pp=ebit_margin_change_pp,
                invested_capital_change_pct=invested_capital_change_pct,
                wacc_change_pp=wacc_change_pp,
            ),
        )
        return {
            "base_eva_eur_m": round(result.base.eva, 1),
            "scenario_eva_eur_m": round(result.scenario.eva, 1),
            "eva_change_eur_m": round(result.eva_change, 1),
            "scenario_roic_pct": round(result.scenario.roic * 100, 2),
        }
