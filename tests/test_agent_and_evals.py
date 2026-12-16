"""Agent loop, tools and evaluation logic, without API calls."""

import json
from types import SimpleNamespace

import pytest

from eva_agent.agent.agent import ask
from eva_agent.agent.tools import Tools
from eva_agent.evals.extraction import classify, score_extraction
from eva_agent.evals.qa import expected_value, is_correct, load_questions
from eva_agent.gold import load_gold
from eva_agent.sources import GoldSource


@pytest.fixture
def tools():
    return Tools(conn=None, source=GoldSource())


def test_get_metric_returns_value_with_evidence(tools):
    out = json.loads(tools.run("get_metric", {"company": "sap", "metric": "revenue", "year": 2025}))
    assert out["value_eur_m"] == 36800 and out["page"] == 211 and "36,800" in out["quote"]


def test_calculate_eva_matches_expected_answer(tools):
    out = json.loads(tools.run("calculate_eva", {"company": "sap", "year": 2025}))
    q = next(q for q in load_questions() if q.id == "sap-eva")
    assert out["adjusted"]["eva_eur_m"] == pytest.approx(expected_value(q), abs=0.1)
    assert out["adjusted"]["capital_base_is"] == "average"
    assert out["reported"]["eva_eur_m"] == pytest.approx(2982.0, abs=0.1)


def test_run_scenario_tool(tools):
    args = {
        "company": "heidelberg_materials",
        "year": 2025,
        "revenue_change_pct": 0,
        "ebit_margin_change_pp": 0,
        "invested_capital_change_pct": -10,
        "wacc_change_pp": 0,
    }
    out = json.loads(tools.run("run_scenario", args))
    q = next(q for q in load_questions() if q.id == "hm-scenario-capital")
    assert out["eva_change_eur_m"] == pytest.approx(expected_value(q), abs=0.1)


def test_tool_errors_are_returned_to_the_model(tools):
    out = json.loads(tools.run("get_metric", {"company": "sap", "metric": "revenue", "year": 2019}))
    assert "no validated value" in out["error"]
    assert "error" in json.loads(tools.run("search_report", {"company": "sap", "query": "x"}))
    assert "unknown tool" in json.loads(tools.run("delete_everything", {}))["error"]


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("calculate_eva", {"company": "sap", "year": 2022}),
        ("breakeven_margin", {"company": "sap", "year": 2022}),
        (
            "calculate_change",
            {"company": "sap", "figure": "eva_adjusted", "from_year": 2022, "to_year": 2025},
        ),
    ],
)
def test_unavailable_year_is_an_error_message_not_a_crash(tools, name, args):
    out = json.loads(tools.run(name, args))
    assert "fiscal year 2022 is not analyzed" in out["error"] and "2025, 2024" in out["error"]


def test_tool_definitions_are_strict(tools):
    for d in tools.definitions():
        assert d["strict"] is True
        assert d["input_schema"]["additionalProperties"] is False
        assert set(d["input_schema"]["required"]) == set(d["input_schema"]["properties"])


def _response(stop_reason, blocks, in_tokens=500, out_tokens=100):
    return SimpleNamespace(
        content=blocks,
        stop_reason=stop_reason,
        model="claude-opus-5-5",
        usage=SimpleNamespace(
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=0,
        ),
    )


