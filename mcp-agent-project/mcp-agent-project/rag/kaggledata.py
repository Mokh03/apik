# rag/kaggle_lib.py
import csv, pathlib, re

OUT = pathlib.Path(__file__).resolve().parent / "docs" / "kaggle"
OUT.mkdir(parents=True, exist_ok=True)

TITLE_FIELDS = {"title","headline","name","id"}
TEXT_FIELDS  = {"text","content","body","article","passage","document","abstract","description"}
Q_FIELDS     = {"question","query","prompt"}
A_FIELDS     = {"answer","response","label"}

SAFE = re.compile(r"[^A-Za-z0-9._-]+")

def _safe(name, i):
    s = (name or f"row-{i}").strip()
    s = SAFE.sub("-", s).strip("-")
    return s or f"row-{i}"

def _write_md(base, i, title=None, text=None, q=None, a=None):
    fn = _safe(title or q or base.stem, i) + ".md"
    p = OUT / fn
    parts = []
    if title: parts.append(f"# {title}")
    if text:  parts.append(text.strip())
    if q or a:
        if q: parts.append(f"**Question:** {q}")
        if a: parts.append(f"**Answer:** {a}")
    if not parts: parts.append("(empty row)")
    p.write_text("\n\n".join(parts) + "\n", encoding="utf-8")

def _handle_csv(path, limit):
    with open(path, "r", encoding="utf-8", errors="ignore", newline="") as f:
        rd = csv.DictReader(f)
        keys = set(rd.fieldnames or [])
        pick = lambda opts: next((k for k in opts if k in keys), None)
        t,x,q,a = map(pick, [TITLE_FIELDS, TEXT_FIELDS, Q_FIELDS, A_FIELDS])
        for i, row in enumerate(rd):
            if limit and i >= limit: break
            _write_md(pathlib.Path(path), i,
                      title=(row.get(t) if t else None),
                      text=(row.get(x) if x else None),
                      q=(row.get(q) if q else None),
                      a=(row.get(a) if a else None))

def build_docs(inp: str, limit: int = 2000) -> str:
    """Import-safe: call this from Flask or tests. Returns output folder."""
    src = pathlib.Path(inp)
    if src.is_file() and src.suffix.lower() == ".csv":
        _handle_csv(src, limit)
    else:
        for p in src.rglob("*.csv"):
            _handle_csv(p, limit)
    return str(OUT)
