# ChatPDF

上传 PDF，用自然语言提问，得到基于文档内容、带页码引用的回答。
文档里没有的内容会直接拒答，不编造。

[English](README.md)

## 运行方式

```powershell
uv sync
# 在 .env 里填入 DEEPSEEK_API_KEY
uv run streamlit run app.py
```

## 工作流程

```
PDF
→ pdfplumber 按页抽取文本
→ 分块（500 字，overlap 100，对齐句子边界）
→ all-MiniLM-L6-v2 向量化（384 维）
→ FAISS IndexFlatL2 建索引
→ 问题向量化，取 top-10 候选
→ 相邻 chunk 去重，保留 top-5
→ 阈值门：最近距离 > 1.6 直接拒答，不调 LLM
→ DeepSeek 生成带 [p.N] 页码引用的回答
```

## 文件说明

| 文件 | 作用 |
|---|---|
| `app.py` | Streamlit 界面 + LLM 调用 |
| `rag.py` | 检索逻辑，app 与 eval 共用：分块、向量化、FAISS、`retrieve()` |
| `eval.py` | 检索评估：Hit@5、拒答准确率、误拒数 |
| `answer_eval.py` | 回答质量评估：10 道题跑完整流程，人工判断 |
| `eval_results.md` | 检索实验记录 |
| `answer_eval.md` | 回答质量结果与结论 |

## 关键设计决策

- **拒答阈值 1.6，由实测数据校准。** 文档内问题最近距离 ≤1.548，
  文档外 ≥1.692。拒答发生在调 LLM 之前，防止模型用自己的知识编造。
- **返回 top-5 而非 top-3。** positional encoding 的 chunk 排在
  top-10 候选的第 5/7/8 名，top-3 会漏掉（Hit@3 6/7 → Hit@5 7/7）。
- **保留 MiniLM，不用 bge-small。** bge 排序略好，但文档内/外距离
  重叠，阈值无法区分，拒答失效。
- **检索质量和回答质量分开测。** `eval.py` 隔离检索变量、零 token 成本；
  `answer_eval.py` 测用户真正看到的回答。

## 当前结果

在 Attention 论文上（10 道题：7 道文档内，3 道文档外）：

- 检索：Hit@5 7/7、拒答准确率 3/3、误拒 0
- 回答质量：5 对、2 部分对、1 误拒（purpose 题）、3 拒答正确，
  有回答时引用页码均正确

## 已知局限

- purpose 题在生成层误拒，待诊断。
- prompt 在 `app.py` 和 `answer_eval.py` 两处重复，稳定后抽到 `rag.py`。
- 只支持单个 PDF，无持久化，尚未部署。
