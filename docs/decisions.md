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

## Hybrid search: vectors plus keywords
Vector search alone missed facts that appear once inside a paragraph about something else:
Heidelberg Materials states its R&D expense in the note on intangible assets, and that chunk
ranked below twenty others. Postgres full-text search finds the exact term, embeddings find
paraphrases; the two rankings are merged with reciprocal rank fusion. Words split by a hyphen
at a line break ("develop-\nment") are joined at ingest, otherwise neither search sees them.

## The model sees about 36 pages, not 350
Extraction sends the primary statement pages plus the best search hits per metric, picked round
robin so every metric gets its best pages first, and the page after each hit for note metrics
(note tables continue on the next page). About 25,000 to 40,000 input tokens per report (estimated the same way) instead of
260,000 to 370,000 for a whole report (character count divided by four, a rough estimate). A deterministic check confirms the selection contains every
page the gold values come from.

## The model quotes, Python adds
The schema asks for each number *as printed* ("(2,944)", "1,192.8") with its page and the
verbatim line. Python parses it, makes expenses positive and adds components (current plus
non-current). So the model does no arithmetic even for a sum of two numbers, and a wrong total
can always be traced to one quoted part.

## Validation is deterministic and tested against the gold values
Checks: the quote is on the cited page, the number is in the quote, the number is in the
statement row for the right year (catches the prior-year column), an income statement metric is
not taken from the balance sheet (catches adidas' two "Income taxes" lines), unit is millions,
and cross-metric plausibility. Feeding all 60 hand-checked values through the validator gives
zero false alarms; this runs as a test.

## Model, effort and fallbacks
Claude Opus 5.5 (`claude-opus-5-5`) with effort `high`: extraction errors are expensive and the
volume is small (one call per report). The model can be switched with `EVA_MODEL` to measure a
cheaper one. Server-side fallback is on: if a request is declined, the API retries on a fallback
model, and the run log records which model answered. Structured outputs guarantee that the
response parses against the schema.

## Agent: a manual loop on the Messages API
The agent loop is about 40 lines in `agent/agent.py`: call the model with four tools, run the
tools it asks for, send back the results, stop when it gives the final structured answer. Hosted
agent platforms (Anthropic's Managed Agents) run the loop in the cloud, which cannot reach the
local database without extra plumbing, and hide steps the evaluation needs to log. The tools are
strict JSON schemas, and every calculation is a tool, so the agent cannot do arithmetic either.

## RAG baseline gets the same knowledge, no tools
The baseline retrieves 8 passages for the question and answers in one call. It receives the
same method description and WACC inputs, so the comparison isolates one thing: does the model
look up and calculate reliably by itself, or does it need tools?

## Expected answers come from code, not from a model
The 20 evaluation questions store what is asked (a metric, a change, a calculation, a scenario),
not the answer. The expected number is calculated from the gold values with the same finance
code, so it can never drift from the method.

## Three companies, chosen for different traps
SAP: software, high R&D, large goodwill, financial debt only in the notes. adidas: consumer goods,
large lease liabilities, change columns in the tables, two lines named "Income taxes".
Heidelberg Materials: capital-intensive, side-by-side tables with the older year first, values
with one decimal. Companies are configured, not coded: a PDF, a config entry and a gold CSV.
