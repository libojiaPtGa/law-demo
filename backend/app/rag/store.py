"""向量存储与检索：SQLite + numpy 余弦相似度（数据量小，无需专用向量库）。"""
import re
import uuid

import numpy as np

from ..core import config
from ..core.db import get_db, now_iso
from . import embedder


def chunk_text(text: str) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []
    chunks, start = [], 0
    size, overlap = config.CHUNK_SIZE, config.CHUNK_OVERLAP
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # 尽量在句末截断（向前找 60 字内的句号/换行）
            window = text[max(start, end - 60):end]
            cuts = [m.end() for m in re.finditer(r"[。！？.!?\n]", window)]
            if cuts:
                end = max(start, end - 60) + cuts[-1]
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def add_document(title: str, kind: str, orig_name: str, stored_name, size: int,
                 text: str, warnings: list[str], vectors: np.ndarray, sig: str) -> dict:
    pieces = chunk_text(text)
    doc_id = uuid.uuid4().hex[:16]
    with get_db() as conn:
        conn.execute(
            "INSERT INTO documents(id,title,kind,orig_name,stored_name,size,chars,chunks,"
            "warnings,embedder,full_text,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (doc_id, title, kind, orig_name, stored_name, size, len(text), len(pieces),
             "\n".join(warnings), sig if pieces else "", text, now_iso()),
        )
        for i, piece in enumerate(pieces):
            blob = vectors[i].tobytes() if i < len(vectors) else None
            conn.execute(
                "INSERT INTO chunks(doc_id,idx,text,embedding,embedder,dim) VALUES(?,?,?,?,?,?)",
                (doc_id, i, piece, blob, sig, vectors.shape[1] if i < len(vectors) else 0),
            )
    return {"id": doc_id, "title": title, "kind": kind, "chars": len(text),
            "chunks": len(pieces), "warnings": warnings, "embedder": sig if pieces else ""}


def search(qvec: np.ndarray, sig: str, top_k: int = config.TOP_K):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT c.id,c.doc_id,c.idx,c.text,c.embedding,c.dim,d.title "
            "FROM chunks c JOIN documents d ON d.id=c.doc_id WHERE c.embedder=?",
            (sig,),
        ).fetchall()
    rows = [r for r in rows if r["embedding"]]
    if not rows:
        return []
    mat = np.stack([np.frombuffer(r["embedding"], dtype=np.float32) for r in rows])
    if mat.shape[1] != qvec.shape[0]:
        return []
    sims = mat @ qvec
    order = np.argsort(-sims)[:top_k]
    out = []
    for i in order:
        score = float(sims[i])
        if score < config.MIN_CHUNK_SIM:
            continue
        r = rows[int(i)]
        out.append({"doc_id": r["doc_id"], "title": r["title"], "idx": r["idx"],
                    "text": r["text"], "score": round(score, 4)})
    return out


def list_documents():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id,title,kind,orig_name,size,chars,chunks,warnings,embedder,created_at "
            "FROM documents ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_document(doc_id: str):
    with get_db() as conn:
        doc = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not doc:
            return None
        chunks = conn.execute(
            "SELECT idx,text FROM chunks WHERE doc_id=? ORDER BY idx", (doc_id,)
        ).fetchall()
    d = dict(doc)
    d.pop("full_text", None)
    d["chunk_texts"] = [dict(c) for c in chunks]
    return d


def delete_document(doc_id: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT stored_name FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not row:
            return False
        conn.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    if row["stored_name"]:
        path = config.UPLOAD_DIR / row["stored_name"]
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    return True


async def reindex():
    """用当前嵌入通道重新向量化全部片段，统一 embedder 签名。"""
    with get_db() as conn:
        rows = conn.execute("SELECT id,doc_id,text FROM chunks ORDER BY id").fetchall()
    if not rows:
        return {"reindexed": 0, "embedder": embedder.signature(), "degraded": False}
    texts = [r["text"] for r in rows]
    vecs, sig, degraded, err = [], None, False, None
    for i in range(0, len(texts), 32):
        v, s, d, e = await embedder.embed_texts(texts[i:i + 32])
        vecs.append(v)
        sig, degraded, err = s, d, e
    mat = np.concatenate(vecs, axis=0)
    with get_db() as conn:
        for r, v in zip(rows, mat):
            conn.execute("UPDATE chunks SET embedding=?,embedder=?,dim=? WHERE id=?",
                         (v.tobytes(), sig, len(v), r["id"]))
        conn.execute("UPDATE documents SET embedder=? WHERE chunks>0", (sig,))
    return {"reindexed": len(rows), "embedder": sig, "degraded": degraded, "error": err}
