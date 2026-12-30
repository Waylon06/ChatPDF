# ChatPDF

上传 PDF，用自然语言提问，得到基于文档内容、带页码引用的回答。
文档里没有的内容会直接拒答，不编造。

![ChatPDF 回答 Attention 论文的 BLEU 分数问题并给出页码引用](docs/screenshot.jpg)

[English](README.md)

## 在线演示

**[打开 ChatPDF 演示](https://sg-chatpdf-demo.go.altare.global)**

演示站设有访问密码，用于控制 API 成本，可按需索取。它运行在
Altare 新加坡 Sandbox 上，并设有多层限额：PDF 最大 10 MB /
100 页，问题最长 500 字，每个浏览器会话每天 20 个付费问题，
全站每天 100 个。自定义域名 `chatpdf.wowaylon.com` 正在绑定中。

## 本地运行

```powershell
uv sync
# 在 .env 里填入 DEEPSEEK_API_KEY
uv run streamlit run app.py
```

## Docker 运行

```bash
docker build -t chatpdf .
docker run --rm -p 8501:8501 -e DEEPSEEK_API_KEY=your_key chatpdf
```

然后打开 <http://localhost:8501>。第一次启动会下载 embedding 模型，
可能需要等一会儿。API Key 在运行时注入，不会写进镜像。

这套 Docker 部署已经在家庭服务器上通过 1Panel 和 Docker Compose
在局域网内验证通过。上面的公开演示运行的是 Altare 上的
`deploy/altare-demo` 分支。

## 工作流程

```text
PDF
→ pdfplumber 按页抽取文本
→ 分块（500 字，overlap 100，对齐句子边界）
→ 向量化前过滤参考文献 chunk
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
| `rag.py` | 检索逻辑，app 与 eval 共用：分块、向量化、FAISS、`retrieve()`、`build_prompt()` |
| `eval.py` | 检索评估：Hit@5、拒答准确率、误拒数 |
| `answer_eval.py` | 回答质量评估：10 道题跑完整流程，人工判断 |
| `eval_results.md` | 检索与 prompt 实验记录 |
| `answer_eval.md` | 回答质量结果与结论 |
| `Dockerfile` | 容器镜像定义 |
| `requirements.txt` | 从 uv 导出的 Python 依赖，供 Docker 使用 |

## 关键设计决策

- **拒答阈值 1.6，由实测数据校准。** 文档内问题最近距离 ≤1.548，
  文档外 ≥1.692。拒答发生在调 LLM 之前，防止模型用自己的知识编造。
- **返回 top-5 而非 top-3。** positional encoding 的 chunk 排在
  top-10 候选的第 5/7/8 名，top-3 会漏掉（Hit@3 6/7 → Hit@5 7/7）。
- **保留 MiniLM，不用 bge-small。** bge 排序略好，但文档内/外距离
  重叠，阈值无法区分，拒答失效。
- **参考文献 chunk 在建索引前过滤。** 测试论文中，`arXiv` 出现至少
  两次的 chunk 全是参考文献噪声；过滤后 purpose 题恢复正常，其他
  结果不受影响。
- **两层防御。** 距离阈值门负责拒答，prompt 负责回答质量。部分回答
  条款让模型说明文档覆盖了什么，而不是直接拒答。
- **检索质量和回答质量分开测。** `eval.py` 隔离检索变量、零 token 成本；
  `answer_eval.py` 测用户真正看到的回答。

## 当前结果

在 Attention 论文上（10 道题：7 道文档内，3 道文档外）：

- 检索：Hit@5 7/7、拒答准确率 3/3、误拒 0
- 回答质量：7 对、1 部分对、0 误拒、3 拒答正确，
  有回答时引用页码均正确

## 已知局限

- 只支持单个 PDF，重启后不持久化。
- 1.6 阈值只在一篇论文上校准，其他文档可能需要重新校准。
- 参考文献过滤依赖 `arXiv` 字样；参考文献里没有它的 PDF 可能
  不受益。
- 回答生成并非完全确定：处于阈值边缘的 purpose 题偶尔仍可能
  产生拒答式回答，尽管实测评估那一轮没有误拒。
- 公开演示设有访问密码和限流，因为每个问题都会消耗部署者的
  DeepSeek API 额度；达到每日上限后当天可能无法继续提问。
