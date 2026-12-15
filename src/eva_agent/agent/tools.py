"""The four agent tools. Each is plain Python; the model only decides which to call.

search_report  find passages in a report (hybrid search over Postgres)
get_metric     one validated input value, with page and quote
calculate_eva  NOPAT, invested capital, WACC, ROIC and EVA for a company and year
run_scenario   EVA change for a what-if on revenue, margin, capital or WACC
"""

import json
from collections.abc import Callable

import psycopg

from eva_agent.analysis import MissingMetricError, analyze, base_case
from eva_agent.config import load_companies, load_market, load_metrics
from eva_agent.finance import Scenario, run_scenario
from eva_agent.ingest.store import search
from eva_agent.sources import MetricSource, metrics_of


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
                    "get_metric for the ten standard input values."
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
        ]

    # Execution ----------------------------------------------------------------------------

    def run(self, name: str, args: dict) -> str:
        """Run one tool call. Errors come back as text so the model can react to them."""
        handlers: dict[str, Callable[..., dict | list]] = {
            "search_report": self.search_report,
            "get_metric": self.get_metric,
            "calculate_eva": self.calculate_eva,
            "run_scenario": self.run_scenario,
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

    def _analysis_year(self, company: str, year: int):
        if company not in self.companies:
            raise ValueError(f"unknown company {company}")
        analysis = analyze(
            company, self.companies[company], self.market, metrics_of(self.source, company)
        )
        return analysis.year(year)

    def calculate_eva(self, company: str, year: int) -> dict:
        y = self._analysis_year(company, year)
        return {
            "company": company,
            "year": year,
            "effective_tax_rate_pct": round(y.tax_rate * 100, 2),
            "nopat_eur_m": round(y.nopat, 1),
            "invested_capital_year_end_eur_m": round(y.invested_capital_closing, 1),
            "capital_base_eur_m": round(y.capital_base, 1),
            "capital_base_is": y.capital_basis,
            "wacc_pct": round(y.wacc.wacc * 100, 2),
            "roic_pct": round(y.eva.roic * 100, 2),
            "spread_pp": round(y.eva.spread * 100, 2),
            "capital_charge_eur_m": round(y.eva.capital_charge, 1),
            "eva_eur_m": round(y.eva.eva, 1),
            "method": "NOPAT = EBIT x (1 - effective tax rate); invested capital = equity + "
            "financial debt + lease liabilities - cash; EVA = NOPAT - WACC x capital base.",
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
