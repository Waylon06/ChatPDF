import io
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile, status

app = FastAPI(title="Team Knowledge Assistant API")
# Temporary in-memory store. PostgreSQL replaces this in the next stage;
# restarting the API clears every uploaded document.
DOCUMENTS: dict[str, dict] = {}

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