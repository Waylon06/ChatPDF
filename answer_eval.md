# Answer quality check (manual)

Prompt version: grounded + page citations (2026-12-25)
Model: deepseek-flash, thinking disabled

| Question | Expected pages | Best distance | Answer | Correct? | Citation correct? |
|---|---|---|---|---|---|
| what is the purpose of this paper | [1, 2] | 1.548 | The PDF does not mention this.  no (false refusal) | n/a |
| what is multi-head attention | [4, 5] | 0.838 | Based on the PDF content, Multi-Head Attention is described as consisting of several attention layers running in parallel [p.4]. The formula given is:  MultiHead(Q,K,V) = Concat(head₁,...,headₕ)Wᴼ  where headᵢ = Attention(QWᵢᵠ, KWᵢᴷ, VWᵢⱽ) [p.5]  The projections are parameter matrices Wᵢᵠ ∈ ℝ^(dmodel×dk), Wᵢᴷ ∈ ℝ^(dmodel×dk), Wᵢⱽ ∈ ℝ^(dmodel×dv), and Wᴼ ∈ ℝ^(hdv×dmodel). In this work they employ h = 8 parallel attention layers, or heads, and for each of these they use dk = dv = dmodel/h = 64 [p.5].  yes | yes |
| how many layers does the encoder have | [2] | 0.746 | The encoder is composed of a stack of N = 6 identical layers [p.2].  yes | yes |
| how does positional encoding work | [5, 6] | 0.800 | The PDF does not mention how positional encoding works in detail. It only states that information about the relative or absolute position of the tokens must be injected by adding "positional encodings" to the input embeddings [p.5].  partial | yes |
| why is scaled dot-product attention divided by sqrt(d_k) | [4] | 0.789 | Based on the PDF content, the reason scaled dot-product attention is divided by √d_k is not explicitly stated. The PDF only describes the procedure: "query with all keys, divide each by √d_k, and apply a softmax function to obtain the weights on the values" [p.4]. It does mention that "additive attention outperforms dot product attention without scaling for larger values of d_k" [p.4], but it does not explain the reasoning behind dividing by √d_k.  The PDF does not mention this.  partial | yes |
| what training data was used | [7] | 1.147 | The training data used was the standard WMT 2014 English-German dataset consisting of about 4.5 million sentence pairs [p.7].  yes | yes |
| what BLEU score did the Transformer achieve | [1, 8] | 1.347 | The Transformer achieved a BLEU score of 28.4 on the WMT 2014 English-to-German translation task [p.8].  yes | yes |
| what is the capital of France | refuse | 1.775 | No relevant information found in the PDF for your question.  yes (refused) | n/a |
| how to cook fried rice | refuse | 1.692 | No relevant information found in the PDF for your question.  yes (refused) | n/a |
| who won the World Cup 2022 | refuse | 1.779 | No relevant information found in the PDF for your question.  yes (refused) | n/a |

## Findings (2026-12-24, rerun 2026-12-25)

5 correct, 2 partial, 1 false refusal, 3 correct refusals.

- Purpose question: best distance 1.548 passed the threshold gate, but
  the LLM still answered "The PDF does not mention this." Diagnosis
  (2026-12-25): 4 of the top-5 chunks are noise (two reference-list
  chunks, experiment details, masking); only one chunk (p.2, "the first
  transduction model relying entirely on self-attention") states the
  purpose, ranked 3rd. Semantic search matched the topic ("paper" ~
  reference titles), not the answer. Hit@5 hit the expected page but
  context quality was poor.
- Positional encoding: partial — states the idea, omits the sinusoid
  formula. sqrt(d_k): partial — restates p.4, misses the stated reason
  (large dot products push softmax into tiny-gradient regions).
- All 3 out-of-document questions were refused by the distance gate
  before the LLM was called, as designed.
- Chunk size 300 was tried to fix the purpose question and rejected
  (see eval_results.md Experiment 2): reference chunks became purer
  title lists and crowded out the answer entirely.

Next: filter reference-list chunks or add reranking.
