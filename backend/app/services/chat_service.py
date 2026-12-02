# 问答服务：注入筛查 → 向量检索 → 法律领域守卫 → 大模型生成 → 离线兜底
from ..core import config, security
from ..core.db import audit, get_db
from ..rag import embedder, guard, llm, store
from .errors import ServiceError
from .settings_service import get_provider

INJECTION_ANSWER = ("检测到疑似提示词注入内容，本次提问已被安全机制拦截。"
                    "请正常提问法律问题。")

# 未检测到大模型时这么回答
def _fallback_answer(hits: list[dict]) -> str:
    """无可用大模型时，直接把最相关片段拼成回答，保证系统始终可用。"""
    if not hits:
        return ("当前未连接大模型，且知识库中未检索到相关片段。\n"
                "请先在「RAG 管理」上传资料，或配置模型连接后重试。")
    parts = ["（离线检索模式：未连接大模型，以下为知识库中最相关的原文片段）", ""]
    for i, h in enumerate(hits, 1):
        parts.append(f"[{i}]《{h['title']}》片段 {h['idx'] + 1}（相似度 {h['score']}）")
        parts.append(h["text"])
        parts.append("")
    parts.append("提示：配置云端 API 或启动本地 Ollama 后，可获得归纳式回答。")
    return "\n".join(parts)


async def answer(question: str, ip: str) -> dict:
    if not security.chat_limiter.allow(ip, 20, 60):
        raise ServiceError(429, "提问过于频繁，请稍后再试")

    question = security.clean_text(question).strip()
    if not question:
        raise ServiceError(400, "问题不能为空")
    if security.looks_like_injection(question):
        audit(ip, "chat_injection", question[:120], "warn")
        return {"answer": INJECTION_ANSWER, "guarded": True, "citations": [], "mode": "security"}

# 检索设置并生成向量和检索：返回值里的 qvecs[0] 是问题向量，sig 是当前嵌入模型的签名
    provider = get_provider()
    qvecs, sig, degraded, err = await embedder.embed_texts([question])
    hits = store.search(qvecs[0], sig)
    # 返回最相似的Top - K个切片列表hits，同时检查是否符合法律内容，不符合
    top_sim = hits[0]["score"] if hits else None
    allowed, reason = guard.classify(question, top_sim, offline=(sig == config.OFFLINE_SIG))
    if not allowed:
        audit(ip, "chat_refused", f"{question[:80]}（{reason}）", "warn")
        return {"answer": guard.REFUSAL_TEXT, "guarded": True, "citations": [], "mode": "guard"}

    with get_db() as conn:
        total_chunks = conn.execute("SELECT COUNT(*) c FROM chunks").fetchone()["c"]
    if total_chunks == 0:
        return {"answer": "知识库还是空的。请先到「RAG 管理」上传法律资料（PDF / 图片 / 文字 / 音频），再回来提问。",
                "guarded": False, "citations": [], "mode": "empty"}

    # 有片段但一条都检索不到：多半是索引由另一个嵌入模型建立，签名对不上
    if not hits:
        with get_db() as conn:
            foreign = conn.execute(
                "SELECT COUNT(*) c FROM chunks WHERE embedder != ?", (sig,)
            ).fetchone()["c"]
        if foreign:
            return {"answer": ("知识库中的片段是用另一个嵌入模型建立的索引，当前检索无法匹配。"
                               "请到「RAG 管理」点击「重建索引」，让片段与当前嵌入通道对齐后重试。"),
                    "guarded": False, "citations": [], "mode": "index_stale"}

    # 组装引用编号与Prompt上下文
    citations = [{**h, "n": i} for i, h in enumerate(hits, 1)]
    if hits:
        context = "\n\n".join(f"[{c['n']}]《{c['title']}》\n{c['text']}" for c in citations)
        user_msg = f"知识库片段：\n{context}\n\n用户问题：{question}\n请依据片段回答并标注引用编号。"
    else:
        user_msg = (f"知识库中未检索到相关片段。用户问题：{question}\n"
                    "请按规则 4 给出一般性法律常识并注明未找到直接依据。")

    answer_text, llm_err = await llm.chat(
        [{"role": "system", "content": llm.SYSTEM_PROMPT},
         {"role": "user", "content": user_msg}],
        provider)
    mode = provider
    if answer_text is None:
        answer_text = _fallback_answer(hits)
        mode = "offline"

    audit(ip, "chat_ok", f"{question[:80]}（{reason}；{mode}）")
    return {"answer": answer_text, "guarded": False, "citations": citations,
            "mode": mode, "llm_error": llm_err}
