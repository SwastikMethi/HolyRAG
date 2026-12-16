# Run 3 · Query decomposition and follow-ups

Run 2 provides the GLM-4.7 Flash and Snowflake control. Run 3 resolves dependent follow-ups and decomposes comparisons into per-scripture searches shared by Semantic and Hybrid. See the [master plan](../OPTIMIZATION_PLAN.md) for checkpoints and the [handoff](PROGRESS.md) for status.

The development evaluation finished all 50 v2 cases. All seven exact checks passed, and all applicable answers were reviewed. On the 33 shared answerable pairs, Hybrid mean correctness went from 51.5% to 50.0%, and its context recall fell from 47.5% to 45.5%. Median time for both answers rose from 7.03s to 10.57s.

The planner recovered one follow-up previously routed as a direct lookup, fell back on five of 13 planned turns, and missed the implicit Bible scope in the Lord's Prayer comparison. The candidate awaits a decision. See the [full comparison](comparison.md).
