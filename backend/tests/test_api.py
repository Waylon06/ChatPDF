import pytest
from fastapi.testclient import TestClient

from backend.app.main import DOCUMENTS, app

client = TestClient(app)    


@pytest.fixture(autouse=True)
def clear_documents():
    DOCUMENTS.clear()
    yield
    DOCUMENTS.clear()


def test_list_documents_empty():
    response = client.get("/documents")
    assert response.status_code == 200
    assert response.json() == []


def test_upload_rejects_non_pdf():
    response = client.post(
        "/documents",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "Only PDF files are supported."


def test_chat_unknown_document_returns_404():
    response = client.post(
        "/chat",
        json={"document_id": "missing", "question": "What is BLEU?"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."


def test_chat_blank_question_returns_422():
    DOCUMENTS["doc-1"] = {
        "id": "doc-1",
        "filename": "paper.pdf",
        "chunks": [(1, "Some text.")],
        "index": None,
    }
    response = client.post(
        "/chat",
        json={"document_id": "doc-1", "question": "   "},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "Question must not be blank."


def test_list_documents_returns_summary_only():
    DOCUMENTS["doc-1"] = {
        "id": "doc-1",
        "filename": "paper.pdf",
        "chunks": [(1, "First chunk."), (2, "Second chunk.")],
        "index": None,
    }
    response = client.get("/documents")
    assert response.status_code == 200
    assert response.json() == [
        {"id": "doc-1", "filename": "paper.pdf", "chunk_count": 2}
    ]