import streamlit as st
import pdfplumber
from openai import OpenAI
from dotenv import load_dotenv
import os
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import re

load_dotenv()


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


# Loading a model reads its trained weights from disk into memory (inference,
# not training). cache_resource keeps one shared copy for the whole session,
# so Streamlit reruns do not reload it on every interaction.
@st.cache_resource
def load_model():
    # all-MiniLM-L6-v2 is an embedding model: text in, 384-dim vector out.
    # Semantically similar texts get vectors that are close together.
    return SentenceTransformer("all-MiniLM-L6-v2")


embed_model = load_model()


@st.cache_data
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
    embeddings = embed_model.encode([c for _, c in chunks])
    return chunks, embeddings


@st.cache_data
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


@st.cache_resource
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


# DeepSeek is the generation model (text in, text out).
# The embedding model above only retrieves; the LLM only answers.
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)

upload_file = st.file_uploader("Upload a PDF", type="pdf")

pages = []
relevant_chunks = []
if upload_file:
    pages = extract_text_from_pdf(upload_file)
    st.write("File uploaded successfully")

    st.write("PDF Preview:")
    st.write(pages[0][1][:1000])  # first page text preview

question = st.text_input("Ask a question")
if question:
    st.write("Your question:", question)

if question and pages:
    chunks, chunk_embeddings = process_pdf(pages)
    index = create_faiss_index(chunk_embeddings)

    # Wrap the question in a list so encode returns shape (1, 384):
    # FAISS search expects 2D input because it supports batch queries.
    question_embedding = embed_model.encode([question])

    # search returns a tuple of two parallel 2D arrays, shape (1, k):
    # distances[0][rank] is the distance of chunk indices[0][rank].
    # The [0] peels off the outer layer (one row per query; we have one query).
    # Retrieve top-10 candidates, not top-3, so deduplication below
    # still has enough candidates to fill 3 slots.
    distances, indices = index.search(np.array(question_embedding), k=10)

    # Calibrated on 6 test questions: in-document best distance <= 1.498,
    # out-of-document >= 1.713. Above the threshold we refuse before
    # calling the LLM, so it cannot answer from its own knowledge.
    # Note: the threshold depends on the embedding model's vector scale
    # (normalized vectors -> squared L2 in [0, 4]), not on the content.
    DISTANCE_THRESHOLD = 1.6

    best_distance = float(distances[0][0])
    if best_distance > DISTANCE_THRESHOLD:
        st.write("No relevant information found in the PDF for your question.")
    else:
        # Overlapping chunks are near-duplicates, so adjacent chunks often
        # crowd the top-k and waste slots. Keep at most one of any adjacent
        # pair. Each entry is an (idx, distance) pair: the distance must
        # travel with the idx, because after filtering, positions in
        # `selected` no longer match positions in distances[0].
        selected = []
        skipped = []

        # enumerate gives (rank, idx): rank is the position in the top-10,
        # idx is the chunk id. distances[0][rank] is that chunk's distance.
        for rank, idx in enumerate(indices[0]):
            if len(selected) >= 3:
                break
            # Adjacent = chunk ids differ by 1 (ids follow document order).
            # `_` is a throwaway name for the distance we do not need here.
            if any(abs(idx - s) == 1 for s, _ in selected):
                skipped.append((idx, distances[0][rank]))
            else:
                selected.append((idx, distances[0][rank]))

        # Backfill from skipped if deduplication left fewer than 3.
        for pair in skipped:
            if len(selected) >= 3:
                break
            selected.append(pair)

        relevant_chunks = [chunks[idx][1] for idx, _ in selected]

        prompt = f"""
        Based on the PDF content below:
        {' '.join(relevant_chunks)}

        Answer this question:
        {question}
        """
        response = client.chat.completions.create(
            model="deepseek-flash",
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            # Disable thinking mode for faster, cheaper answers.
            extra_body={"thinking": {"type": "disabled"}},
        )
        answer = response.choices[0].message.content

        st.write("Answer:")
        st.write(answer)

        with st.expander("View Source"):
            for idx, dist in selected:
                page, chunk_text_value = chunks[idx]
                st.write(f"Page {page} · Chunk {idx} · distance {dist:.3f}")
                st.write(chunk_text_value)
