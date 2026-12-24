# ChatPDF

Upload a PDF, ask questions in natural language, and get answers grounded
in the document with page citations. If the document does not contain the
answer, ChatPDF refuses instead of making one up.

[中文说明](README.zh-CN.md)

## How to run

```powershell
uv sync
# Put DEEPSEEK_API_KEY in .env
uv run streamlit run app.py
```

## How it works

```
PDF
→ pdfplumber extracts text page by page
→ chunking (500 chars, overlap 100, snapped to sentence boundaries)
→ all-MiniLM-L6-v2 embeddings (384-dim)
→ FAISS IndexFlatL2
→ question embedding → top-10 candidates
→ adjacent-chunk dedup → top-5
→ threshold gate: best distance > 1.6 → refuse before calling the LLM
→ DeepSeek generates answer with [p.N] citations
```

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI + LLM call |
| `rag.py` | Retrieval logic shared by app and eval: chunking, embedding, FAISS, `retrieve()` |
| `eval.py` | Retrieval evaluation: Hit@5, refusal accuracy, false refusals |
| `answer_eval.py` | Answer-quality evaluation: runs 10 questions through the full pipeline for manual judging |
| `eval_results.md` | Retrieval experiment log |
| `answer_eval.md` | Answer-quality results and findings |

## Key design decisions

- **Refusal threshold 1.6, calibrated on data.** In-document questions had
  best distance ≤ 1.548, out-of-document ≥ 1.692. Refusal happens before
  the LLM call, so the model cannot answer from its own knowledge.
- **Top-5, not top-3.** The positional-encoding chunks ranked 5th/7th/8th
  in the top-10 candidates, so top-3 missed them (Hit@3 6/7 → Hit@5 7/7).
- **MiniLM kept over bge-small.** bge ranked slightly better but its
  in/out-of-document distances overlapped, so no threshold could separate
  them and refusal broke.
- **Retrieval and answer quality measured separately.** `eval.py` isolates
  retrieval (no LLM, no token cost); `answer_eval.py` measures what the
  user actually sees.

## Current results

On "Attention Is All You Need" (10 questions: 7 in-document, 3 out):

- Retrieval: Hit@5 7/7, refusal accuracy 3/3, false refusals 0
- Answer quality: 5 correct, 2 partial, 1 false refusal (purpose question),
  3 correct refusals; citations correct wherever an answer was given

## Known limitations

- The purpose question is falsely refused at the generation layer;
  diagnosis pending.
- The prompt is duplicated in `app.py` and `answer_eval.py`; to be
  extracted into `rag.py` once stable.
- Single PDF only, no persistence, not yet deployed.
