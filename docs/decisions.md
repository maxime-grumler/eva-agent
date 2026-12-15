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
Embeddings run locally with `BAAI/bge-small-en-v1.5` through fastembed (ONNX runtime) instead of
through an API: no second API key, no cost per run, reproducible results. All three reports are
in English, so a small English model is enough; a multilingual model like bge-m3 would need
PyTorch and about 2 GB more. Embedding all three reports (about 4,000 chunks) takes about two
minutes on a laptop CPU.

## Statement rows are their own search chunks
Each parsed statement row is stored as a short sentence ("income statement, page 211: Total
revenue: 2025: 36,800, 2024: 34,176") next to the normal text chunks. Questions about one number
then match one precise chunk instead of a page of mixed table text.

## One company end to end before more companies
The first version covers SAP fully. Companies are configured, not coded, so adding one means
a PDF, a config entry and a hand-checked CSV.

## SAP as the first company
Calendar fiscal year, IFRS, English report, R&D of around a fifth of revenue (so the R&D
adjustment matters) and large goodwill from acquisitions (so the goodwill choice matters).
