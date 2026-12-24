# Answer quality check (manual)

Prompt version: grounded + page citations (2026-12-24)
Model: deepseek-flash, thinking disabled

| Question | Expected pages | Best distance | Answer | Correct? | Citation correct? |
|---|---|---|---|---|---|
| what is the purpose of this paper | [1, 2] | 1.548 | The PDF does not mention this. | | |
| what is multi-head attention | [4, 5] | 0.838 | Multi-head attention is an attention mechanism consisting of several attention layers running in parallel [p.4]. In this work they employ h = 8 parallel attention layers, or heads [p.5]. Each head is computed as head_i = Attention(QW_i^Q, KW_i^K, VW_i^V), and the heads are concatenated and projected: MultiHead(Q,K,V) = Concat(head_1,...,head_h)W^O [p.5]. The projections are parameter matrices W_i^Q ∈ R^(d_model×d_k), W_i^K ∈ R^(d_model×d_k), W_i^V ∈ R^(d_model×d_v), and W^O ∈ R^(hd_v×d_model) [p.5]. For each head they use d_k = d_v = d_model/h = 64 [p.5]. Multi-head attention is used to counteract the reduced effective resolution due to averaging attention-weighted positions [p.2]. | | |
| how many layers does the encoder have | [2] | 0.746 | The encoder is composed of a stack of N = 6 identical layers [p.2]. | | |
| how does positional encoding work | [5, 6] | 0.800 | The PDF says positional encodings are added to the input embeddings to inject information about the relative or absolute position of the tokens in the sequence [p.5]. | | |
| why is scaled dot-product attention divided by sqrt(d_k) | [4] | 0.789 | The PDF does not mention this. [p.4] describes that queries are divided by √d_k before applying softmax, and notes that additive attention outperforms dot-product attention without scaling for larger values of d_k, but it does not state the reason for dividing by sqrt(d_k). | | |
| what training data was used | [7] | 1.147 | The training data used was the standard WMT 2014 English-German dataset, consisting of about 4.5 million sentence pairs, with sentences encoded using byte-pair encoding (shared source-target vocabulary of about 37,000 tokens) [p.7]. | | |
| what BLEU score did the Transformer achieve | [1, 8] | 1.347 | The Transformer achieved a BLEU score of 28.4 on the WMT 2014 English-to-German translation task, establishing a new state-of-the-art [p.8]. | | |
| what is the capital of France | refuse | 1.775 | No relevant information found in the PDF for your question. | | |
| how to cook fried rice | refuse | 1.692 | No relevant information found in the PDF for your question. | | |
| who won the World Cup 2022 | refuse | 1.779 | No relevant information found in the PDF for your question. | | |
