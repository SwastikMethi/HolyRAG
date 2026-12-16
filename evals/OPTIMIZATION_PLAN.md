# Retrieval optimization roadmap

| Run | Development | Holdout | Decision |
|---|---:|---:|---|
| [1](run_1/README.md) | 50/50 | 200/200 | Archived |
| [2](run_2/comparison.md) | 50/50 | 200/200 | Approved baseline |
| [3](run_3/comparison.md) | 50/50 | Deferred | Archived without promotion |
| 4 | Skipped | Skipped | Quotation matching skipped |
| [5](run_5/comparison.md) | 400/400 | Deferred | Archived without promotion |

The [restructuring](../docs/RESTRUCTURING.md) preserves the approved Snowflake, BM25, RRF, MiniLM and GLM workflow. No numbered evaluation was added. Original decision fields inside the numbered folders reflect publication time.

## Next proposal to review

1. Audit the pinned editions for editorial insertions, placeholders, translation alignment, duplicate coordinates, punctuation and whitespace. Review the marked sentence in Gita 8:22 before changing it. Preserve source wording, the two verified restorations and four Bible numbering gaps. Record corrections and provenance separately.
2. Plan an ingestion metadata service for reviewed chapter titles, topics, keywords, entities, speakers, listeners, summaries, modern paraphrases, hypothetical questions and verified related verses. Leave uncertain attributes empty. Keep generated descriptions separate from scripture and prevent evaluation questions from entering enrichment.
3. Build an isolated searchable representation for BM25 and Snowflake. Test each enrichment independently and in combination. Keep citation text and direct lookups tied to canonical records.
4. Compare frozen development queries against the approved baseline. Then consider reranker depth, smaller expansion windows and a context selection service. Grade answers on the final approved configuration.

## Decision gates

Save progress after each case. Resume matching checkpoints only. Compare identical development cases and report precision, recall, F1, complete coverage, exact results, failures and timing. Record enrichment cost separately. Preserve all past reports and grades. Mark a run complete only after verifying the results and publishing a comparison. Pause for approval after each comparison. Reserve the final 200 cases for the approved configuration and acknowledge prior inspection of the historical holdout.
