# ChatPDF

Upload a PDF, ask questions in natural language, and get answers grounded
in the document with page citations. If the document does not contain the
answer, ChatPDF refuses instead of making one up.

上传 PDF，用自然语言提问，得到基于文档内容、带页码引用的回答。
文档里没有的内容会直接拒答，不编造。

## How to run / 运行方式

```powershell
uv sync
# Put DEEPSEEK_API_KEY in .env / 在 .env 里填入 DEEPSEEK_API_KEY
uv run streamlit run app.py
```

## How it works / 工作流程

```
PDF
→ pdfplumber extracts text page by page        按页抽取文本
→ chunking (500 chars, overlap 100,             分块（500 字，overlap 100，
  snapped to sentence boundaries)                对齐句子边界）
→ all-MiniLM-L6-v2 embeddings (384-dim)          向量化
→ FAISS IndexFlatL2                             建索引
→ question embedding → top-10 candidates        问题向量化，取 top-10 候选
→ adjacent-chunk dedup → top-5                  相邻去重，保留 top-5
→ threshold gate: best distance > 1.6           阈值门：最近距离 > 1.6
  → refuse before calling the LLM                 直接拒答，不调 LLM
→ DeepSeek generates answer with [p.N] citations  生成带页码引用的回答
```

## Files / 文件说明

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI + LLM call. 界面和 LLM 调用 |
| `rag.py` | Retrieval logic shared by app and eval: chunking, embedding, FAISS, `retrieve()`. 检索逻辑，app 与 eval 共用 |
| `eval.py` | Retrieval evaluation: Hit@5, refusal accuracy, false refusals. 检索评估 |
| `answer_eval.py` | Answer-quality evaluation: runs 10 questions through the full pipeline for manual judging. 回答质量评估 |
| `eval_results.md` | Retrieval experiment log. 检索实验记录 |
| `answer_eval.md` | Answer-quality results and findings. 回答质量结果 |

## Key design decisions / 关键设计决策

- **Refusal threshold 1.6, calibrated on data.** In-document questions had
  best distance ≤ 1.548, out-of-document ≥ 1.692. Refusal happens before
  the LLM call, so the model cannot answer from its own knowledge.
  阈值 1.6 由实测数据校准（文档内 ≤1.548，文档外 ≥1.692），
  拒答发生在调 LLM 之前，防止模型用自己的知识编造。
- **Top-5, not top-3.** The positional-encoding chunks ranked 5th/7th/8th
  in the top-10 candidates, so top-3 missed them (Hit@3 6/7 → Hit@5 7/7).
  返回 top-5 而非 top-3：positional encoding 的 chunk 排在第 5/7/8 名，
  top-3 会漏掉。
- **MiniLM kept over bge-small.** bge ranked slightly better but its
  in/out-of-document distances overlapped, so no threshold could separate
  them and refusal broke. 保留 MiniLM：bge 的文档内/外距离重叠，
  阈值无法区分，拒答失效。
- **Retrieval and answer quality measured separately.** `eval.py` isolates
  retrieval (no LLM, no token cost); `answer_eval.py` measures what the
  user actually sees. 检索质量和回答质量分开测：前者隔离变量、零成本，
  后者测用户真正看到的。

## Current results / 当前结果

On "Attention Is All You Need" (10 questions: 7 in-document, 3 out):

- Retrieval: Hit@5 7/7, refusal accuracy 3/3, false refusals 0
- Answer quality: 5 correct, 2 partial, 1 false refusal (purpose question),
  3 correct refusals; citations correct wherever an answer was given

在 Attention 论文上（10 道题：7 道文档内，3 道文档外）：
检索 Hit@5 7/7、拒答 3/3、误拒 0；回答质量 5 对、2 部分对、
1 误拒（purpose 题）、3 拒答正确，有回答时引用页码均正确。

## Known limitations / 已知局限

- The purpose question is falsely refused at the generation layer;
  diagnosis pending. purpose 题在生成层误拒，待诊断。
- The prompt is duplicated in `app.py` and `answer_eval.py`; to be
  extracted into `rag.py` once stable. prompt 在两处重复，稳定后抽到 rag.py。
- Single PDF only, no persistence, not yet deployed.
  只支持单个 PDF，无持久化，尚未部署。
