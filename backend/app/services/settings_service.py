"""模型设置：当前通道读写、前端选项列表、连通性测试、统计。"""
from ..core import config
from ..core.db import audit, get_db, kv_get, kv_set
from ..rag import embedder, llm
from .errors import ServiceError

# 读取当前生效的模型通道
def get_provider() -> str:
    """当前对话通道；存储值非法时回退默认值。"""
    with get_db() as conn:
        provider = kv_get(conn, "provider", "") or config.DEFAULT_PROVIDER
    return provider if provider in config.PROVIDERS else config.DEFAULT_PROVIDER

# 组装前端“模型设置面板”所需的全部状态数据
def payload() -> dict:
    """前端模型面板所需的完整状态。"""
    provider = get_provider()
    sig = embedder.signature()
    with get_db() as conn:
        foreign = conn.execute(
            "SELECT COUNT(*) AS c FROM chunks WHERE embedder != ?", (sig,)).fetchone()["c"]
    providers = [
        {
            "id": pid,
            "name": c["name"],
            "kind": c["kind"],
            "base_url": c["base_url"],
            "chat_model": c["chat_model"],
            "embed_model": c["embed_model"],
            "configured": True if c["kind"] == "ollama" else bool(c["api_key"]),
            "desc": c["desc"],
        }
        for pid, c in config.PROVIDERS.items()
    ]
    return {
        "provider": provider,
        "embed_provider": config.EMBED_PROVIDER,
        "providers": providers,
        "active_embedder": sig,
        "foreign_chunks": foreign,
        "offline_fallback": True,
    }

# switch(provider: str, ip: str) -> dict切换大模型通道
def switch(provider: str, ip: str) -> dict:
    """切换对话通道（local / deepseek / qwen / cloud）。"""
    if provider not in config.PROVIDERS:
        raise ServiceError(400, f"未知通道：{provider}")
    with get_db() as conn:
        kv_set(conn, "provider", provider)
    audit(ip, "provider_switch", config.PROVIDERS[provider]["name"])
    return payload()


async def test(provider: str, ip: str) -> dict:
    result = await llm.test_provider(provider)
    audit(ip, "provider_test", f"{provider} ok={result.get('ok')}")
    return result


def stats() -> dict:
    with get_db() as conn:
        docs = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
        chunks = conn.execute("SELECT COUNT(*) AS c FROM chunks").fetchone()["c"]
    return {"documents": docs, "chunks": chunks}
