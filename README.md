# ChatPDF — AI Document Q&A with RAG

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
