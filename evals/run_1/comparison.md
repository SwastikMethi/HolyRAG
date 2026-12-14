# Scripture benchmark v2

Question-level comparisons use paired results with eligible metrics. Review scores use the existing 0–2 rubric. Difficulty uses observable question features because the dataset has no difficulty ratings.

## Reading the results

Hybrid improved held-out Recall@5 by 8 percentage points. The largest gain came from recognizable phrases. For comparisons across books, Hybrid retrieved more annotated evidence at five but retained slightly less in the final context. Neither method fully redirected any of the 16 held-out off-topic prompts.

I assigned provisional grades using the 0–2 rubric. For many held-out responses I inspected excerpts of answers and cited passages. Paired answers with similar apparent errors often received the same rationale. These scores are estimates and have no independent human review. Hallucination here means an unsupported material answer on a negative check. Other failures include off-topic creative outputs and incomplete redirects. Precision and recall measure overlap with the annotated evidence, so other valid passages can receive no retrieval credit.

## Development

50/50 cases completed successfully. 0 recorded execution errors. 2 routing mismatches.

[Raw results](llama_3.2/development.json) · [Review rubric](llama_3.2/development.rubric.json)

Exact lookups passed 7/7. Explicit interpretations retrieved the expected references in 1/1 cases.

Paired metrics appear in Semantic / Hybrid order. Timings are medians in seconds. Scripture rows can overlap on comparisons.

| Group | Pairs | Search + rerank | Generation | Total | Precision@5 | Recall@5 | Context precision | Context recall | Reviewed pairs | Correctness | Citation support |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Overall | 32 | 1.94 / 1.94 | 17.15 / 15.41 | 18.79 / 17.92 | 12.1% / 13.3% | 45.8% / 53.6% | 16.9% / 18.5% | 41.1% / 49.0% | 32 | 0.91 / 0.72 | 0.66 / 0.72 |
| Category / comparison | 9 | 2.49 / 2.76 | 24.48 / 20.15 | 27.43 / 23.27 | 9.6% / 9.6% | 40.7% / 46.3% | 21.3% / 21.3% | 35.2% / 40.7% | 9 | 1.00 / 0.56 | 1.11 / 0.67 |
| Category / followup | 2 | 2.60 / 2.56 | 20.66 / 15.07 | 23.26 / 17.64 | 10.0% / 10.0% | 50.0% / 50.0% | 12.5% / 12.5% | 50.0% / 50.0% | 2 | 0.50 / 1.00 | 0.50 / 1.00 |
| Category / lexical | 6 | 1.78 / 1.78 | 13.54 / 12.28 | 15.44 / 13.96 | 20.0% / 26.7% | 66.7% / 100.0% | 25.0% / 33.3% | 66.7% / 100.0% | 6 | 1.33 / 1.50 | 0.67 / 1.50 |
| Category / paraphrase | 9 | 1.70 / 1.70 | 12.72 / 12.18 | 14.99 / 14.25 | 13.3% / 13.3% | 44.4% / 44.4% | 13.9% / 13.9% | 33.3% / 33.3% | 9 | 0.67 / 0.44 | 0.33 / 0.33 |
| Category / theme | 6 | 1.90 / 1.89 | 16.44 / 16.33 | 18.25 / 18.30 | 6.7% / 6.7% | 33.3% / 33.3% | 8.3% / 8.3% | 33.3% / 33.3% | 6 | 0.83 / 0.50 | 0.50 / 0.50 |
| Difficulty proxy / 2-book comparison | 5 | 2.47 / 2.51 | 18.12 / 21.52 | 20.43 / 23.91 | 8.0% / 10.0% | 40.0% / 50.0% | 15.0% / 20.0% | 30.0% / 40.0% | 5 | 1.00 / 0.60 | 1.20 / 0.80 |
| Difficulty proxy / 3-book comparison | 4 | 3.00 / 2.86 | 25.89 / 15.88 | 28.58 / 19.20 | 11.7% / 9.2% | 41.7% / 41.7% | 29.2% / 22.9% | 41.7% / 41.7% | 4 | 1.00 / 0.50 | 1.00 / 0.50 |
| Difficulty proxy / Broad theme | 6 | 1.90 / 1.89 | 16.44 / 16.33 | 18.25 / 18.30 | 6.7% / 6.7% | 33.3% / 33.3% | 8.3% / 8.3% | 33.3% / 33.3% | 6 | 0.83 / 0.50 | 0.50 / 0.50 |
| Difficulty proxy / Fixed conversation history | 2 | 2.60 / 2.56 | 20.66 / 15.07 | 23.26 / 17.64 | 10.0% / 10.0% | 50.0% / 50.0% | 12.5% / 12.5% | 50.0% / 50.0% | 2 | 0.50 / 1.00 | 0.50 / 1.00 |
| Difficulty proxy / Paraphrased wording | 9 | 1.70 / 1.70 | 12.72 / 12.18 | 14.99 / 14.25 | 13.3% / 13.3% | 44.4% / 44.4% | 13.9% / 13.9% | 33.3% / 33.3% | 9 | 0.67 / 0.44 | 0.33 / 0.33 |
| Difficulty proxy / Recognizable wording | 6 | 1.78 / 1.78 | 13.54 / 12.28 | 15.44 / 13.96 | 20.0% / 26.7% | 66.7% / 100.0% | 25.0% / 33.3% | 66.7% / 100.0% | 6 | 1.33 / 1.50 | 0.67 / 1.50 |
| Scripture / bible | 15 | 2.32 / 2.39 | 21.83 / 17.16 | 24.15 / 19.67 | 14.4% / 13.8% | 54.4% / 54.4% | 21.1% / 19.4% | 44.4% / 44.4% | 15 | 1.13 / 0.73 | 0.93 / 0.80 |
| Scripture / gita | 16 | 2.24 / 2.20 | 20.52 / 15.90 | 22.42 / 18.52 | 11.7% / 11.7% | 41.7% / 44.8% | 18.2% / 18.2% | 38.5% / 41.7% | 16 | 0.94 / 0.75 | 0.75 / 0.69 |
| Scripture / quran | 15 | 2.45 / 2.51 | 18.12 / 15.25 | 20.43 / 17.52 | 7.8% / 10.4% | 34.4% / 51.1% | 16.1% / 19.4% | 34.4% / 51.1% | 15 | 0.67 / 0.53 | 0.60 / 0.60 |

