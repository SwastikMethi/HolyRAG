# Scripture retrieval benchmark

## Hosted model evaluation

Install `backend/requirements.txt` in the project environment. Copy `backend/.env.example` to `backend/.env` only if the latter does not already exist. Configure the Cloudflare account ID, Workers AI API token and Groq key there. Keep credentials out of browser variables and reports. Leave the model overrides blank to use the published winner. Until a winner is published, the local Llama and Snowflake settings remain the defaults.

Run from the project root with the embedded Qdrant index available to one process. Close any running server that owns that directory. Ollama supplies the Snowflake control and the first frozen follow-up rewrites. The two alternative encoders receive passage text and queries through Cloudflare. The generation providers receive the selected passages and questions, including recent session history during follow-up rewriting.

```powershell
.venv/Scripts/python.exe -m backend.evals.validate
.venv/Scripts/python.exe -m backend.compare_embeddings
.venv/Scripts/python.exe -m backend.run_comparison
```

Each command resumes matching checkpoints in `evals/run_2`. The first retrieval run creates fixed search queries from the development questions. To retry a single encoder, use `--only snowflake`, `--only qwen3` or `--only bge_m3` on the embedding command. Run it without filters to finalize the comparison. Never reuse an existing Qdrant directory for another encoder. The index metadata must match the selected model, dimensions, query format, payloads and corpus.

The generation runner accepts `--only gemma_4_26b`, `--only gpt_oss_20b`, `--only gpt_oss_120b` or `--only glm_4_7_flash` for a development retry. Run without filters to refresh comparisons. Each model has its own development JSON and corresponding rubric. Record the review in the rubric beside each result using the instructions below. Inspect full answers and the text behind the numbered citations. Run the same command again to validate grades and select the finalist. A missing review prevents publication.

If no model meets the latency target, inspect `comparison.md` and use `--accept-slower MODEL` only after choosing a slower model. The finalist is locked before held-out execution. Grade its held-out rubric and rerun to publish `selection.json`. Restart the backend after publication or an override change. The React benchmark remains the 31-case smoke test.

Quota waits are recorded separately. Retrying the same command after a restart respects the saved provider cooldown. A 401 or 403 needs a credential or permission correction. Estimated costs use published token prices, not account invoices. A provider may omit usage or charge for reasoning and retries. Check provider dashboards for exact remaining allowances.

`CHAT_MODEL` accepts a development model name or `llama3.2:latest`. `EMBEDDING_MODEL` accepts an encoder name. Both override the published selection for chat. For a local rollback use `llama3.2:latest` and `snowflake` and restart the API. The original files under `data/evals` remain untouched.

## Expanded 250-case suite

`scripture_v2.jsonl` contains 105 single-book searches, 35 exact lookups, 55 cross-book comparisons, 20 fixed-history follow-ups, and 35 hallucination and clarification checks. It uses the indexed Purohit Gita, Pickthall Quran, and World English Bible. The 50 development cases cover every expected behavior. The 200 holdout cases share no annotated verses with the development split. The 31-case v1 suite remains the default for React and the CLI.

Check the authored questions and their evidence against the cached editions. Supply `--qdrant-path` to additionally check the saved Qdrant payloads. Use a local snapshot if the app owns the index.

```powershell
.\.venv\Scripts\python.exe -m backend.evals.validate
.\.venv\Scripts\python.exe -m backend.evaluate `
  --suite backend/evals/scripture_v2.jsonl --split development `
  --output data/evals/scripture_v2_development.json
```

Use `--split holdout` and a fresh output file when evaluating a fixed configuration on the remaining cases. The v2 command warms up the pipeline, alternates method order for paired questions, and assigns query resolution and dense search time equally to both methods. Use `--retrieval-only` to verify retrieval and exact lookup before measuring generated answers.

Each v2 case has an `expected_behavior` and `expected_facts`. Positive retrieval cases enter paired precision, recall, timing, and answer-grade comparisons. Explicit-reference explanations use the direct verse lookup route and have their own answer grades. An unexpected route is recorded as a benchmark miss with the original output attached. The six check behaviors `scope`, `abstain`, `clarify`, `invalid_reference`, `correct_premise`, and `reference_answer` are reported outside the paired retrieval scores.

