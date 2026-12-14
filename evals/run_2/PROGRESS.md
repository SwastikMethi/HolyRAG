# Run 2 handoff · 13 December 2026

Run 2 is complete. The held-out report has 200 completed cases, 28 of 28 exact checks passed, and zero execution errors or pending reviews. `selection.json` configures GLM-4.7 Flash on Workers AI and local Snowflake. The remaining-work section below records the prior handoff.

The project is in G:\CSproject\SearchEngine. The approved [plan](https://chatgpt.com/space/page_d18ff5af6dbc819192bc5d74f6ebc30c) and [file breakdown](https://chatgpt.com/space/page_cd0816576b4c819186245ff27b2ceda5) cover retrieval selection, hosted chat evaluation and final rollout. This file is a snapshot. Individual JSON checkpoints are authoritative and continue to update after each case.

## Saved so far

- [Run 1](../run_1/README.md) has verified copies of the 250 local results and original rubrics. The older 31-case benchmark still exists. Run 1 quality grades are provisional.
- All three [embedding runs](embeddings/comparison.md) finished. All 4,667 chunks matched across indexes. Snowflake won with 23.7% context F1 and 1.23 s median retrieval. Keep it local. Qwen3 and BGE-M3 indexes remain separate. No reindexing needed.
- Gemma 4 26B and GPT-OSS 20B each finished all 50 development cases. Their reviewed rubrics passed validation. Their separate medians were 7.82 s and 5.37 s. Compare the same question IDs when ranking finalists.
- GPT-OSS 120B finished all 50 development cases and its rubric passed validation. Groq rate limits added 894.8 seconds of waiting. Its median was 4.70 seconds with quota waits excluded.
- All four development runs and rubrics are complete. GLM-4.7 Flash was selected on 32 shared pairs with a 1.21/2 combined quality score and a 6.86 s median. Snowflake is the selected local encoder. See the [development comparison](comparison.md).
- The [GLM holdout](glm_4_7_flash/holdout.json) and [review rubric](glm_4_7_flash/holdout.rubric.json) are complete. The median time for both answers was 6.86 s across 137 shared pairs. See [Run 2 comparison](comparison.md).
- All 47 backend tests and the React build passed. The validator confirmed 250 questions, 596 gold verses and no split overlap.
- Credentials are configured in the ignored backend environment file. Never print them or put them into a report. Ollama must be running locally for Snowflake. Leave the current Qdrant directory and model settings intact.

## Check progress and resume

Use PowerShell from the project root. Check for an active runner before restarting. Do not launch a second copy while one owns Qdrant.

```powershell
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'backend.run_comparison' } | Select-Object ProcessId, CreationDate
Get-ChildItem evals/run_2/*/development.json | ForEach-Object {
    $report = Get-Content -Raw -Encoding utf8 $_.FullName | ConvertFrom-Json
    [pscustomobject]@{ Model = $_.Directory.Name; Saved = $report.summary.cases_attempted; Errors = $report.summary.cases_with_errors }
}
```

When the runner has stopped, this command resumes matching checkpoints, retries failed cases and keeps completed grades. The process needs network access to the providers and local Ollama. Provider cooldown timestamps persist in `.state/`.

```powershell
$env:USE_TF = '0'
.venv/Scripts/python.exe -u -m backend.run_comparison
```

## Prior handoff checklist

1. Let the active runner finish the GLM holdout. Each model's development report and rubric are complete. Preserve existing holdout reviews. The runner uses answer hashes to detect changes.
2. Review every outstanding answer against the expected facts, supplied history and the evidence rows whose `llama_position` equals the citation number. Score correctness and support separately, 0–2, with reasons. Negative cases with no gold require only correctness and an outcome. No citation credit for a marker alone. Current grades are by Codex using answers and relevant lines of cited passages, without independent human review.
3. Rerun the same command. It validates reviews and compares common paired cases. Select among models under 10 seconds median for both answers by average correctness and support, then fewer unsupported negative answers, then latency. If all miss, review the tradeoff before choosing a slower one.
4. The winner is locked in `finalist.json` before its 200 held-out cases. Grade the holdout rubric and run the command again to publish `selection.json`. Verify the active chatbot with the winner, finish the run and root README tables, and review the comparison, limitations, quota waits and failures. Run 2 should keep the original retrieval settings.
5. See [operating notes](../../backend/evals/README.md) for commands and recovery. The CLI handles the 250 cases. React retains the 31-case benchmark.

No deployment or restart is needed to preserve these checkpoints.