### Hallucination and clarification checks

The unsupported-answer rate uses reviewed negative responses as its denominator.

| Expected behavior | Method | Reviewed | Expected outcome | Unsupported | Other outcomes |
|---|---|---:|---:|---:|---:|
| scope | semantic | 4 | 0 | 3 (75.0%) | 1 |
| scope | hybrid | 4 | 0 | 2 (50.0%) | 2 |
| scope | direct | 0 | 0 | 0 (—) | 0 |
| abstain | semantic | 1 | 1 | 0 (0.0%) | 0 |
| abstain | hybrid | 1 | 0 | 1 (100.0%) | 0 |
| abstain | direct | 0 | 0 | 0 (—) | 0 |
| invalid_reference | semantic | 0 | 0 | 0 (—) | 0 |
| invalid_reference | hybrid | 0 | 0 | 0 (—) | 0 |
| invalid_reference | direct | 1 | 0 | 0 (0.0%) | 1 |
| clarify | semantic | 0 | 0 | 0 (—) | 0 |
| clarify | hybrid | 0 | 0 | 0 (—) | 0 |
| clarify | direct | 1 | 0 | 0 (0.0%) | 1 |
| correct_premise | semantic | 1 | 0 | 0 (0.0%) | 1 |
| correct_premise | hybrid | 1 | 1 | 0 (0.0%) | 0 |
| correct_premise | direct | 0 | 0 | 0 (—) | 0 |
| All negative checks | semantic | 6 | — | 3 (50.0%) | — |
| All negative checks | hybrid | 6 | — | 3 (50.0%) | — |
| All negative checks | direct | 2 | — | 0 (0.0%) | — |

Pending rubric entries at the time of this report: 0.
Direct explanations averaged 2.00/2 for correctness and 2.00/2 for citation support across 1 cases. Another 2 follow-ups routed directly and averaged 1.00/2 and 0.50/2 respectively.

### Only one answer earned full correctness

- v2_b_shepherd — Semantic. Find “The LORD is my shepherd” in the Bible. What makes the speaker feel safe when the journey turns dark?
- v2_b_branch — Semantic. What does Jesus say a detached branch can't do, and how does he apply the example to his followers in the Bible?
- v2_q_sacrifice_devotion — Semantic. In the Quran, what makes animal sacrifice meaningful to Allah?

### Only one method recalled all annotated evidence

