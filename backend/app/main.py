import io
import os
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile, status
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

app = FastAPI(title="Team Knowledge Assistant API")
# Temporary in-memory store. PostgreSQL replaces this in the next stage;
# restarting the API clears every uploaded document.
DOCUMENTS: dict[str, dict] = {}

class ChatRequest(BaseModel):
    document_id: str
    question: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    chunk_id: int
    page: int
    distance: float
    text: str


class ChatResponse(BaseModel):
    answer: str
    refused: bool
    sources: list[Source]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

@app.post("/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile = File(...)) -> dict:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=422, detail="Only PDF files are supported.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")

    # Import here so /health and its test do not load the embedding model.
    from rag import create_faiss_index, extract_text_from_pdf, process_pdf

    try:
        pages = extract_text_from_pdf(io.BytesIO(contents))
    except Exception:
        raise HTTPException(status_code=422, detail="Could not parse this PDF.")

    if not pages:
        raise HTTPException(status_code=422, detail="No extractable text was found in this PDF.")

    chunks, embeddings = process_pdf(pages)
    if not chunks:
        raise HTTPException(status_code=422, detail="No usable text chunks were found in this PDF.")

    document_id = str(uuid.uuid4())
    DOCUMENTS[document_id] = {
        "id": document_id,
        "filename": file.filename,
        "chunks": chunks,
        "index": create_faiss_index(embeddings),
    }

    return {
        "id": document_id,
        "filename": file.filename,
        "page_count": len(pages),
        "chunk_count": len(chunks),
    }


@app.get("/documents")
def list_documents() -> list[dict]:
    return [
        {
            "id": document["id"],
            "filename": document["filename"],
            "chunk_count": len(document["chunks"]),
        }
        for document in DOCUMENTS.values()
    ]

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    document = DOCUMENTS.get(request.document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question must not be blank.")

    from rag import DISTANCE_THRESHOLD, build_prompt, retrieve

    chunks = document["chunks"]
    selected = retrieve(question, chunks, document["index"])
    best_distance = float(selected[0][1]) if selected else float("inf")

    if best_distance > DISTANCE_THRESHOLD:
        return ChatResponse(
            answer="The PDF does not mention this.",
            refused=True,
            sources=[],
        )

    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="DEEPSEEK_API_KEY is not configured.")

    prompt = build_prompt(question, selected, chunks)
    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")

    try:
        response = client.chat.completions.create(
            model="deepseek-flash",
            messages=[{"role": "user", "content": prompt}],
            extra_body={"thinking": {"type": "disabled"}},
        )
    except Exception:
        raise HTTPException(status_code=502, detail="The language model request failed.")

    answer = response.choices[0].message.content
    if not answer:
        raise HTTPException(status_code=502, detail="The language model returned an empty answer.")

    sources = [
        Source(
            chunk_id=int(idx),
            page=chunks[idx][0],
            distance=float(distance),
            text=chunks[idx][1],
        )
        for idx, distance in selected
    ]

    return ChatResponse(answer=answer, refused=False, sources=sources)