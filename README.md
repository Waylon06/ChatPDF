# ChatPDF — AI Document Q&A with RAG

[English](#english) | [中文](#中文)

<a id="english"></a>

## English

Upload a PDF and ask questions about its content. ChatPDF extracts the text, embeds it into a vector index, retrieves the most relevant passages for each question, and generates an answer grounded in those passages — with the source chunks shown so every answer can be verified.

![Python](https://img.shields.io/badge/Python-3.11-blue) ![Streamlit](https://img.shields.io/badge/Streamlit-UI-red) ![FAISS](https://img.shields.io/badge/FAISS-vector_search-green)

## How It Works

```
PDF upload
  -> text extraction (pdfplumber)
  -> chunking
  -> embeddings (SentenceTransformers)
  -> vector index (FAISS)
  -> semantic retrieval for each question
  -> LLM answer grounded in retrieved chunks
  -> answer + source chunks displayed
```

This is a retrieval-augmented generation (RAG) pipeline: instead of asking the model to answer from memory, the relevant document passages are retrieved first and the model answers from them, which keeps answers accurate and traceable.

## Features

- PDF upload and text extraction
- Semantic search over document chunks (not just keyword matching)
- Answers grounded in retrieved context, with source chunks displayed for transparency
- Works with Hugging Face Inference API / OpenAI-compatible endpoints

## Tech Stack

| Layer | Technology |
|---|---|
| UI | Streamlit |
| PDF parsing | pdfplumber |
| Embeddings | SentenceTransformers |
| Vector search | FAISS |
| LLM | Hugging Face Inference API / OpenAI SDK |

## Quick Start

```bash
git clone https://github.com/Waylon06/ChatPDF.git
cd ChatPDF
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file with your API key:

```env
HUGGING_FACE_API_KEY=your_key_here
```

Run:

```bash
streamlit run app.py
```

## Roadmap

- [ ] Multi-PDF support with per-document collections
- [ ] Page-number citations for every answer
- [ ] Conversation memory for follow-up questions
- [ ] Smarter chunking (semantic / structure-aware)
- [ ] Answer quality evaluation set (accuracy on known questions)
- [ ] Online deployment

## Author

Waylon Wang — full-stack developer moving into AI application engineering.

---

<a id="中文"></a>

## 中文

上传 PDF 并针对其内容提问。ChatPDF 提取文本、生成向量索引、为每个问题检索最相关的段落，再基于这些段落生成回答，并展示原文出处，答案可验证。

### 工作原理

```
上传 PDF
  -> 文本提取（pdfplumber）
  -> 文本分块
  -> 向量嵌入（SentenceTransformers）
  -> 向量索引（FAISS）
  -> 语义检索相关段落
  -> LLM 基于检索内容回答
  -> 展示答案 + 原文出处
```

这是检索增强生成（RAG）流程：不让模型凭记忆回答，而是先检索文档段落再作答，答案更准确、可追溯。

### 功能

- PDF 上传与文本提取
- 文档分块语义搜索（不只是关键词匹配）
- 回答基于检索上下文，并展示出处段落
- 支持 Hugging Face Inference API / OpenAI 兼容接口

### 快速开始

```bash
git clone https://github.com/Waylon06/ChatPDF.git
cd ChatPDF
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

运行前在 `.env` 中配置 `HUGGING_FACE_API_KEY`。

### 路线图

- [ ] 多 PDF 支持
- [ ] 答案页码引用
- [ ] 对话记忆（追问）
- [ ] 更智能的分块策略
- [ ] 答案质量评估集
- [ ] 在线部署