For a hallucination or clarification check, review the answer and its cited text before filling in `scores` and `outcome` in the rubric. Use the expected behavior when the answer meets it, `unsupported_answer` when it presents material claims without support, or `other` for a different failure. A no-gold case has a correctness grade only. A false-premise correction also receives a citation-support grade. Citation counts are diagnostic and do not establish correctness on their own.

## Run from React

Open **Benchmark** in the local chat, then select **Run all 31 cases**. The app uses the same active model settings as chat, warms up the models and BM25, and alternates which search method goes first. Chat becomes available again when the run completes or stops. **Stop after current case** keeps the existing results, and **Resume** continues from that checkpoint. The browser can be refreshed or closed during a run while the backend stays open.

Select a question to see both answers, the chunks used, and the expected facts. Review correctness and citation support with the displayed 0–2 rubric. New runs and grades are saved in `data/evals/browser/`. **Previous benchmark** opens the existing CLI report with its original generation settings and read-only grades. Its recorded durations still reflect the original fixed method order.

Precision@5 is the share of unique chunks in those ranks that overlap an accepted verse. Recall@5 is the share of annotated evidence requirements satisfied by the same chunks. A compared book contributes up to five chunks, and an evidence group counts once even if several chunks cover it. The report also scores the chunks sent to Llama. Duration summaries use the median of paired cases. Manual averages only include cases where both answers have been graded.

## Run from the command line

Run from the project root with the backend requirements installed, the local scripture index available, and Ollama serving the configured models.

```powershell
.\.venv\Scripts\python.exe -m backend.evaluate --output data/evals/scripture_v1_full.json
```

Use `--qdrant-path <directory>` to run against a local snapshot of the current Qdrant collection while the app is using the original. The runner still uses `data/index.json` for the index metadata. The report records the fixture and index checksums, model names, candidate and prompt limits, and model options. Optional `--context-window`, `--max-output-tokens`, and `--threads` settings apply to both methods.

- Add `--case <id>` or `--category <name>` to select a subset. Repeat a flag to select several values. `--limit <n>` takes the first matching cases in fixture order.
- Add `--retrieval-only` to save ranked candidates and the planned Llama passages without generating answers. A question with history can still use Llama to resolve the follow-up.
- To resume an interruption or retry errors, repeat the original command with `--resume`. Each finished case is checkpointed in the result JSON. Use a fresh output path when changing settings.

## Reading the results

`cases` contains each question, the expected facts, and the gold passages. `results` contains the paired answers, citations, passage texts, Qdrant, BM25, fusion and MiniLM ranks, Llama position, and timing. The exact lookup cases have a single result and a separate regression count under `summary.exact_lookup`.

The comparison summary reports the overall and per-category means for paired cases. It includes the candidate order before MiniLM, the order after MiniLM, and the passages selected for Llama. The semantic arm starts with Qdrant rank, and the hybrid arm starts with fused rank. The same MiniLM scorer and Llama settings apply to both. Scoped ranks are evaluated at the same cutoff within every compared corpus. Llama positions use prompt order across the whole turn. If the reranker falls back to the earlier rank, that pair is omitted from the after-MiniLM aggregate.

CLI timings include the same dense retrieval time for both methods. In the CLI, semantic always runs first, so model warm-up and cache effects can make the timings differ. Treat CLI measurements as descriptive.

Each gold group represents one required piece of evidence. Any alternative within the group can satisfy it. A verse range counts once all its verses appear among the selected passages from the matching corpus, book, and chapter. Repeated or overlapping passages cannot give the group extra credit. Recall is the fraction of completed groups, and reciprocal rank is the inverse of the first rank at which any group is completed. Target corpus coverage is the fraction of requested corpora represented. Citation metrics show which gold groups and corpora the cited passages cover. The exact regression requires all requested verse coordinates with no extras.

## Manual answer review

For a generated run, open the result JSON beside its `.rubric.json` file. Use each case’s expected facts and the quoted text behind each citation to score `correctness` and `citation_support` from 0 to 2. Add a brief reason for each score. Leave unreviewed scores as `null`. The rubric file defines the scoring criteria. The summary counts pending entries and cases with both answers fully graded, and reports both per-method and paired means.

```powershell
.\.venv\Scripts\python.exe -m backend.evaluate `
  --output data/evals/scripture_v1_full.json `
  --grade-rubric data/evals/scripture_v1_full.rubric.json
```

Grade ingestion checks that entries match the generated answers and updates the rubric summary without opening the models. Exact reference checks match the retrieved verse metadata and skip answer generation.
