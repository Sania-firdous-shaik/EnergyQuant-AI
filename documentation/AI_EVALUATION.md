# AI evaluation

Run the automated tests under `backend/tests` to reproduce the current checks. The suite includes correct and altered numeric claims, unknown evidence IDs, citation presence, unanswerable and adversarial retrieval questions, invalid structured model output, approval routing and a historical analysis-to-report workflow.

Reference-based consistency is a deterministic check over typed fields. The application reports validation results for individual workflows. Market Assistant runs fixed retrieval regression cases. The offline assistant returns ranked excerpts and their source links. The recorded generative evaluation below measures retrieval and generation under the configured Groq and Qdrant setup.

## Generative evaluation

The frozen suite in `backend/app/validation/rag_cases.py` covers 32 answerable and 10 unanswerable questions. Answerable items specify a supporting source and section, plus core concepts to look for. Unanswerable items include specific unavailable market observations, unrelated questions and an instruction-override prompt.

Run `.venv/bin/python scripts/evaluate_rag.py --output /tmp/rag-results.json` against the local stack with Groq and Qdrant configured. The script paces requests and records HTTP response latency excluding client pacing, server retrieval latency, citation, claim and evidence-span data, and any fallback mode. The in-app evaluation remains a retrieval-only check and does not call Groq.

Recall@4 is the fraction of answerable questions with their labelled source section in the retrieved shortlist before generation. Citation accuracy checks whether every printed marker resolves to a returned source URL. Gold source citation rate checks whether the answer cites the independently labelled source section. Concept coverage checks the expected content using predeclared keyword alternatives. Exact-support groundedness counts emitted synthesized claims whose quote spans exist in the cited excerpts. That check is deterministic and narrower than semantic entailment. In production a separate Groq review checks semantic entailment and whether the surviving claims answer the full question. This reviewer uses the same configured model as the drafter, so its judgments can share model errors.

Signed-in follow-ups read scoped dataset history. Guests can carry the prior question in the browser session. Earlier messages provide context only. Private document excerpts are never sent to Groq or Qdrant, and follow-up context from a private response stays in local lexical retrieval.

## Lightweight public demo verification

The public demo uses lexical retrieval and the same claim verifier as the full workspace. If a configured Groq call fails to produce verified prose, a separate constrained review can select exact passages from the retrieved public evidence. The review must identify passages that answer the question, using only their supplied contents. Empty, invalid or unavailable review results cause abstention. The UI labels selected text as extractive fallback. No rejected draft text or model-generated source URL is returned.

A live local run through the lightweight API with Groq configured used the frozen 32 answerable and 10 unanswerable prompts. The expected source and concepts both passed for **28/32** answerable prompts. **26** produced verified synthesis, **3** produced reviewed extracts, and **3** abstained. All **10/10** unanswerable prompts abstained. Recall@4 was **30/32**. All emitted citation markers resolved, and all **32/32** synthesized claims passed the exact support-span check. Exact span matching measures evidence linkage separately from semantic correctness. Mean retrieval was **2.37 ms**. Approximate mean and p95 answer latencies were **2.68 s** and **5.05 s**, respectively, after subtracting the four-second inter-request pause included by the test harness. The harness reset minute-rate counters between test requests.

Ten public citation URLs returned HTTP 200 in a direct check. ENTSO-E and EPEX SPOT returned HTTP 403 to that checker, but their exact articles were independently found and their contents verified via indexed copies. Direct access to those two sources can depend on the client.