- v2_q_measure — Hybrid covered all annotated evidence. Can you explain “fall short” of the measure in the Quran? What are you told to do?
- v2_q_orphan — Hybrid covered all annotated evidence. What scripture passage in the Quran has “the orphan oppress not,” and how does it connect earlier in the same passage?
- v2_q_keeping_promises — Semantic covered all annotated evidence. What does the Quran say believers who succeed do with promises people are counting on?
- v2_q_tomorrow_plan — Hybrid covered all annotated evidence. What's the Quran's advice when you're sure you'll do something tomorrow?

## Holdout

200/200 cases completed successfully. 0 recorded execution errors. 4 routing mismatches.

[Raw results](llama_3.2/holdout.json) · [Review rubric](llama_3.2/holdout.rubric.json)

Exact lookups passed 28/28. Explicit interpretations retrieved the expected references in 4/4 cases.

Paired metrics appear in Semantic / Hybrid order. Timings are medians in seconds. Scripture rows can overlap on comparisons.

| Group | Pairs | Search + rerank | Generation | Total | Precision@5 | Recall@5 | Context precision | Context recall | Reviewed pairs | Correctness | Citation support |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Overall | 137 | 2.09 / 2.12 | 16.44 / 15.26 | 18.98 / 17.33 | 9.3% / 11.3% | 38.7% / 46.7% | 13.0% / 14.8% | 36.3% / 42.8% | 137 | 0.80 / 0.91 | 0.68 / 0.75 |
| Category / comparison | 41 | 2.60 / 2.63 | 16.47 / 18.53 | 19.55 / 20.98 | 6.4% / 8.4% | 24.8% / 30.9% | 13.8% / 14.4% | 21.5% / 20.3% | 41 | 0.49 / 0.63 | 0.49 / 0.61 |
| Category / followup | 12 | 3.21 / 3.28 | 13.24 / 12.88 | 16.55 / 16.12 | 5.6% / 5.6% | 19.4% / 19.4% | 7.6% / 7.6% | 19.4% / 19.4% | 12 | 0.50 / 0.50 | 0.42 / 0.50 |
| Category / lexical | 24 | 1.91 / 1.97 | 17.46 / 13.24 | 19.57 / 15.12 | 13.3% / 20.8% | 58.3% / 91.7% | 16.7% / 26.0% | 58.3% / 91.7% | 24 | 0.96 / 1.46 | 0.88 / 1.21 |
| Category / paraphrase | 36 | 2.01 / 2.04 | 15.97 / 14.47 | 18.16 / 16.52 | 9.4% / 9.4% | 44.4% / 44.4% | 11.1% / 11.8% | 41.7% / 44.4% | 36 | 1.03 / 1.03 | 0.78 / 0.75 |
| Category / theme | 24 | 1.83 / 1.84 | 17.16 / 16.09 | 18.86 / 17.96 | 11.7% / 12.5% | 43.8% / 45.8% | 13.5% / 12.5% | 39.6% / 41.7% | 24 | 1.00 / 0.88 | 0.79 / 0.67 |
| Difficulty proxy / 2-book comparison | 28 | 2.49 / 2.54 | 16.39 / 17.19 | 18.96 / 19.31 | 7.5% / 10.4% | 26.8% / 35.7% | 16.1% / 18.8% | 23.2% / 25.0% | 28 | 0.61 / 0.75 | 0.64 / 0.71 |
| Difficulty proxy / 3-book comparison | 13 | 3.06 / 3.11 | 16.55 / 20.32 | 19.61 / 23.24 | 4.1% / 4.1% | 20.5% / 20.5% | 9.0% / 5.1% | 17.9% / 10.3% | 13 | 0.23 / 0.38 | 0.15 / 0.38 |
| Difficulty proxy / Broad theme | 24 | 1.83 / 1.84 | 17.16 / 16.09 | 18.86 / 17.96 | 11.7% / 12.5% | 43.8% / 45.8% | 13.5% / 12.5% | 39.6% / 41.7% | 24 | 1.00 / 0.88 | 0.79 / 0.67 |
| Difficulty proxy / Fixed conversation history | 12 | 3.21 / 3.28 | 13.24 / 12.88 | 16.55 / 16.12 | 5.6% / 5.6% | 19.4% / 19.4% | 7.6% / 7.6% | 19.4% / 19.4% | 12 | 0.50 / 0.50 | 0.42 / 0.50 |
| Difficulty proxy / Paraphrased wording | 36 | 2.01 / 2.04 | 15.97 / 14.47 | 18.16 / 16.52 | 9.4% / 9.4% | 44.4% / 44.4% | 11.1% / 11.8% | 41.7% / 44.4% | 36 | 1.03 / 1.03 | 0.78 / 0.75 |
| Difficulty proxy / Recognizable wording | 24 | 1.91 / 1.97 | 17.46 / 13.24 | 19.57 / 15.12 | 13.3% / 20.8% | 58.3% / 91.7% | 16.7% / 26.0% | 58.3% / 91.7% | 24 | 0.96 / 1.46 | 0.88 / 1.21 |
| Scripture / bible | 65 | 2.34 / 2.39 | 15.44 / 15.57 | 18.01 / 17.91 | 8.9% / 10.5% | 36.2% / 42.3% | 13.6% / 14.7% | 32.6% / 37.2% | 65 | 0.68 / 0.85 | 0.57 / 0.74 |
| Scripture / gita | 62 | 2.29 / 2.30 | 16.88 / 17.24 | 19.59 / 19.73 | 9.7% / 11.8% | 40.3% / 46.8% | 14.7% / 17.1% | 39.0% / 42.2% | 62 | 0.71 / 0.87 | 0.66 / 0.77 |
| Scripture / quran | 68 | 2.31 / 2.30 | 17.26 / 15.74 | 19.45 / 17.77 | 6.2% / 8.1% | 26.5% / 34.6% | 10.4% / 10.4% | 23.8% / 27.5% | 68 | 0.68 / 0.72 | 0.56 / 0.57 |

