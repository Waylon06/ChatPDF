import sys
from rag import (
    DISTANCE_THRESHOLD,
    create_faiss_index,
    embed_model,
    extract_text_from_pdf,
    process_pdf,
)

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
    q_emb = embed_model.encode([question])
    distances, indices = index.search(q_emb, k=10)
    selected, skipped = [], []
    for rank, idx in enumerate(indices[0]):
        if len(selected) >= 3:
            break
        if any(abs(idx - s) == 1 for s, _ in selected):
            skipped.append((idx, distances[0][rank]))
        else:
            selected.append((idx, distances[0][rank]))
    for pair in skipped:
        if len(selected) >= 3:
            break
        selected.append(pair)
    return selected

def main():
    pdf_path = sys.argv[1]
    with open(pdf_path, "rb") as f:
        pages = extract_text_from_pdf(f)
    chunks, embeddings = process_pdf(pages)
    index = create_faiss_index(embeddings)

    hits = 0
    in_doc = 0
    refusal_correct = 0
    out_doc = 0
    false_refusals = 0

    for item in QUESTIONS:
        selected = retrieve(item["q"], chunks, index)
        top_pages = [chunks[idx][0] for idx, _ in selected]
        best = selected[0][1]
        expected = item["expected_page"]
        if expected is None:
            out_doc += 1
            ok = best > DISTANCE_THRESHOLD
            refusal_correct += ok
            print(f"OUT  best={best:.3f} refused={ok}  {item['q']}")
        else:
            in_doc += 1
            hit = any(p in top_pages for p in expected)
            hits += hit
            if best > DISTANCE_THRESHOLD:
                false_refusals += 1
            print(f"IN   expected p{expected} top={top_pages} best={best:.3f} hit={hit}  {item['q']}")

    print(f"\nHit@3: {hits}/{in_doc} = {hits/in_doc:.0%}")
    print(f"Refusal accuracy: {refusal_correct}/{out_doc}")
    print(f"False refusals: {false_refusals}")

if __name__ == "__main__":
    main()