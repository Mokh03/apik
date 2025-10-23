from __future__ import annotations
import os
from typing import List, Any, cast
from flask import Flask, request, jsonify
from chromadb import PersistentClient
from fastembed import TextEmbedding

BASE_DIR = os.path.dirname(__file__)
DB_DIR   = os.path.join(BASE_DIR, "chroma_db")
COLLECTION_NAME = "kb_docs"
DEFAULT_K = 3

EMBED_MODEL = os.getenv("RAG_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
embedder = TextEmbedding(model_name=EMBED_MODEL)

app = Flask(__name__)
db  = PersistentClient(path=DB_DIR)
coll = db.get_or_create_collection(COLLECTION_NAME)

def embed_query(text: str) -> List[float]:
    # ensure we use an iterator to safely call next() on the iterable,
    # and convert the numpy array to a Python list
    arr = next(iter(embedder.embed([text])))
    return arr.tolist()

@app.get("/health")
def health():
    try:
        count = coll.count()
    except Exception as e:
        count = f"error: {e}"
    return jsonify(ok=True, db_dir=DB_DIR, collection=COLLECTION_NAME, model=EMBED_MODEL, count=count), 200

@app.get("/retrieve")
def retrieve():
    q = (request.args.get("q") or "").strip()
    k = int(request.args.get("k") or DEFAULT_K)
    source = (request.args.get("source") or "").strip().lower()

    if not q:
        return jsonify(error="missing query param 'q'"), 400

    try:
        q_vec = embed_query(q)
    except Exception as e:
        return jsonify(error="embed_failed", details=str(e)), 500

    where = {}
    if source == "kaggle":
        where = {"tag": {"$eq": "kaggle"}}

    try:
        res = coll.query(query_embeddings=[q_vec], n_results=k, where=cast(Any, where) if where else None)
    except Exception as e:
        # most common here: dimension mismatch
        return jsonify(error="query_failed", hint="reindex with the same embedder as retriever (BGE 384-dim)", details=str(e)), 500

    docs = []
    if isinstance(res, dict):
        documents = res.get("documents")
        # ensure documents is a non-empty list before indexing
        if isinstance(documents, list) and len(documents) > 0:
            first = documents[0]
            if isinstance(first, list):
                docs = first
            else:
                # handle unexpected single-item formats by wrapping or ignoring
                docs = [first] if first is not None else []

    return jsonify(ok=True, query=q, k=k, applied_filter=(where or {"tag":"all"}), results=docs), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
