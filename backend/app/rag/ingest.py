"""内容提取：文本 / PDF / 图片(可选 OCR) / 音频(可选转写)，全部优雅降级。"""
import asyncio
from pathlib import Path

import httpx

from ..core import config


def _read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_pdf(path: Path):
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages):
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    text = "\n\n".join(p.strip() for p in pages if p.strip())
    warnings = []
    if not text.strip():
        warnings.append("PDF 未提取到文字（可能是扫描件），已存档；如需入库请安装 OCR 后重新上传或粘贴文字版。")
    return text, warnings


def _extract_image(path: Path):
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return "", ["未安装 OCR 组件（pytesseract / Pillow），图片已存档但未提取文字。"]
    try:
        img = Image.open(path)
        text = pytesseract.image_to_string(img, lang="chi_sim+eng")
    except Exception as exc:
        return "", [f"OCR 不可用（{type(exc).__name__}，需安装 Tesseract-OCR 及 chi_sim 语言包），图片已存档。"]
    if not text.strip():
        return "", ["OCR 未识别出文字，图片已存档。"]
    return text, []


async def _cloud_asr(path: Path):
    async with httpx.AsyncClient(timeout=config.HTTP_TIMEOUT) as client:
        with open(path, "rb") as f:
            resp = await client.post(
                f"{config.CLOUD_BASE_URL}/audio/transcriptions",
                headers={"Authorization": f"Bearer {config.CLOUD_API_KEY}"},
                files={"file": (path.name, f, "application/octet-stream")},
                data={"model": config.CLOUD_ASR_MODEL},
            )
        resp.raise_for_status()
        return resp.json().get("text", "")


def _local_whisper(path: Path):
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(path), language="zh")
    return "".join(seg.text for seg in segments)


async def extract(kind: str, path: Path):
    """返回 (提取文本, 警告列表)。任何组件缺失都不阻断上传。"""
    if kind == "text":
        return _read_text_file(path)[: config.MAX_TEXT_CHARS], []
    if kind == "pdf":
        try:
            text, warnings = await asyncio.to_thread(_extract_pdf, path)
            return text[: config.MAX_TEXT_CHARS], warnings
        except Exception as exc:
            return "", [f"PDF 解析失败（{type(exc).__name__}: {exc}），文件已存档。"[:200]]
    if kind == "image":
        text, warnings = await asyncio.to_thread(_extract_image, path)
        return text[: config.MAX_TEXT_CHARS], warnings
    if kind == "audio":
        if config.CLOUD_ASR_MODEL and config.CLOUD_API_KEY:
            try:
                text = await _cloud_asr(path)
                if text.strip():
                    return text[: config.MAX_TEXT_CHARS], []
                return "", ["云端转写返回空文本，音频已存档。"]
            except Exception as exc:
                return "", [f"云端转写失败（{type(exc).__name__}），音频已存档。"[:200]]
        try:
            text = await asyncio.to_thread(_local_whisper, path)
            if text.strip():
                return text[: config.MAX_TEXT_CHARS], []
        except ImportError:
            pass
        except Exception as exc:
            return "", [f"本地转写失败（{type(exc).__name__}），音频已存档。"[:200]]
        return "", ["未配置语音转写（.env 的 CLOUD_ASR_MODEL 或安装 faster-whisper），音频已存档但未提取文字。"]
    return "", [f"未知类型 {kind}"]