class ScriptedClient:
    """Plays back responses: first a tool call, then a final structured answer."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


def test_agent_loop_runs_tools_and_returns_structured_answer(tools):
    tool_use = SimpleNamespace(
        type="tool_use", id="t1", name="calculate_eva", input={"company": "sap", "year": 2025}
    )
    final = {
        "answer": "SAP's EVA was about 2,982.",
        "value": 2982.0,
        "unit": "EUR m",
        "pages": [211, 213],
    }
    client = ScriptedClient(
        [
            _response("tool_use", [tool_use]),
            _response("end_turn", [SimpleNamespace(type="text", text=json.dumps(final))]),
        ]
    )
    answer = ask("What was SAP's EVA in 2025?", tools, client=client)

    assert answer.value == 2982.0 and answer.pages == [211, 213]
    assert answer.tool_calls[0]["tool"] == "calculate_eva"
    assert answer.tool_calls[0]["output"]["reported"]["eva_eur_m"] == pytest.approx(2982.0, abs=0.1)
    # The second request carries the assistant turn unchanged and the tool result.
    second = client.requests[1]["messages"]
    assert second[1]["content"] == [tool_use]
    assert second[2]["content"][0]["tool_use_id"] == "t1"
    assert answer.usage.calls == 2 and answer.usage.cost_usd > 0


def test_agent_stops_after_max_turns(tools):
    loop = SimpleNamespace(
        type="tool_use",
        id="t",
        name="get_metric",
        input={"company": "sap", "metric": "cash", "year": 2025},
    )
    client = ScriptedClient([_response("tool_use", [loop]) for _ in range(3)])
    answer = ask("loop forever", tools, client=client, max_turns=3)
    assert answer.error == "max_turns" and answer.value is None


def test_expected_answers_and_grading():
    questions = {q.id: q for q in load_questions()}
    assert len(questions) == 32
    assert sum(q.added == "v1" for q in questions.values()) == 20
    assert expected_value(questions["sap-revenue"]) == 36800
    assert expected_value(questions["sap-ebit-change"]) == 9617 - 4665
    roic = questions["sap-roic"]
    assert roic.unit == "percent"
    assert is_correct(roic, 15.0, 15.05) and not is_correct(roic, 14.8, 15.05)
    eva = questions["sap-eva"]
    assert is_correct(eva, 2990, 2982) and not is_correct(eva, 3100, 2982)
    assert not is_correct(eva, None, 2982)
    cmp = questions["cmp-roic"]
    assert cmp.unit == "percent" and len(cmp.companies) == 4
    best = expected_value(cmp)
    assert is_correct(cmp, best, best, "Beiersdorf had the highest ROIC")
    assert not is_correct(cmp, best, best, "SAP had the highest ROIC")
    assert expected_value(questions["sap-breakeven"]) < expected_value(questions["sap-roic"]) * 2


def test_extraction_error_types():
    assert classify(None, 100, 90) == "not_found"
    assert classify(100.04, 100, 90) == "correct"
    assert classify(90, 100, 90) == "wrong_year_column"
    assert classify(-100, 100, 90) == "sign_or_scale"
    assert classify(100_000, 100, 90) == "sign_or_scale"
    assert classify(123, 100, 90) == "wrong_value"


def test_score_extraction_counts_caught_errors_and_false_alarms():
    gold = load_gold("sap")
    extracted = [
        {"metric": g.metric, "year": g.year, "value": g.value, "valid": True, "page": g.page}
        for g in gold
    ]
    extracted[0] = {
        **extracted[0],
        "value": extracted[0]["value"] + 500,
        "valid": False,
    }  # wrong, caught
    extracted[1] = {**extracted[1], "valid": False}  # right, but flagged
    score = score_extraction("sap", extracted)
    n = len(gold)  # 12 metrics x 2 years
    assert score.accuracy == pytest.approx((n - 1) / n)
    assert score.accepted_accuracy == pytest.approx((n - 2) / n)
    assert score.errors_caught == (1, 1)
    assert score.false_alarms == (1, n - 1)


def test_absent_line_counts_as_correct_when_not_found():
    rows = [
        {"metric": g.metric, "year": g.year, "value": g.value, "valid": g.value is not None}
        for g in load_gold("adidas")
    ]
    score = score_extraction("adidas", rows)
    assert score.accuracy == 1 and score.accepted_accuracy == 1
    invented = [
        {**r, "value": -50.0, "valid": True} if r["metric"] == "one_off_result" else r for r in rows
    ]
    assert score_extraction("adidas", invented).outcomes["wrong_value"] == 2


def test_new_tools(tools):
    ranking = json.loads(tools.run("compare_companies", {"figure": "roic_adjusted", "year": 2025}))
    values = [r["value"] for r in ranking["ranking"]]
    assert values == sorted(values, reverse=True) and len(values) == 4
    be = json.loads(tools.run("breakeven_margin", {"company": "sap", "year": 2025}))
    assert 0 < be["breakeven_adjusted_ebit_margin_pct"] < be["actual_adjusted_ebit_margin_pct"]
    change = json.loads(
        tools.run(
            "calculate_change",
            {"company": "sap", "figure": "ebit", "from_year": 2024, "to_year": 2025},
        )
    )
    assert change["change"] == pytest.approx(9617 - 4665)
