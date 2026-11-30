import re
import sqlite3
import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

df = pd.read_sql("""
    SELECT j.id, j.title, c.name AS company_name, j.location,
           j.title || '. ' || substr(j.description, 1, 1500) AS text
    FROM jobs j JOIN companies c ON c.id = j.company_id
    WHERE j.status = 'active'
    ORDER BY j.id
""", sqlite3.connect("data/app.db")).fillna("")
emb = np.load("data/emb.npy")[df["id"].to_numpy()]  # keeps vectors aligned with active jobs
model = SentenceTransformer("all-MiniLM-L6-v2")


def tokenize(s):
    return re.findall(r"[a-z0-9+#]+", s.lower())


bm25 = BM25Okapi([tokenize(t) for t in df["text"]])


def bm25_rank(q, n):
    scores = bm25.get_scores(tokenize(q))
    return scores.argsort()[::-1][:n]


def vector_rank(q, n):
    v = model.encode([q], normalize_embeddings=True)[0]
    scores = emb @ v
    return scores.argsort()[::-1][:n]


def hybrid_rank(q, n, rrf_k=60, pool=100):
    fused = {}
    for ranking in (bm25_rank(q, pool), vector_rank(q, pool)):
        for rank, idx in enumerate(ranking):
            fused[int(idx)] = fused.get(int(idx), 0) + 1 / (rrf_k + rank + 1)
    return sorted(fused, key=fused.get, reverse=True)[:n]


def search(q, mode="hybrid", k=10, exclude=()):
    exclude = set(exclude)  # job ids to hide, e.g. jobs the user rejected
    fn = {"bm25": bm25_rank, "vector": vector_rank, "hybrid": hybrid_rank}[mode]
    results = []
    for i in fn(q, k + len(exclude)):
        row = df.iloc[int(i)]
        if int(row["id"]) in exclude:
            continue
        results.append({
            "rank": len(results) + 1,
            "id": int(row["id"]),
            "title": row["title"],
            "company": row["company_name"],
            "location": row["location"],
        })
        if len(results) == k:
            break
    return results