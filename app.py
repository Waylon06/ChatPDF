import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv
import os
import numpy as np


from rag import (
    DISTANCE_THRESHOLD,
    create_faiss_index,
    embed_model,
    extract_text_from_pdf,
    process_pdf,
)

load_dotenv()


# Loading a model reads its trained weights from disk into memory (inference,
# not training). cache_resource keeps one shared copy for the whole session,
# so Streamlit reruns do not reload it on every interaction.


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
