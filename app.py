import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv
import os
import io


from rag import (
    DISTANCE_THRESHOLD,
    create_faiss_index,
    extract_text_from_pdf,
    process_pdf,
    retrieve,
    build_prompt,
)

load_dotenv()


# Retrieval logic lives in rag.py (shared with eval.py); this file is
# only the Streamlit UI plus the LLM call. Importing rag loads the
# embedding model once (inference, not training).
# DeepSeek is the generation model (text in, text out).
# The embedding model only retrieves; the LLM only answers.
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)

# Cache by file content: same PDF asked twice reuses chunks + index
# instead of re-embedding. cache_resource (not cache_data) because a
# FAISS index is a shared resource object, not copyable data.
@st.cache_resource
def build_index(file_bytes):
    pages = extract_text_from_pdf(io.BytesIO(file_bytes))
    chunks, embeddings = process_pdf(pages)
    index = create_faiss_index(embeddings)
    return chunks, index

upload_file = st.file_uploader("Upload a PDF", type="pdf")

pages = []
if upload_file:
    pages = extract_text_from_pdf(upload_file)
    st.write("File uploaded successfully")
    st.write("PDF Preview:")
    st.write(pages[0][1][:1000])  # first page text preview

question = st.text_input("Ask a question")
if question:
    st.write("Your question:", question)

if question and pages:
    chunks, index = build_index(upload_file.getvalue())

    selected = retrieve(question, chunks, index)

    best_distance = float(selected[0][1]) if selected else float('inf')
    if best_distance > DISTANCE_THRESHOLD:
        st.write("No relevant information found in the PDF for your question.")
    else:
        prompt = build_prompt(question, selected, chunks)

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
