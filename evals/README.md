# Scripture evaluation guide

Use [the 31-case fixture](fixtures/scripture_v1.jsonl) for a smoke test. [The 250-case fixture](fixtures/scripture_v2.jsonl) contains 105 single-scripture questions, 35 lookups, 55 comparisons, 20 follow-ups and 35 negative or clarification cases. Use its 50 development cases for iteration. Reserve the remaining 200 for an approved final configuration.

## Browser workflow

With the app running, open **Benchmark** and choose **Run all 31 cases**. One run owns the worker at a time. Stop after the current case, resume interrupted work or retry failed cases. Refreshing the browser preserves saved results. Choose a question to inspect evidence, timings and both answers. Review each supported claim against the cited passage. Save a reason for each score. **Previous benchmark** opens the local CLI archive read-only.

## Command line

Run from the repository root with the virtual environment active. Stop the API first. Use new filenames for new runs. The CLI writes local results under ignored `data/evals/`. Browser jobs live in its `browser/` subfolder. Keep numbered directories for published comparisons only.

```powershell
python -m evals.validate --qdrant-path data/qdrant
python -m evals.evaluate --output data/evals/smoke.json
```

For a retrieval-only development check, supply frozen queries. This replays the resolved search text, scopes and lookup route without initializing a chat model, including during warm-up. Snowflake and MiniLM still run. Without frozen queries, follow-ups may require the chat model to resolve history.

```powershell
python -m evals.evaluate --suite evals/fixtures/scripture_v2.jsonl --split development --retrieval-only --queries evals/run_5/queries.json --output data/evals/development_retrieval.json
python -m evals.report data/evals/development_retrieval.json
```

For generated answers, use the configured GLM model or add `--chat-model llama3.2:latest` for local inference. Hosted generation sends questions, relevant history and evidence to Workers AI. The CLI retries transient provider errors and may wait for quotas. Use Ctrl+C to pause and repeat the same command with `--resume`. The fixture, index, prompts, model settings and frozen queries must match.

```powershell
python -m evals.evaluate --suite evals/fixtures/scripture_v2.jsonl --split development --output data/evals/development.json
```

Grade the resulting `.rubric.json` beside the report. Use 0 for incorrect or unsupported, 1 for partial and 2 for fully correct or supported. Score correctness and citation support separately. Negative cases have an expected outcome. Cases without valid evidence require correctness alone plus the outcome. Leave unreviewed scores null. Validate and summarize the reviews.

```powershell
python -m evals.evaluate --output data/evals/development.json --grade-rubric data/evals/development.rubric.json
python -m evals.report evals/run_2/glm_4_7_flash/development.json data/evals/development.json --output-dir data/evals/comparison
```

Reports compare completed cases in common. Use `--split smoke` or `--split holdout` on the report command to label results for those suites. The report writes a Markdown comparison and JSON summary. The evaluation runner also accepts filters such as `--case`, `--category` and `--limit`.

## Reading the scores

- Precision@K counts distinct chunks overlapping an accepted verse. Recall@K measures the fraction of evidence requirements satisfied. A complete alternative can span multiple chunks. Cutoffs apply per scripture for comparisons.
- Hit@5 indicates any accepted verse overlap. MRR averages the reciprocal of the earliest rank that satisfies a complete requirement.
- Context verse precision uses unique selected verses. Context F1 averages the harmonic mean of verse precision and evidence recall per question. Complete coverage means every requirement is satisfied. Redundancy measures repeated selected verses.
- Shared query and vector work contributes to each branch. Compare search plus reranking, generation and total durations separately. The development runner alternates branch order.
- Only completed paired reviews enter answer comparisons. Mean correctness gives partial credit, fully correct counts 2s, and citation support uses 0-2. The unsupported-answer rate measures reviewed negative cases labeled `unsupported_answer`. It is a proxy for hallucinations. Exact lookup, interpretation and behavior checks remain separate.

## Published history

Run 2 is the runtime baseline. [Run 3](run_3/comparison.md) tested planning, Run 4 was skipped, and [Run 5](run_5/comparison.md) tested chunking and storage. See the [project history](../docs/PROJECT_HISTORY.md) and [roadmap](OPTIMIZATION_PLAN.md). Historical commands and paths inside frozen run folders refer to the [pre-cleanup snapshot](../docs/RESTRUCTURING.md). Restoring that code is only needed to rerun retired experiments.

The tables below compare 137 shared held-out questions.

| Run | Change | Embeddings | Answer model | Median time for both answers |
|---|---|---|---|---:|
| [1](run_1/README.md) | Local baseline | Snowflake | Llama 3.2 | 34.20 s |
| [2](run_2/README.md) | Compare retrieval, then generation | Snowflake | GLM-4.7 Flash (Workers AI) | 6.86 s |

## Held-out answer quality

**Mean correctness** gives 0%, 50% or 100% credit for grades of 0, 1 or 2. **Fully correct** counts only answers graded 2. Both measures and citation support use questions with complete grades for both methods. Context precision and recall measure agreement with the annotated passages.

| Run | Answer model | Method | Mean correctness  | Fully correct | Citation support (0–2) | Context precision / recall |
|---|---|---|---:|---:|---:|---:|
| 1 | Llama 3.2 | Semantic | 40.1% | 17.5% (24/137) | 0.68 | 13.0% / 36.3% |
| 1 | Llama 3.2 | Hybrid | 45.6% | 27.0% (37/137) | 0.75 | 14.8% / 42.8% |
| 2 | GLM-4.7 Flash | Semantic | 50.4% | 29.9% (41/137) | 1.29 | 13.0% / 36.3% |
| 2 | GLM-4.7 Flash | Hybrid | 53.6% | 34.3% (47/137) | 1.36 | 14.8% / 42.8% |

Run 1 grades are provisional. Codex graded Run 2 using saved answers, references and relevant evidence. Both runs used excerpts for some reviews and lacked independent verification. See the [Run 2 comparison](run_2/comparison.md#holdout) for the breakdowns and negative checks.
