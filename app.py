import hmac
import io
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# Public-demo limits. Every value can be changed in the deployment
# environment without editing code; see docs/altare-demo.md.
def env_int(name, default):
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default


MAX_PDF_MB = env_int("CHATPDF_MAX_PDF_MB", 10)
MAX_PAGES = env_int("CHATPDF_MAX_PAGES", 100)
MAX_TEXT_CHARS = env_int("CHATPDF_MAX_TEXT_CHARS", 400_000)
MAX_QUESTION_CHARS = env_int("CHATPDF_MAX_QUESTION_CHARS", 500)
SESSION_DAILY_QUESTIONS = env_int("CHATPDF_SESSION_DAILY_QUESTIONS", 20)
GLOBAL_DAILY_QUESTIONS = env_int("CHATPDF_GLOBAL_DAILY_QUESTIONS", 100)
MAX_OUTPUT_TOKENS = env_int("CHATPDF_MAX_OUTPUT_TOKENS", 800)
USAGE_FILE = Path(os.getenv("CHATPDF_USAGE_FILE", "/root/chatpdf-data/usage.json"))

# Malaysia/Singapore time, so the daily counters reset at local midnight.
LOCAL_TZ = timezone(timedelta(hours=8))
_counter_lock = threading.Lock()
_process_lock = threading.Lock()


def today_key():
    return datetime.now(LOCAL_TZ).date().isoformat()


def reserve_global_question():
    """Atomically reserve one paid LLM question for today.

    Returns (allowed, used_after_reservation). The counter lives in a
    small JSON file so restarting Streamlit does not reset the limit.
    """
    today = today_key()
    with _counter_lock:
        try:
            data = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        if data.get("date") != today:
            data = {"date": today, "questions": 0}
        used = int(data.get("questions", 0))
        if used >= GLOBAL_DAILY_QUESTIONS:
            return False, used
        data["questions"] = used + 1
        USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = USAGE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(USAGE_FILE)
        return True, used + 1


def require_password():
    expected = os.getenv("CHATPDF_DEMO_PASSWORD", "")
    if not expected:
        st.error("Demo password is not configured on the server.")
        st.stop()
    if st.session_state.get("authenticated"):
        return
    with st.form("login"):
        password = st.text_input("Demo password", type="password")
        submitted = st.form_submit_button("Enter")
    if submitted:
        if hmac.compare_digest(password, expected):
            st.session_state["authenticated"] = True
            st.rerun()
        st.error("Incorrect password.")
    st.stop()


st.set_page_config(page_title="ChatPDF Demo")
st.title("ChatPDF")
st.caption(
    f"Public demo limits: PDF ≤ {MAX_PDF_MB} MB / {MAX_PAGES} pages, "
    f"{SESSION_DAILY_QUESTIONS} questions per session per day, "
    f"{GLOBAL_DAILY_QUESTIONS} questions for the whole demo per day."
)
require_password()

api_key = os.getenv("DEEPSEEK_API_KEY")
if not api_key:
    st.error("DeepSeek API key is not configured on the server.")
    st.stop()

# Importing rag loads the embedding model, so do it only after login.
from rag import (  # noqa: E402
    DISTANCE_THRESHOLD,
    build_prompt,
    create_faiss_index,
    extract_text_from_pdf,
    process_pdf,
    retrieve,
)

client = OpenAI(
    api_key=api_key,
    base_url="https://api.deepseek.com",
    timeout=60,
    max_retries=1,
)


@st.cache_data(max_entries=3, show_spinner=False)
def extract_pages(file_bytes):
    return extract_text_from_pdf(io.BytesIO(file_bytes))


# Cache by file content: same PDF asked twice reuses chunks + index
# instead of re-embedding. cache_resource (not cache_data) because a
# FAISS index is a shared resource object, not copyable data.
@st.cache_resource(max_entries=3, show_spinner=False)
def build_index(file_bytes):
    pages = extract_pages(file_bytes)
    chunks, embeddings = process_pdf(pages)
    index = create_faiss_index(embeddings)
    return chunks, index


