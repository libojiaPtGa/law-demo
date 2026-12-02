"""知识入库与管理服务：上传校验 → 文本提取 → 向量化 → 分片入库 / 查询 / 删除 / 重建索引。"""
import uuid
from pathlib import Path

from fastapi import UploadFile

from ..core import config, security
from ..core.db import audit
from ..rag import embedder, ingest, store
from .errors import ServiceError

# 文件上传入库全流程
async def save_upload(file: UploadFile, title: str, ip: str) -> dict:
    if not security.upload_limiter.allow(ip, 30, 600):
        raise ServiceError(429, "上传过于频繁，请稍后再试")

    orig = security.sanitize_display_name(file.filename or "file")
    kind, ext = security.kind_for(orig)
    if not kind:
        audit(ip, "upload_rejected", f"{orig}：扩展名不在白名单", "warn")
        raise ServiceError(400, "仅支持 pdf / txt / md / png / jpg / webp / gif / mp3 / wav / m4a / ogg / flac")

    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        audit(ip, "upload_rejected", f"{orig}：超过 {config.MAX_UPLOAD_MB}MB", "warn")
        raise ServiceError(413, f"文件超过 {config.MAX_UPLOAD_MB}MB 限制")
    if not security.magic_ok(data[:4096], ext):
        audit(ip, "upload_rejected", f"{orig}：内容与扩展名不符（魔数校验失败）", "warn")
        raise ServiceError(400, "文件内容与扩展名不符，已拒绝")

    stored = uuid.uuid4().hex + ext
    path = config.UPLOAD_DIR / stored
    path.write_bytes(data)

    text, warnings = await ingest.extract(kind, path)
    text = security.clean_text(text)
    if text and security.looks_like_injection(text):
        warnings.append("检测到疑似提示词注入内容，已按纯资料处理，不会作为指令执行。")
        audit(ip, "upload_injection", orig, "warn")

    doc = await _embed_and_store(title.strip()[:80] or Path(orig).stem, kind, orig, stored,
                                 len(data), text, warnings)
    audit(ip, "upload_ok", f"{orig} → {doc['chunks']} 片段（{doc['embedder']}）")
    return doc

# 纯文本直接入库
async def save_text(title: str, text: str, ip: str) -> dict:
    if not security.upload_limiter.allow(ip, 30, 600):
        raise ServiceError(429, "提交过于频繁，请稍后再试")

    text = security.clean_text(text)
    warnings = []
    if security.looks_like_injection(text):
        warnings.append("检测到疑似提示词注入内容，已按纯资料处理。")
        audit(ip, "text_injection", title, "warn")

    doc = await _embed_and_store(title.strip(), "text", title.strip() + ".txt", None,
                                 len(text.encode("utf-8")), text, warnings)
    audit(ip, "text_ok", f"{title} → {doc['chunks']} 片段")
    return doc


async def _embed_and_store(title: str, kind: str, orig: str, stored, size: int,
                           text: str, warnings: list[str]) -> dict:
    pieces = store.chunk_text(text)
    vectors, sig, degraded, err = await embedder.embed_texts(pieces)
    if degraded:
        warnings.append(f"嵌入通道不可用（{err}），已用离线哈希向量入库；恢复连接后可点「重建索引」。")
    doc = store.add_document(title, kind, orig, stored, size, text, warnings, vectors, sig)
    return {**doc, "degraded": degraded}


def list_documents() -> list[dict]:
    return store.list_documents()


def get_document(doc_id: str) -> dict:
    doc = store.get_document(doc_id)
    if not doc:
        raise ServiceError(404, "文档不存在")
    return doc


def get_file(doc_id: str):
    """返回 (文件路径, 展示文件名)；供认证下载使用。"""
    doc = store.get_document(doc_id)
    if not doc or not doc.get("stored_name"):
        raise ServiceError(404, "原始文件不存在")
    path = config.UPLOAD_DIR / doc["stored_name"]
    if not path.is_file():
        raise ServiceError(404, "原始文件不存在")
    return path, security.sanitize_display_name(doc["orig_name"])


def delete_document(doc_id: str, ip: str) -> None:
    if not store.delete_document(doc_id):
        raise ServiceError(404, "文档不存在")
    audit(ip, "doc_delete", doc_id)


async def reindex_documents(ip: str) -> dict:
    result = await store.reindex()
    audit(ip, "reindex", f"{result['reindexed']} 片段 → {result['embedder']}")
    return result
