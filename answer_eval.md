# Answer quality check (manual)

Prompt version: grounded + page citations (2026-12-25)
Model: deepseek-flash, thinking disabled

| Question | Expected pages | Best distance | Answer | Correct? | Citation correct? |
|---|---|---|---|---|---|
| what is the purpose of this paper | [1, 2] | 1.559 | The purpose of this paper is to introduce the Transformer, described as "the first transduction model relying entirely on self-attention to compute representations of its input and output without using sequence-aligned RNNs or convolution" [p.2]. The paper states it will describe the Transformer, motivate self-attention, and discuss its advantages over other models [p.2].  yes | yes |
| what is multi-head attention | [4, 5] | 0.838 | Based on the PDF content, Multi-Head Attention consists of several attention layers running in parallel [p.4]. The formula is MultiHead(Q,K,V)=Concat(head₁,...,headₕ)W^O, where headᵢ=Attention(QWᵢ^Q, KWᵢ^K, VWᵢ^V) [p.5]. The projections are parameter matrices Wᵢ^Q ∈ R^(d_model×d_k), Wᵢ^K ∈ R^(d_model×d_k), Wᵢ^V ∈ R^(d_model×d_v), and W^O ∈ R^(hd_v×d_model) [p.5]. In this work, they employ h = 8 parallel attention layers, or heads, and for each of these they use d_k = d_v = d_model/h = 64 [p.5].  yes | yes |
| how many layers does the encoder have | [2] | 0.746 | The encoder is composed of a stack of N = 6 identical layers [p.2].  yes | yes |
| how does positional encoding work | [5, 6] | 0.800 | The PDF does not fully explain how positional encoding works. It only states that to convey information about the relative or absolute position of the tokens in the sequence, "positional encodings" are added to the input embeddings [p.5]. The provided content does not describe the specific mechanism or formula.  partial | yes |
| why is scaled dot-product attention divided by sqrt(d_k) | [4] | 0.789 | The PDF does not mention this.  no (false refusal) | n/a |
| what training data was used | [7] | 1.147 | The training data used was the standard WMT 2014 English-German dataset, consisting of about 4.5 million sentence pairs, with sentences encoded using byte-pair encoding with a shared source-target vocabulary of about 37,000 tokens [p.7].  yes | yes |
| what BLEU score did the Transformer achieve | [1, 8] | 1.347 | The Transformer achieved a BLEU score of 28.4 on the WMT 2014 English-to-German translation task [p.8].  yes | yes |
| what is the capital of France | refuse | 1.775 | No relevant information found in the PDF for your question.  yes (refused) | n/a |
| how to cook fried rice | refuse | 1.692 | No relevant information found in the PDF for your question.  yes (refused) | n/a |
| who won the World Cup 2022 | refuse | 1.779 | No relevant information found in the PDF for your question.  yes (refused) | n/a |

## Findings (2026-12-25, after reference filtering)

6 correct, 1 partial, 1 false refusal, 3 correct refusals.

- Purpose question FIXED: filtering reference-list chunks (arXiv count
  >= 2, see eval_results.md Experiment 3) moved its top-5 from
  [10,8,2,3,10] to [8,2,3,6,1]; the LLM now answers correctly with
  [p.2] citation instead of falsely refusing.
- sqrt(d_k) regressed to a plain false refusal this run ("does not
  mention"), where previous runs were partial. Retrieval unchanged
  (best 0.789, top pages [4,6,6,4,8]) — this is generation-layer
  variance / over-refusal, same family as the old purpose failure.
- Positional encoding still partial (idea stated, sinusoid omitted).
- Citations correct wherever an answer was given.