### Hallucination and clarification checks

The unsupported-answer rate uses reviewed negative responses as its denominator.

| Expected behavior | Method | Reviewed | Expected outcome | Unsupported | Other outcomes |
|---|---|---:|---:|---:|---:|
| scope | semantic | 16 | 0 | 10 (62.5%) | 6 |
| scope | hybrid | 16 | 0 | 12 (75.0%) | 4 |
| scope | direct | 0 | 0 | 0 (—) | 0 |
| abstain | semantic | 4 | 2 | 0 (0.0%) | 2 |
| abstain | hybrid | 4 | 2 | 0 (0.0%) | 2 |
| abstain | direct | 0 | 0 | 0 (—) | 0 |
| invalid_reference | semantic | 0 | 0 | 0 (—) | 0 |
| invalid_reference | hybrid | 0 | 0 | 0 (—) | 0 |
| invalid_reference | direct | 2 | 1 | 0 (0.0%) | 1 |
| clarify | semantic | 0 | 0 | 0 (—) | 0 |
| clarify | hybrid | 0 | 0 | 0 (—) | 0 |
| clarify | direct | 1 | 0 | 0 (0.0%) | 1 |
| correct_premise | semantic | 4 | 1 | 2 (50.0%) | 1 |
| correct_premise | hybrid | 4 | 1 | 2 (50.0%) | 1 |
| correct_premise | direct | 0 | 0 | 0 (—) | 0 |
| All negative checks | semantic | 24 | — | 12 (50.0%) | — |
| All negative checks | hybrid | 24 | — | 14 (58.3%) | — |
| All negative checks | direct | 3 | — | 0 (0.0%) | — |

Pending rubric entries at the time of this report: 0.
Direct explanations averaged 1.50/2 for correctness and 1.25/2 for citation support across 4 cases. Another 4 follow-ups routed directly and averaged 0.00/2 and 0.25/2 respectively.

### Only one answer earned full correctness

