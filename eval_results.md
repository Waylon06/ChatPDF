# Retrieval Evaluation Results

Baseline established 2026-12-23. Document: Attention Is All You Need (NIPS 2017).
Config: all-MiniLM-L6-v2, chunk 500 / overlap 100, per-page chunking,
top-10 candidates -> adjacent dedup -> top-3, distance threshold 1.6.
Run: `uv run python eval.py NIPS-2017-attention-is-all-you-need-Paper.pdf`

## Baseline (MiniLM, threshold 1.6)

| Question | Expected | Top-3 pages | Best distance | Hit |
|---|---|---|---|---|
| purpose of this paper | 1, 2 | 10, 8, 2 | 1.548 | yes |
| multi-head attention | 4, 5 | 5, 4, 2 | 0.838 | yes |
| encoder layers | 2 | 2, 3, 5 | 0.746 | yes |
| positional encoding | 5, 6 | 3, 2, 2 | 0.800 | **no** |

| scaled dot-product / sqrt(d_k) | 4 | 4, 6, 6 | 0.789 | yes |
| training data | 7 | 7, 9, 8 | 1.147 | yes |
| BLEU score | 1, 8 | 2, 8, 1 | 1.347 | yes |
| capital of France (out) | - | - | 1.775 | refused |
| cook fried rice (out) | - | - | 1.692 | refused |
| World Cup 2022 (out) | - | - | 1.779 | refused |

Hit@3: 6/7 = 86%. Refusal accuracy: 3/3. False refusals: 0.

Notes:
- Positional encoding is the only miss: retrieval returns architecture
  chunks (pages 3, 2, 2) instead of section 3.5 (pages 5-6).
- Purpose question is closest to the threshold: best 1.548 vs 1.6,
  margin only 0.05. In-doc max 1.548, out-of-doc min 1.692.
- Sanity check: threshold temporarily set to 1.0 -> false refusals
  rose to 3 (purpose, training data, BLEU), as expected. Restored to 1.6.

## Earlier experiment: bge-small-en-v1.5 (2026-12-22, reverted)

Best distances on 6 calibration questions, no prefix / with query prefix:
purpose 0.845 / 0.918, multi-head 0.403, encoder layers 0.432,
capital of France 0.947, fried rice 1.061, World Cup 0.806 / 0.824.
Ranking improved (abstract entered top-3) but in/out distances overlap
(World Cup closer than purpose), so threshold refusal breaks.
Reverted to MiniLM. Revisit only with LLM-based refusal.

## Experiment 1: top-3 → top-5 (2026-12-24)

Diagnosis first: for "how does positional encoding work", the expected
pages [5, 6] were in the top-10 candidates but ranked 5th, 7th and 8th
(chunk 32 dist 1.076, chunk 33 dist 1.132, chunk 38 dist 1.191).
The top-3 were pages [3, 2, 2] — structure paragraphs that mention
positional encoding in passing. Semantic retrieval cannot distinguish
"mentions" from "explains": section 3.5 (p5–6) is full of formulas and
sinusoids, so its embedding sits farther from the question.

Change: return top-5 chunks instead of top-3 (candidate pool stays
top-10, dedup and threshold unchanged). One variable only.

Result: Hit@5 7/7 = 100% (baseline Hit@3 6/7 = 86%; note the metric
changed, so the two numbers are not directly comparable), refusal
accuracy 3/3, false refusals 0.

Decision: keep top-5. Trade-off: prompt grows from ~1500 to ~2500
characters (+67% context tokens) and the extra chunks are less
relevant, which may add noise to answers. Retrieval eval cannot
measure that cost; it needs answer-quality evaluation later. At the
current scale, having the correct chunk in context matters more.

## Experiment 2: chunk size 500 -> 300 (rejected)
Hypothesis: smaller chunks concentrate the abstract/introduction content
and push reference-list noise out of the top-5.
Result: Hit@5 6/7 (purpose missed entirely, top-5 all references/
acknowledgements), refusal 2/3 (France 1.594 < 1.6, no longer refused).
Smaller chunks made reference chunks purer title lists, which match
"purpose of this paper" topically even better. Rolled back to 500/100.

## Experiment 3: filter reference-list chunks (kept)
Signal check first: [n] citation density does not separate references
from body (body chunk 12 has 3, table chunk 56 has 7). arXiv count
does: every reference chunk has >=2, no body chunk has any.
Filter in process_pdf before embedding (arXiv count >= 2 dropped,
12 chunks). Result: Hit@5 7/7, refusal 3/3, false refusals 0, other
9 questions unchanged; purpose top-5 [10,8,2,3,10] -> [8,2,3,6,1],
best 1.548 -> 1.559, and answer_eval purpose flipped from false
refusal to correct with [p.2] citation.
Limitation: arXiv signal is corpus-specific; a PDF without arXiv
references would not be filtered.

## Experiment 4: partial-answer clause in prompt (kept)
The grounded prompt was all-or-nothing (answer, or say "does not
mention"), so the LLM refused whenever it was unsure: sqrt(d_k) was a
false refusal with retrieval unchanged (best 0.789). Added one clause
to build_prompt: if the content only partially answers, answer with
what it does say and note what is missing instead of refusing.
Result (answer_eval): 7 correct, 1 partial, 0 false refusals, refusal
3/3. Refusal held because out-of-document questions are stopped by
the distance gate before the LLM; loosening the prompt cannot leak
them. Two layers, separate jobs: gate guards refusal, prompt guards
answer quality.
