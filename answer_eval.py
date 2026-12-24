"""Answer-quality evaluation: runs the 10 eval questions through the full
RAG pipeline (retrieve + LLM) and writes answers to answer_eval.md for
manual judging. Retrieval quality is measured separately by eval.py;
this script measures what the user actually sees.

Run: uv run python answer_eval.py <paper.pdf>
Costs 10 LLM calls (7 in-document + 3 that should be refused by the
distance threshold before the LLM is called).
"""
import os
import sys
from datetime import date

from dotenv import load_dotenv
from openai import OpenAI

from eval import QUESTIONS
from rag import (
    DISTANCE_THRESHOLD,
    create_faiss_index,
    extract_text_from_pdf,
    process_pdf,
    retrieve,
)

load_dotenv()
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)


def answer_question(question, chunks, index):
    selected = retrieve(question, chunks, index)
    best_distance = float(selected[0][1]) if selected else float("inf")
    # Same refusal gate as app.py: refuse before calling the LLM.
    if best_distance > DISTANCE_THRESHOLD:
        return "No relevant information found in the PDF for your question.", best_distance
    context = "\n\n".join(
        f"[p.{chunks[idx][0]}] {chunks[idx][1]}" for idx, _ in selected
    )
    prompt = f"""
    Answer the question based only on the PDF content below.
    If the content does not contain the answer, say "The PDF does not mention this."
    Cite the page number for each fact, like [p.5].

    PDF content:
    {context}

    Question: {question}
    """
    response = client.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "user", "content": prompt}],
        extra_body={"thinking": {"type": "disabled"}},
    )
    return response.choices[0].message.content, best_distance


def main():
    pdf_path = sys.argv[1]
    with open(pdf_path, "rb") as f:
        pages = extract_text_from_pdf(f)
    chunks, embeddings = process_pdf(pages)
    index = create_faiss_index(embeddings)

    selected = retrieve("what is the purpose of this paper", chunks, index)
    for idx, dist in selected:
        page, text = chunks[idx]
        print(f"[p.{page}] chunk {idx} dist {dist:.3f}")
        print(text[:200])
        print("---")

    lines = [
        "# Answer quality check (manual)",
        "",
        f"Prompt version: grounded + page citations ({date.today().isoformat()})",
        "Model: deepseek-flash, thinking disabled",
        "",
        "| Question | Expected pages | Best distance | Answer | Correct? | Citation correct? |",
        "|---|---|---|---|---|---|",
    ]
    for item in QUESTIONS:
        answer, best = answer_question(item["q"], chunks, index)
        # Table cells cannot contain raw newlines or pipes.
        answer_cell = answer.replace("\n", " ").replace("|", "\\|")
        expected = item["expected_page"] if item["expected_page"] else "refuse"
        lines.append(
            f"| {item['q']} | {expected} | {best:.3f} | {answer_cell} | | |"
        )
        print(f"done: {item['q']}")

    with open("answer_eval.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("Wrote answer_eval.md — fill in the last two columns by hand.")


if __name__ == "__main__":
    main()
