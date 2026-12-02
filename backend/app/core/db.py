"""SQLite 存储：文档、向量片段、配置键值、安全审计日志。全部参数化查询。"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config
# 数据初始化的代码
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    kind TEXT NOT NULL,
    orig_name TEXT NOT NULL,
    stored_name TEXT,
    size INTEGER DEFAULT 0,
    chars INTEGER DEFAULT 0,
    chunks INTEGER DEFAULT 0,
    warnings TEXT DEFAULT '',
    embedder TEXT DEFAULT '',
    full_text TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding BLOB,
    embedder TEXT NOT NULL,
    dim INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_chunks_embedder ON chunks(embedder);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    ip TEXT DEFAULT '',
    event TEXT NOT NULL,
    detail TEXT DEFAULT '',
    level TEXT DEFAULT 'info'
);
"""


@contextmanager
def get_db():
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

# 数据初始化
def init_db():
    with get_db() as conn:
        conn.executescript(SCHEMA)

# 生成标准时间字符串，日志时间戳
def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

# 读取键值对配置
def kv_get(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
    return row["v"] if row else default

# 保存/更新键值对配置
def kv_set(conn, key: str, value: str):
    conn.execute(
        "INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
        (key, value),
    )

# 写入一条审计日志
def audit(ip: str, event: str, detail: str = "", level: str = "info"):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO audit(ts,ip,event,detail,level) VALUES(?,?,?,?,?)",
            (now_iso(), ip, event, detail[:500], level),
        )


def list_audit(limit: int = 100):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id,ts,ip,event,detail,level FROM audit ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