upload_file = st.file_uploader("Upload a PDF", type="pdf")
pages = []
file_bytes = b""

if upload_file:
    file_bytes = upload_file.getvalue()
    if len(file_bytes) > MAX_PDF_MB * 1024 * 1024:
        st.error(f"PDF is too large. Limit: {MAX_PDF_MB} MB.")
        st.stop()
    try:
        pages = extract_pages(file_bytes)
    except Exception:
        st.error("Could not read this PDF.")
        st.stop()
    if not pages:
        st.error("No extractable text was found in this PDF.")
        st.stop()
    if len(pages) > MAX_PAGES:
        st.error(f"PDF has too many text pages. Limit: {MAX_PAGES}.")
        st.stop()
    if sum(len(text) for _, text in pages) > MAX_TEXT_CHARS:
        st.error("PDF text is too long for this demo.")
        st.stop()
    st.success("File uploaded successfully")
    with st.expander("PDF preview"):
        st.write(pages[0][1][:1000])

with st.form("question"):
    question = st.text_input(
        "Ask a question",
        max_chars=MAX_QUESTION_CHARS,
    )
    submitted = st.form_submit_button("Ask")

if submitted:
    question = question.strip()
    if not upload_file or not pages:
        st.warning("Upload a PDF first.")
    elif not question:
        st.warning("Enter a question first.")
    elif not _process_lock.acquire(blocking=False):
        st.warning("Another question is being processed. Try again shortly.")
    else:
        try:
            # Per-session daily limit. This is a soft limit: a new
            # browser session gets a new counter, which is why the
            # global counter and the prepaid API balance also exist.
            if st.session_state.get("question_date") != today_key():
                st.session_state["question_date"] = today_key()
                st.session_state["question_count"] = 0
            if st.session_state["question_count"] >= SESSION_DAILY_QUESTIONS:
                st.error("Daily question limit reached for this session.")
            else:
                with st.spinner("Reading the PDF and preparing an answer..."):
                    chunks, index = build_index(file_bytes)
                    selected = retrieve(question, chunks, index)
                    best_distance = (
                        float(selected[0][1]) if selected else float("inf")
                    )
                    if best_distance > DISTANCE_THRESHOLD:
                        st.session_state["result"] = {
                            "question": question,
                            "answer": (
                                "No relevant information found in the PDF "
                                "for your question."
                            ),
                            "sources": [],
                        }
                    else:
                        allowed, _used = reserve_global_question()
                        if not allowed:
                            st.error(
                                "The demo's global daily question limit "
                                "has been reached. Try again tomorrow."
                            )
                        else:
                            st.session_state["question_count"] += 1
                            prompt = build_prompt(question, selected, chunks)
                            try:
                                response = client.chat.completions.create(
                                    model="deepseek-flash",
                                    messages=[
                                        {"role": "user", "content": prompt}
                                    ],
                                    max_tokens=MAX_OUTPUT_TOKENS,
                                    # Disable thinking mode for faster,
                                    # cheaper answers.
                                    extra_body={
                                        "thinking": {"type": "disabled"}
                                    },
                                )
                                answer = response.choices[0].message.content
                            except Exception:
                                st.error(
                                    "The answer service is temporarily "
                                    "unavailable. Try again later."
                                )
                            else:
                                st.session_state["result"] = {
                                    "question": question,
                                    "answer": answer,
                                    "sources": [
                                        {
                                            "page": chunks[idx][0],
                                            "chunk": idx,
                                            "distance": float(dist),
                                            "text": chunks[idx][1],
                                        }
                                        for idx, dist in selected
                                    ],
                                }
        finally:
            _process_lock.release()

result = st.session_state.get("result")
if result:
    st.write("Your question:", result["question"])
    st.write("Answer:")
    st.write(result["answer"])
    if result["sources"]:
        with st.expander("View Source"):
            for source in result["sources"]:
                st.write(
                    f"Page {source['page']} · Chunk {source['chunk']} · "
                    f"distance {source['distance']:.3f}"
                )
                st.write(source["text"])
