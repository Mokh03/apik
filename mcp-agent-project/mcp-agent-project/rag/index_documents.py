# rag/index_documents.py
import os, glob, csv, re
from typing import List, Dict, Optional, Sequence
import numpy as np
from chromadb import PersistentClient
try:
    from fastembed import TextEmbedding  # ← local embeddings (CPU)
except ImportError as e:
    raise ImportError(
        "Missing dependency 'fastembed'. Install it in your project's environment:\n"
        "  python -m pip install fastembed\n"
        "Ensure VS Code selects the same Python interpreter (Ctrl/Cmd+Shift+P -> Python: Select Interpreter)."
    ) from e
# ------------------- Config -------------------
BASE_DIR = os.path.dirname(__file__)
DOCS_DIR = os.path.join(BASE_DIR, "docs")
DB_DIR   = os.path.join(BASE_DIR, "chroma_db")
COLLECTION_NAME = "kb_docs"

CHUNK_SIZE     = int(os.getenv("RAG_CHUNK_SIZE", "1200"))
CHUNK_OVERLAP  = int(os.getenv("RAG_CHUNK_OVERLAP", "50"))

CSV_MAX_ROWS: Optional[int] = int(os.getenv("RAG_CSV_MAX_ROWS", "20000"))
CSV_TEXT_COLUMN: Optional[str] = os.getenv("RAG_CSV_TEXT_COL") or None
CSV_INCLUDE_REGEX: Optional[str] = os.getenv("RAG_INCLUDE_REGEX") or r"(ship|shipping|deliver|delivery|package|parcel|courier|delay|delayed|tracking)"

CANDIDATE_TEXT_COLS = ["text","message","content","body","description","tweet","comment","review","complaint","issue","notes","summary"]

UPSERT_BATCH_SIZE = int(os.getenv("RAG_BATCH_SIZE", "256"))

# Local embedder (384-dim). You can swap to "jinaai/jina-embeddings-v2-base-en" etc.
EMBED_MODEL = os.getenv("RAG_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
embedder = TextEmbedding(model_name=EMBED_MODEL)

# ------------------- Helpers -------------------
def tag_for_path(path: str) -> str:
    p = path.replace("\\", "/").lower()
    return "kaggle" if "/docs/kaggle/" in p or "/kaggle/" in p else "general"

def _clean_text(s: str) -> str:
    s = re.sub(r'https?://\S+', '', s or '')
    s = re.sub(r'@\w+', '@user', s)
    s = ' '.join(s.split())
    return s.strip()

def chunk_text(text: str, size: int, overlap: int) -> List[str]:
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i:i+size])
        i += max(size - overlap, 1)
    return [c.strip() for c in chunks if c.strip()]

def read_txt_md(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def read_pdf(path: str) -> str:
    try:
        import pypdf
    except ImportError:
        raise RuntimeError("Install pypdf (pip install pypdf)")
    reader = pypdf.PdfReader(path)
    return "\n".join([_clean_text(p.extract_text() or "") for p in reader.pages])

def _pick_csv_text_column(fieldnames: Optional[Sequence[str]]) -> str:
    if not fieldnames: return ""
    fn_list = list(fieldnames)
    if CSV_TEXT_COLUMN and CSV_TEXT_COLUMN in fn_list: return CSV_TEXT_COLUMN
    for c in CANDIDATE_TEXT_COLS:
        if c in fn_list: return c
    return fn_list[0]

def read_csv_as_text(path: str) -> str:
    lines: List[str] = []
    pat = re.compile(CSV_INCLUDE_REGEX, re.I) if CSV_INCLUDE_REGEX else None
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        if not rd.fieldnames: return ""
        col = _pick_csv_text_column(rd.fieldnames)
        kept = 0
        for _, row in enumerate(rd):
            raw = row.get(col, "") or ""
            if pat and not pat.search(raw): continue
            txt = _clean_text(raw)
            if txt:
                lines.append(f"- {txt}")
                kept += 1
                if CSV_MAX_ROWS and kept >= CSV_MAX_ROWS: break
    return "\n\n".join(lines)

def load_documents() -> List[Dict]:
    files: List[str] = []
    files += glob.glob(os.path.join(DOCS_DIR, "**", "*.txt"), recursive=True)
    files += glob.glob(os.path.join(DOCS_DIR, "**", "*.md"),  recursive=True)
    files += glob.glob(os.path.join(DOCS_DIR, "**", "*.pdf"), recursive=True)
    files += glob.glob(os.path.join(DOCS_DIR, "**", "*.csv"), recursive=True)

    print(f"DOCS_DIR: {DOCS_DIR}")
    print(f"Found files: {len(files)}")

    docs: List[Dict] = []
    for fp in files:
        ext = os.path.splitext(fp)[1].lower()
        try:
            if ext in [".txt", ".md"]:
                text = read_txt_md(fp)
            elif ext == ".pdf":
                text = read_pdf(fp)
            elif ext == ".csv":
                text = read_csv_as_text(fp)
            else:
                continue
        except Exception as e:
            print(f"[warn] Skipping {fp} due to read error: {e}")
            continue
        text = _clean_text(text)
        if text:
            docs.append({"path": fp, "text": text})
        else:
            print(f"[warn] Skipping empty/blank after cleaning: {fp}")
    return docs

def embed_batch(texts: List[str]) -> List[List[float]]:
    # fastembed streams embeddings; collect into Python lists
    vecs = []
    for v in embedder.embed(texts):
        vecs.append(list(v))
    return vecs

def main() -> None:
    os.makedirs(DB_DIR, exist_ok=True)
    db = PersistentClient(path=DB_DIR)
    coll = db.get_or_create_collection(COLLECTION_NAME)

    docs = load_documents()
    if not docs:
        raise SystemExit(f"No documents found in {DOCS_DIR}")

    ids, metadatas, chunks = [], [], []
    seen = set()
    total_parts = 0

    for d in docs:
        parts = chunk_text(d["text"], CHUNK_SIZE, CHUNK_OVERLAP)
        tag = tag_for_path(d["path"])
        total_parts += len(parts)
        for i, part in enumerate(parts):
            key = hash(part)
            if key in seen: continue
            seen.add(key)
            ids.append(f"{d['path']}::chunk_{i}")
            metadatas.append({"source": d["path"], "tag": tag, "chunk_index": i})
            chunks.append(part)

    print(f"[index] Raw parts: {total_parts} | Unique chunks: {len(chunks)} (files: {len(docs)})")

    for start in range(0, len(chunks), UPSERT_BATCH_SIZE):
        end = min(start + UPSERT_BATCH_SIZE, len(chunks))
        batch_docs = chunks[start:end]
        batch_ids  = ids[start:end]
        batch_meta = metadatas[start:end]

        batch_embs = embed_batch(batch_docs)
        coll.upsert(
            ids=batch_ids,
            documents=batch_docs,
            metadatas=batch_meta,
            embeddings=np.array(batch_embs, dtype=float),
        )
        print(f"[index] Upserted {end}/{len(chunks)}")

    print("✅ Done. Chroma DB stored in:", DB_DIR)

if __name__ == "__main__":
    main()
