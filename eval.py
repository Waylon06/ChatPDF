"""Retrieval evaluation: measures retrieval quality without calling the LLM.

The LLM's answer mixes generation quality, so it cannot show whether a
retrieval change helped. Evaluating retrieval alone isolates the variable,
is comparable across parameter changes, and costs no API tokens.
Run: uv run python eval.py <paper.pdf>
"""
import sys
from rag import (
    DISTANCE_THRESHOLD,
    create_faiss_index,
    embed_model,
    extract_text_from_pdf,
    process_pdf,
)

# Expected pages verified against the PDF itself. A list, because some
# answers span pages or appear in more than one place; hitting any one
# of them counts. None = out-of-document question, expected to be refused.
QUESTIONS = [
    {"q": "what is the purpose of this paper", "expected_page": [1, 2]},
    {"q": "what is multi-head attention", "expected_page": [4, 5]},
    {"q": "how many layers does the encoder have", "expected_page": [2]},
    {"q": "how does positional encoding work", "expected_page": [5, 6]},
    {"q": "why is scaled dot-product attention divided by sqrt(d_k)", "expected_page": [4]},
    {"q": "what training data was used", "expected_page": [7]},
    {"q": "what BLEU score did the Transformer achieve", "expected_page": [1, 8]},
    {"q": "what is the capital of France", "expected_page": None},
    {"q": "how to cook fried rice", "expected_page": None},
    {"q": "who won the World Cup 2022", "expected_page": None},
]

def retrieve(question, chunks, index):
    # Same logic as app.py: top-10 candidates, drop chunks adjacent to an
    # already-selected one (overlap makes neighbours near-duplicates),
    # backfill from skipped if fewer than 5 remain.
    # Returns top-5 (was top-3; see eval_results.md Experiment 1).
    # TODO: extract this into rag.py so app and eval share one copy.
    q_emb = embed_model.encode([question])
    distances, indices = index.search(q_emb, k=10)
    selected, skipped = [], []
    for rank, idx in enumerate(indices[0]):
        if len(selected) >= 5:
            break
        if any(abs(idx - s) == 1 for s, _ in selected):
            skipped.append((idx, distances[0][rank]))
        else:
            selected.append((idx, distances[0][rank]))
    for pair in skipped:
        if len(selected) >= 5:
            break
        selected.append(pair)
    return selected

def main():
    # sys.argv[1] is the PDF path from the command line.
    pdf_path = sys.argv[1]
    with open(pdf_path, "rb") as f:
        pages = extract_text_from_pdf(f)
    chunks, embeddings = process_pdf(pages)
    index = create_faiss_index(embeddings)

    # Counters: hits/in_doc -> Hit@5; refusal_correct/out_doc -> refusal
    # accuracy; false_refusals -> in-document questions wrongly refused.
    hits = 0
    in_doc = 0
    refusal_correct = 0
    out_doc = 0
    false_refusals = 0

    for item in QUESTIONS:
        selected = retrieve(item["q"], chunks, index)
        # Page number of each selected chunk; chunks[idx] is (page, text).
        top_pages = [chunks[idx][0] for idx, _ in selected]
        # Refusal is decided by the single closest chunk, same as app.py.
        best = selected[0][1]
        expected = item["expected_page"]
        if expected is None:
            out_doc += 1
            ok = best > DISTANCE_THRESHOLD
            refusal_correct += ok
            print(f"OUT  best={best:.3f} refused={ok}  {item['q']}")
        else:
            in_doc += 1
            # Hit if any expected page appears in the top-5 pages.
            hit = any(p in top_pages for p in expected)
            hits += hit
            if best > DISTANCE_THRESHOLD:
                false_refusals += 1
            print(f"IN   expected p{expected} top={top_pages} best={best:.3f} hit={hit}  {item['q']}")

    print(f"\nHit@5: {hits}/{in_doc} = {hits/in_doc:.0%}")
    print(f"Refusal accuracy: {refusal_correct}/{out_doc}")
    print(f"False refusals: {false_refusals}")

if __name__ == "__main__":
    main()