import os

import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://chatpdf:chatpdf_dev@localhost:5432/chatpdf",
)


def save_document(document_id, filename, page_count, chunks, embeddings):
    """chunks: list[(page, text)]; embeddings: shape (n, 384) 的数组，顺序与 chunks 一一对应。"""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO documents (id, filename, page_count) VALUES (%s, %s, %s)",
                (document_id, filename, page_count),
            )
            cur.executemany(
                "INSERT INTO chunks (document_id, chunk_index, page, text, embedding)"
                " VALUES (%s, %s, %s, %s, %s::vector)",
                [
                    (
                        document_id,
                        i,
                        page,
                        text,
                        "[" + ",".join(str(float(x)) for x in embeddings[i]) + "]",
                    )
                    for i, (page, text) in enumerate(chunks)
                ],
            )
        conn.commit()


def list_documents_from_db():
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT d.id, d.filename, count(c.id) AS chunk_count"
                " FROM documents d LEFT JOIN chunks c ON c.document_id = d.id"
                " GROUP BY d.id, d.filename, d.created_at"
                " ORDER BY d.created_at"
            )
            return [
                {"id": str(row[0]), "filename": row[1], "chunk_count": row[2]}
                for row in cur.fetchall()
            ]