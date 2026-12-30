# ChatPDF

Upload a PDF, ask questions in natural language, and get answers grounded
in the document with page citations. If the document does not contain the
answer, ChatPDF refuses instead of making one up.

![ChatPDF answering a BLEU-score question about the Attention paper with a page citation](docs/screenshot.jpg)

[中文说明](README.zh-CN.md)

## Live demo

**[Open the ChatPDF demo](https://sg-chatpdf-demo.go.altare.global)**

The demo is password-protected to control API costs; access is available
on request. It runs on an Altare Singapore Sandbox with layered limits:
PDFs up to 10 MB / 100 pages, questions up to 500 characters, 20 paid
questions per browser session per day and 100 across the whole demo per
day. A custom domain, `chatpdf.wowaylon.com`, is being connected.

## Run locally

```powershell
uv sync
# Put DEEPSEEK_API_KEY in .env
uv run streamlit run app.py
```

## Run with Docker

```bash
docker build -t chatpdf .
docker run --rm -p 8501:8501 -e DEEPSEEK_API_KEY=your_key chatpdf
```

Then open <http://localhost:8501>. The first start downloads the embedding
model, so it can take a little while. The API key is passed at runtime and
is not baked into the image.

This Docker setup has been verified on a home server through 1Panel and
Docker Compose on the local network. The public demo above runs the
`deploy/altare-demo` branch on Altare instead.

## How it works

```text
PDF
→ pdfplumber extracts text page by page
→ chunking (500 chars, overlap 100, snapped to sentence boundaries)
→ reference-list chunks filtered out before embedding
→ all-MiniLM-L6-v2 embeddings (384-dim)
→ FAISS IndexFlatL2
→ question embedding → top-10 candidates
→ adjacent-chunk dedup → top-5
→ threshold gate: best distance > 1.6 → refuse before calling the LLM
→ DeepSeek generates an answer with [p.N] citations
```

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI + LLM call |
| `rag.py` | Retrieval logic shared by app and eval: chunking, embedding, FAISS, `retrieve()`, `build_prompt()` |
| `eval.py` | Retrieval evaluation: Hit@5, refusal accuracy, false refusals |
| `answer_eval.py` | Answer-quality evaluation: runs 10 questions through the full pipeline for manual judging |
| `eval_results.md` | Retrieval and prompt experiment log |
| `answer_eval.md` | Answer-quality results and findings |
| `Dockerfile` | Container image definition |
| `requirements.txt` | Python dependencies exported from uv for Docker |

## Key design decisions

- **Refusal threshold 1.6, calibrated on data.** In-document questions had
  best distance ≤ 1.548, out-of-document ≥ 1.692. Refusal happens before
  the LLM call, so the model cannot answer from its own knowledge.
- **Top-5, not top-3.** The positional-encoding chunks ranked 5th/7th/8th
  in the top-10 candidates, so top-3 missed them (Hit@3 6/7 → Hit@5 7/7).
- **MiniLM kept over bge-small.** bge ranked slightly better but its
  in/out-of-document distances overlapped, so no threshold could separate
  them and refusal broke.
- **Reference chunks filtered before indexing.** Chunks with at least two
  `arXiv` mentions were all reference-list noise in the test paper;
  filtering them fixed the purpose question without hurting other results.
- **Two layers of defence.** The distance gate guards refusal, while the
  prompt guards answer quality. A partial-answer clause lets the model say
  what the document does cover instead of refusing outright.
- **Retrieval and answer quality measured separately.** `eval.py` isolates
  retrieval (no LLM, no token cost); `answer_eval.py` measures what the
  user actually sees.

## Current results

On "Attention Is All You Need" (10 questions: 7 in-document, 3 out):

- Retrieval: Hit@5 7/7, refusal accuracy 3/3, false refusals 0
- Answer quality: 7 correct, 1 partial, 0 false refusals,
  3 correct refusals; citations correct wherever an answer was given

## Known limitations

- Single PDF only, with no persistence across restarts.
- The 1.6 threshold was calibrated on one paper; other documents may need
  recalibration.
- The reference filter relies on `arXiv` mentions, so it may not help PDFs
  whose references do not contain them.
- Answer generation is not perfectly deterministic: the borderline purpose
  question can still occasionally produce a refusal-style answer even though
  the measured evaluation run had no false refusals.
- The public demo is password-protected and rate-limited because every
  question uses the owner's DeepSeek API quota; the daily caps can make
  it unavailable once they are reached.
