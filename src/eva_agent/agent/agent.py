"""The agent: a manual tool-use loop on the Messages API.

Why a hand-written loop: the tools read the local Postgres database, every step has to be
logged for the evaluation (tool calls, tokens, cost), and the loop is short enough to explain
line by line. Anthropic's hosted Managed Agents would run the loop in Anthropic's cloud, which
cannot reach a local database without extra plumbing.
"""

import json
import time
from dataclasses import dataclass, field

from eva_agent import llm
from eva_agent.agent.tools import Tools

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string", "description": "Short answer in one to three sentences."},
        "value": {
            "anyOf": [{"type": "number"}, {"type": "null"}],
            "description": "The main number of the answer in the unit asked for, or null.",
        },
        "unit": {
            "type": "string",
            "description": "Unit of value, for example 'EUR m' or 'percent'.",
        },
        "pages": {
            "type": "array",
            "items": {"type": "integer"},
            "description": "Report pages used.",
        },
    },
    "required": ["answer", "value", "unit", "pages"],
    "additionalProperties": False,
}

SYSTEM = """You answer questions about companies' value creation using annual reports.

Use the tools. Get input values with get_metric, and use the calculation tools
(calculate_eva, run_scenario, compare_companies, breakeven_margin, calculate_change) for every
calculation: never calculate numbers yourself, not even simple differences or ratios.
ROIC, EVA and NOPAT mean the adjusted figures unless the question says "reported".
If a value is not available, say so instead of estimating it. Cite the report pages you used.

Companies: {companies}. Fiscal years available: 2025 and 2024. Amounts are in EUR millions.
Give percentages as numbers in percent (15.2 for 15.2 %)."""


@dataclass
class Answer:
    question: str
    answer: str
    value: float | None
    unit: str
    pages: list[int]
    usage: llm.Usage
    seconds: float
    tool_calls: list[dict] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.answer,
            "value": self.value,
            "unit": self.unit,
            "pages": self.pages,
            "tool_calls": self.tool_calls,
            "seconds": round(self.seconds, 2),
            "error": self.error,
            **{f"usage_{k}": v for k, v in self.usage.to_dict().items()},
        }


def _final(question: str, response, usage: llm.Usage, started: float, calls: list) -> Answer:
    data = llm.response_json(response)
    return Answer(
        question=question,
        answer=data["answer"],
        value=data["value"],
        unit=data["unit"],
        pages=data["pages"],
        usage=usage,
        seconds=time.monotonic() - started,
        tool_calls=calls,
    )


def ask(question: str, tools: Tools, client=None, max_turns: int = 12) -> Answer:
    client = client or llm.make_client()
    usage = llm.Usage(model=llm.model())
    started = time.monotonic()
    names = ", ".join(f"{key} ({c.name})" for key, c in tools.companies.items())
    system = [
        {
            "type": "text",
            "text": SYSTEM.format(companies=names),
            "cache_control": {"type": "ephemeral"},
        }
    ]
    messages: list[dict] = [{"role": "user", "content": question}]
    calls: list[dict] = []

    for _ in range(max_turns):
        response = llm.create(
            client,
            usage,
            max_tokens=8000,
            system=system,
            tools=tools.definitions(),
            messages=messages,
            output_config={"format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
        )
        if response.stop_reason != "tool_use":
            return _final(question, response, usage, started, calls)

        # Keep the assistant turn unchanged (thinking blocks included), then answer every call.
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            output = tools.run(block.name, dict(block.input))
            calls.append(
                {"tool": block.name, "input": dict(block.input), "output": json.loads(output)}
            )
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
        messages.append({"role": "user", "content": results})

    return Answer(question, "", None, "", [], usage, time.monotonic() - started, calls, "max_turns")