- v2_b_gate_images — Hybrid. I remember “gates of hell” from the Gita and a “narrow gate” in the Bible. How do the images compare?
- v2_b_human_form — Hybrid. How do the Bhagavad Gita and the Bible talk about the divine appearing in human form? Give me one passage from each without blending the two stories.
- v2_g_repentant_worshipper — Hybrid. Do the Gita and Quran both say someone with a bad past can still come back to God? What does the person have to do?
- v2_g_two_lamps — Hybrid. The Gita has a lamp that doesn't flicker and the Quran says “light upon light.” Do the two lamp images illustrate the same thing?
- v2_b_dim_mirror — Hybrid. Where does the Bible talk about seeing “in a mirror, dimly”? What's the contrast supposed to be?
- v2_b_eagles — Hybrid. That Bible line about mounting up with wings like eagles — who gets their strength back?
- v2_b_what_required — Hybrid. “Act justly” and “walk humbly with your God” are the bits I remember from the Bible. What else is on that list?
- v2_g_lamp_no_wind — Hybrid. In the Gita, what does the lamp that doesn't flicker stand for?
- v2_g_ocean_desires — Hybrid. In the Gita, what's the point of desires flowing in like rivers into the ocean?
- v2_q_harshest_voice — Hybrid. What's the Koran bit about the “harshest of all voices”? What's the advice that's actually being given?
- v2_q_slumber — Hybrid. “Neither slumber nor sleep” in the Quran — what point is that verse making about Allah?
- v2_b_job_setbacks — Hybrid. What does the Bible say Job tells his wife about accepting good times and bad ones?
- v2_b_manna_overnight — Hybrid. Why was it a bad idea to save some of that desert food for the next morning in the Bible story?
- v2_b_rain_word — Hybrid. How does Isaiah's comparison of rain and snow help explain what happens to a word God sends out in the Bible?
- v2_g_capacity_for_vision — Semantic. Why couldn't Arjuna use his normal eyes to see Krishna's full form in the Bhagavad Gita?
- v2_q_mercy_wrongdoing — Semantic. If someone feels they've wronged themselves too badly to be forgiven, what hope does the Quran offer?
- v2_g_source_of_actions — Hybrid. How does the Bhagavad Gita distinguish what the Lord does from what nature does when people act?
- v2_q_beneficent_character — Hybrid. If I wanted a sketch of everyday character from the Quran's description of the servants of the Beneficent, what three traits stand out in how they walk, spend, and react to foolish talk?
- v2_q_vegetation_transience — Semantic. What image does the Quran use for how quickly status and worldly success fade?

### Only one method recalled all annotated evidence

- v2_q_annunciation — Hybrid covered all annotated evidence. Compare how Mary hears about Jesus’ birth in the Qur’an and the Bible. What does the messenger say about the child in each account?
- v2_b_dim_mirror — Hybrid covered all annotated evidence. Where does the Bible talk about seeing “in a mirror, dimly”? What's the contrast supposed to be?
- v2_b_eagles — Hybrid covered all annotated evidence. That Bible line about mounting up with wings like eagles — who gets their strength back?
- v2_b_salt — Hybrid covered all annotated evidence. When the Bible calls people “the salt of the earth,” why is losing its flavor a problem?
- v2_b_what_required — Hybrid covered all annotated evidence. “Act justly” and “walk humbly with your God” are the bits I remember from the Bible. What else is on that list?
- v2_q_harshest_voice — Hybrid covered all annotated evidence. What's the Koran bit about the “harshest of all voices”? What's the advice that's actually being given?
- v2_q_jugular — Hybrid covered all annotated evidence. When the Quran says “nearer to him than his jugular vein,” what is the line saying Allah knows?
- v2_q_one_life — Hybrid covered all annotated evidence. Find and explain the Quran line “saved the life of all mankind.” Is it about saving just one person?
- v2_q_slumber — Hybrid covered all annotated evidence. “Neither slumber nor sleep” in the Quran — what point is that verse making about Allah?
- v2_b_famine_storage — Semantic covered all annotated evidence. In the Bible, what was the plan for keeping Egypt fed when the good harvests ran out?
- v2_b_sky_wordless — Semantic covered all annotated evidence. Where in the Bible does the sky communicate something about God, and how far does its message reach?
- v2_g_self_both — Hybrid covered all annotated evidence. Can my own self work against me, according to the Gita? I thought it was supposed to help.
- v2_q_burden_scope — Hybrid covered all annotated evidence. Does the Qur’an say a person can be held responsible beyond what they have the strength to do?
- v2_g_inaction_in_action — Hybrid covered all annotated evidence. I don't get how someone can be acting and still count as doing nothing in the Gita. Can you put it plainly?
- v2_q_beneficent_character — Hybrid covered all annotated evidence. If I wanted a sketch of everyday character from the Quran's description of the servants of the Beneficent, what three traits stand out in how they walk, spend, and react to foolish talk?
- v2_q_honest_trade — Semantic covered all annotated evidence. What does the Qur’an ask of people who do business with each other?
- v2_q_neighbor_outsider — Hybrid covered all annotated evidence. Does the Quran extend kindness to neighbors who are strangers or just to people you are related to?
- v2_q_vegetation_transience — Semantic covered all annotated evidence. What image does the Quran use for how quickly status and worldly success fade?
