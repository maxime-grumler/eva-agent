# Design decisions

Short records of decisions and the reason for each. Finance method choices are in
[methodology.md](methodology.md).

## The LLM never does arithmetic
LLMs are good at finding and quoting numbers in long documents and unreliable at arithmetic.
So the LLM only extracts and explains; every calculation is a tested Python function.
This also makes every result reproducible without an API call.

## Every value carries its evidence
Each extracted value stores unit, year, page and the exact quoted text. A value that cannot be
traced to the report is rejected, not used. This is what makes the output auditable for a client.

## Unsourced assumptions block the calculation
WACC inputs and tax assumptions live in `config/assumptions.yaml` with a source field.
The loader refuses to compute while any input has no value or no source, so a placeholder can
never silently end up in a result.

## Postgres with pgvector instead of a dedicated vector database
One database for chunks, embeddings, extracted metrics and evaluation runs. SQL joins between
metrics and their source chunks are simple, and pgvector is enough for a few thousand chunks.

## Local embedding model
Embeddings run locally (multilingual model) instead of through an API: no second API key,
no cost per run, and results are reproducible.

## One company end to end before more companies
The first version covers SAP fully. Companies are configured, not coded, so adding one means
a PDF, a config entry and a hand-checked CSV.

## SAP as the first company
Calendar fiscal year, IFRS, English report, R&D of around a fifth of revenue (so the R&D
adjustment matters) and large goodwill from acquisitions (so the goodwill choice matters).
