"""向量化：OpenAI 兼容 embeddings（DeepSeek 无嵌入，实际走千问/自定义）/ 本地 Ollama /
离线哈希词袋回退。

嵌入通道由 config.EMBED_PROVIDER 决定（与对话通道解耦，DeepSeek 也能搭配千问嵌入）。
每个向量记录 embedder 签名（通道:模型），检索只在同签名向量间进行；
切换嵌入模型后可用「重建索引」统一签名。
"""
import math
import re
import zlib

import httpx
import numpy as np

from ..core import config
from . import netgate

_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")

# 从配置文件读取当前指定用来做向量化的通道配置
def embed_conf() -> dict:
    """当前嵌入通道配置。"""
    return config.PROVIDERS[config.EMBED_PROVIDER]

# 生成当前嵌入模型的唯一“坐标系标签”
def signature(provider: str | None = None) -> str:
    """当前嵌入模型的签名，如 qwen:text-embedding-v3 / ollama:nomic-embed-text。"""
    conf = embed_conf()
    if conf["kind"] == "ollama":
        return f"ollama:{conf['embed_model']}"
    return f"{config.EMBED_PROVIDER}:{conf['embed_model']}"

# offline_embed(texts)：离线哈希词袋兜底引擎
def offline_embed(texts: list[str]) -> np.ndarray:
    """纯 Python 哈希词袋向量：中文按字+相邻二字组，英文数字按词。离线可跑。"""
    vecs = np.zeros((len(texts), config.OFFLINE_DIM), dtype=np.float32)
    for i, text in enumerate(texts):
        chars = _TOKEN_RE.findall(text.lower())
        tokens = list(chars)
        for a, b in zip(chars, chars[1:]):
            if "\u4e00" <= a <= "\u9fff" and "\u4e00" <= b <= "\u9fff":
                tokens.append(a + b)
        tf: dict[int, int] = {}
        for tok in tokens:
            idx = zlib.crc32(tok.encode()) % config.OFFLINE_DIM
            tf[idx] = tf.get(idx, 0) + 1
        for idx, n in tf.items():
            vecs[i, idx] = 1.0 + math.log(n)
        norm = np.linalg.norm(vecs[i])
        if norm > 0:
            vecs[i] /= norm
    return vecs

# _openai_embed(texts)：云端 OpenAI 兼容接口引擎
async def _openai_embed(texts: list[str]) -> np.ndarray:
    conf = embed_conf()
    base = conf["base_url"]
    netgate.check(base)
    try:
        async with httpx.AsyncClient(timeout=netgate.timeout()) as client:
            resp = await client.post(
                f"{base}/embeddings",
                headers={"Authorization": f"Bearer {conf['api_key']}"},
                json={"model": conf["embed_model"], "input": texts},
            )
            resp.raise_for_status()
            data = resp.json()["data"]
            data.sort(key=lambda d: d.get("index", 0))
            vecs = np.asarray([d["embedding"] for d in data], dtype=np.float32)
        netgate.succeeded(base)
        return vecs
    except Exception as exc:
        netgate.failed(base, exc)
        raise

# _ollama_embed(texts)：本地 Ollama 引擎
async def _ollama_embed(texts: list[str]) -> np.ndarray:
    conf = embed_conf()
    base = conf["base_url"]
    netgate.check(base)
    try:
        async with httpx.AsyncClient(timeout=netgate.timeout()) as client:
            resp = await client.post(
                f"{base}/api/embed",
                json={"model": conf["embed_model"], "input": texts},
            )
            resp.raise_for_status()
            vecs = np.asarray(resp.json()["embeddings"], dtype=np.float32)
        netgate.succeeded(base)
        return vecs
    except Exception as exc:
        netgate.failed(base, exc)
        raise

# 统一总调度入口：async def embed_texts(texts)
async def embed_texts(texts: list[str]):
    """返回 (向量矩阵, 签名, 是否降级, 错误信息)。

    按 config.EMBED_BATCH 分批请求（千问 text-embedding-v3 单批 ≤ 10 条），
    嵌入通道失败（未配 key / 网络不通 / 模型缺失）时自动降级为离线哈希向量，
    保证上传与检索永远可用。
    """
    if not texts:
        return np.zeros((0, config.OFFLINE_DIM), dtype=np.float32), signature(), False, None
    err = None
    try:
        conf = embed_conf()
        if conf["kind"] == "openai" and not conf["api_key"]:
            raise RuntimeError(f"未配置 {config.EMBED_PROVIDER.upper()}_API_KEY")
        parts = []
        for i in range(0, len(texts), config.EMBED_BATCH):
            batch = texts[i : i + config.EMBED_BATCH]
            if conf["kind"] == "openai":
                parts.append(await _openai_embed(batch))
            else:
                parts.append(await _ollama_embed(batch))
        vecs = np.vstack(parts)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vecs / norms, signature(), False, None
    except Exception as exc:  # 网络/配置问题 → 离线回退
        err = f"{type(exc).__name__}: {exc}"[:300]
    return offline_embed(texts), config.OFFLINE_SIG, True, err
