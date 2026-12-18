from pandas import cut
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

# function to chunk the text into smaller pieces
def chunk_text(text, chunk_size=500, overlap=100):
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            window = text[start:end]
            cut = max(
                window.rfind("\n\n"),   # 段落边界优先
                window.rfind(". "),     # 英文句号
                window.rfind("。"),      # 中文句号
                window.rfind("\n"),
                window.rfind(" "),
            )
            if cut > chunk_size * 0.5:  # 边界太靠前就不吸附，避免切出碎块
                end = start + cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        # 下一块往回退 overlap 个字符，和上一块重叠
        start = max(end - overlap, start + 1)
        nxt = text.find(" ", start)     # 对齐到词边界，不从单词中间开始
        if 0 <= nxt < end:
            start = nxt + 1
    return chunks

# load the model acvoid re-loading the model every time
@st.cache_resource
def load_model():
    return SentenceTransformer("all-MiniLM-L6-v2")
embed_model = load_model()

# process the pdf
@st.cache_data
def process_pdf(text):
    chunks = chunk_text(text)
    embeddings = embed_model.encode(chunks)
    return chunks, embeddings

@st.cache_data
def extract_text_from_pdf(file):
    # use padfplumber to read the pdf
    with pdfplumber.open(file) as pdf:
        all_text = ""
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                all_text += page_text
    return all_text

@st.cache_resource
def create_faiss_index(embeddings):
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(np.array(embeddings))
    return index

# HUGGING_FACE
# client = OpenAI(
#     api_key=os.getenv("HUGGING_FACE_API_KEY"),
#     base_url="https://router.huggingface.co/v1"
# )

# DeepSeek
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)



# use the upload box from streamlit
upload_file = st.file_uploader("Upload a PDF", type="pdf")

text = ""
relevant_chunks = []
if upload_file :
    text = extract_text_from_pdf(upload_file)
    st.write("File uploaded successfully")
    
    st.write("PDF Preview:")
    st.write(text[:1000])

# input box
question = st.text_input("Ask a question")
if question:
    st.write("Your question:", question)


if question and text:
    chunks, chunk_embeddings = process_pdf(text)
    index = create_faiss_index(chunk_embeddings)

    question_embedding = embed_model.encode([question])
    distances, indices = index.search(np.array(question_embedding), k=3)
    relevant_chunks = [chunks[i] for i in indices[0]]

    prompt = f"""
    Based on the PDF content below:
    {' '.join(relevant_chunks)}

    Answer this question:
    {question}
    """
    response = client.chat.completions.create(
    # model="Qwen/Qwen2.5-7B-Instruct",
    model="deepseek-chat",
    messages=[
        {
            "role": "user", 
            "content": prompt
        }
    ],
    )
    answer = response.choices[0].message.content

    st.write("Answer:")
    st.write(answer)
    # display the relevant chunks
    with st.expander("View Source"):
        for i in indices[0]:
            st.write(f"Chunk {i}")
            st.write(chunks[i])
            st.write("---")