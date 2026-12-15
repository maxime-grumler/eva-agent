"""Offline mode: run the same prompts without an API key.

`export` writes every request the pipeline would send (extraction per company, RAG per
question) as text files. Any model can answer them, for example Claude in a Claude Code
session or a local model, and writes JSON answers next to them. `import_*` then runs the
unchanged Python validation and grading on those answers. The agent works the same way
through `eva tool`, which runs one tool call and logs it.

Nothing in data/offline is committed: the requests contain report text.
"""

import json
from pathlib import Path

import psycopg

from eva_agent.agent.agent import ANSWER_SCHEMA
from eva_agent.agent.agent import SYSTEM as AGENT_SYSTEM
from eva_agent.agent.rag import build_rag_request
from eva_agent.config import load_companies
from eva_agent.evals.qa import load_questions
from eva_agent.extract.extractor import build_request
from eva_agent.extract.schema import OUTPUT_SCHEMA

OFFLINE_DIR = Path(__file__).resolve().parents[2] / "data" / "offline"


def _request_file(system: str, user: str, schema: dict) -> str:
    return (
        f"# System\n\n{system}\n\n# Output\n\nAnswer with one JSON object only, valid against "
        f"this JSON schema:\n\n```json\n{json.dumps(schema, indent=2)}\n```\n\n# User\n\n{user}\n"
    )


def export(conn: psycopg.Connection, out: Path = OFFLINE_DIR) -> list[Path]:
    written = []
    for key, c in load_companies().items():
        system, user, pages = build_request(conn, key, c.fiscal_years)
        path = out / "extraction" / f"{key}.request.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_request_file(system, user, OUTPUT_SCHEMA))
        (out / "extraction" / f"{key}.pages.json").write_text(json.dumps(pages))
        written.append(path)
    for q in load_questions():
        system, user, pages = build_rag_request(q.question, q.companies, conn)
        path = out / "rag" / f"{q.id}.request.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_request_file(system, user, ANSWER_SCHEMA))
        written.append(path)
    names = ", ".join(f"{key} ({c.name})" for key, c in load_companies().items())
    agent = out / "agent" / "instructions.md"
    agent.parent.mkdir(parents=True, exist_ok=True)
    agent.write_text(
        _request_file(AGENT_SYSTEM.format(companies=names), "", ANSWER_SCHEMA)
        + "\nTools: run `uv run eva tool <name> '<json input>' --question <id>`. Names and "
        "inputs: `uv run eva tool --list`.\n\nQuestions:\n\n"
        + "\n".join(f"- {q.id}: {q.question}" for q in load_questions())
        + "\n"
    )
    written.append(agent)
    return written
