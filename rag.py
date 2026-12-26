import pdfplumber
import faiss
from sentence_transformers import SentenceTransformer
import numpy as np
import re

# Calibrated on test questions (see eval_results.md): in-document best
# distance <= 1.548, out-of-document >= 1.692. Above the threshold we
# refuse before calling the LLM, so it cannot answer from its own
# knowledge. Note: the threshold depends on the embedding model's vector
# scale (normalized vectors -> squared L2 in [0, 4]), not on the content.
# bge-small was tried and reverted: its in/out distances overlap, so no
# threshold separates them (details in eval_results.md).
DISTANCE_THRESHOLD = 1.6



def chunk_text(text, chunk_size=500, overlap=100):
    """Split text into overlapping chunks, snapping cuts to sentence boundaries.

    Overlap guarantees content near a cut is complete in at least one chunk.
    """
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # Prefer cutting at a paragraph/sentence boundary inside the window.
            # rfind returns -1 when not found; max() picks the latest boundary.
            window = text[start:end]
            cut = max(
                window.rfind("\n\n"), window.rfind(". "), window.rfind("。")
            )
            if cut <= chunk_size * 0.5:
                cut = max(window.rfind("\n"), window.rfind(" "))
            # Only snap if the boundary is past half the chunk,
            # otherwise we would produce tiny fragments.
            # +1 because Python slices are left-closed, right-open:
            # text[start:end] excludes the character at end.
            if cut > chunk_size * 0.5:
                end = start + cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        # Step back by `overlap` so the next chunk repeats the tail of this one.
        # max(..., start + 1) guarantees progress and prevents an infinite loop.
        start = max(end - overlap, start + 1)
        # Align to a word boundary so chunks do not start mid-word.
        nxt = text.find(" ", start)
        if 0 <= nxt < end:
            start = nxt + 1
    return chunks

def load_model():
    # all-MiniLM-L6-v2 is an embedding model: text in, 384-dim vector out.
    # Semantically similar texts get vectors that are close together.
    return SentenceTransformer("all-MiniLM-L6-v2")


embed_model = load_model()

def process_pdf(pages):
    # Chunk page by page so every chunk keeps its page number.
    # Each chunk is stored as a (page_num, text) tuple: metadata travels
    # with the content, the same pattern as (idx, distance) in retrieval.
    # Trade-off: overlap only applies within a page, not across pages.
    chunks = []
    for page_num, page_text in pages:
        for chunk in chunk_text(page_text):
            chunks.append((page_num, chunk))
    # encode() only accepts text, so extract the text part of each tuple.
    # `_` discards the page number here; it stays stored in `chunks`.
    chunks = [(p, c) for p, c in chunks if not is_reference_chunk(c)]
    embeddings = embed_model.encode([c for _, c in chunks])
    return chunks, embeddings

def is_reference_chunk(text):
    """Reference-list chunks match questions topically (paper titles)
    but contain no answers. arXiv mentions are dense there and absent
    from body text in this corpus."""
    return text.count("arXiv") >= 2

def extract_text_from_pdf(file):
    # Return a list of (page_number, text) instead of one merged string:
    # merging would throw away page numbers before chunking even starts.
    pages = []
    with pdfplumber.open(file) as pdf:
        for i, page in enumerate(pdf.pages):
            page_text = page.extract_text()
            if page_text:
                # i counts from 0, page numbers count from 1.
                pages.append((i + 1, page_text))
    return pages

def create_faiss_index(embeddings):
    # embeddings.shape is (num_chunks, 384); shape[1] is the vector dimension.
    dimension = embeddings.shape[1]
    # IndexFlatL2 = exact brute-force search using squared L2 distance.
    # This creates an empty index; vectors are added on the next line.
    index = faiss.IndexFlatL2(dimension)
    # add() takes the whole 2D array at once, row by row.
    # The i-th row gets id i, which is why chunks/embeddings order must match:
    # search results are ids, and chunks[idx] recovers the original text.
    index.add(np.array(embeddings))
    return index

def retrieve(question, chunks, index, top_k=5):
    # Top-10 candidates, drop chunks adjacent to an already-selected
    # one (overlap makes neighbours near-duplicates), backfill from
    # skipped if fewer than top_k remain.
    q_emb = embed_model.encode([question])
    distances, indices = index.search(q_emb, k=10)
    selected, skipped = [], []
    for rank, idx in enumerate(indices[0]):
        if len(selected) >= top_k:
            break
        if any(abs(idx - s) == 1 for s, _ in selected):
            skipped.append((idx, distances[0][rank]))
        else:
            selected.append((idx, distances[0][rank]))
    for pair in skipped:
        if len(selected) >= top_k:
            break
        selected.append(pair)
    return selected


def build_prompt(question, selected, chunks):
    """Single source of the grounded prompt, shared by app.py and
    answer_eval.py so evaluation measures the prompt users actually get.
    Each chunk is prefixed with its page so the LLM can cite [p.N]."""
    context = "\n\n".join(
        f"[p.{chunks[idx][0]}] {chunks[idx][1]}" for idx, _ in selected
    )
    prompt = f"""
    Answer the question based only on the PDF content below.
    If the content does not contain the answer, say "The PDF does not mention this.
    If the content only partially answers the question, answer with what
    it does say and note what is missing, instead of refusing."
    Cite the page number for each fact, like [p.5].

    PDF content:
    {context}

    Question: {question}
    """
    return prompt