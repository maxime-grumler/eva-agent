# Design decisions

**The AI never does math.** Models are good at finding numbers in long documents and unreliable
at arithmetic. The AI only reads and quotes; every calculation is tested Python, and every
result can be reproduced without an API call.

**Every number carries its proof.** Each value stores page and verbatim quote. Python checks that
the quote is on the page, the number is in the quote, and the year, statement and unit are right.
A value without proof is not used.

**The AI reports numbers as printed.** For "current 254, non-current 1,430" it returns both parts;
Python adds them. So even a simple sum is never done by the model.

**Only about 36 pages go to the model.** Statement pages plus the best search hits per number,
instead of all 350 pages: cheaper, and less room for confusion.

**Hybrid search.** Vector search alone missed numbers mentioned once inside unrelated text;
keyword search alone misses paraphrases. Both are combined. Embeddings run locally, so no second
API key is needed.

**Postgres with pgvector.** One database for text, embeddings, extracted numbers and evaluation
runs, instead of a separate vector database.

**Assumptions without a source block the calculation.** Every WACC input has a source in
`config/assumptions.yaml`; a missing one stops the run, so no placeholder ends up in a result.

**Reported and adjusted EVA side by side.** Adjustments are judgment calls. Showing each as its
own step lets a reader disagree with one without throwing away the rest.

**Expected answers come from code.** Evaluation questions store what is asked, not the answer.
The answer is computed from the reference values with the same finance code.

**Offline mode.** The pipeline uses the Claude API, but can also export every request to files
that any model answers. The evaluation here ran this way, without an API key.
