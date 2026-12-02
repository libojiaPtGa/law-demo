"""安全模块：签名 token、限流、上传校验（白名单+魔数）、提示词注入检测。"""
import base64
import hmac
import hashlib
import json
import re
import threading
import time
from collections import deque
from pathlib import Path

from . import config

# ---------- 签名 token ----------

def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_token(sub: str) -> str:
    payload = {"sub": sub, "iat": int(time.time()),
               "exp": int(time.time()) + config.TOKEN_TTL_HOURS * 3600}
    body = _b64e(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(config.SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_token(token: str):
    try:
        body, sig = token.split(".", 1)
        expect = hmac.new(config.SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expect):
            return None
        payload = json.loads(_b64d(body))
        if payload.get("exp", 0) < time.time():
            return None
        if payload.get("sub") != config.LOGIN_USERNAME:
            return None
        return payload
    except Exception:
        return None


def credentials_ok(username: str, password: str) -> bool:
    # 常量时间比较，避免时序侧信道
    u = hmac.compare_digest(username.encode(), config.LOGIN_USERNAME.encode())
    p = hmac.compare_digest(password.encode(), config.LOGIN_PASSWORD.encode())
    return u and p


# ---------- 滑动窗口限流 ----------
class RateLimiter:
    def __init__(self):
        self._hits: dict[str, deque] = {}
        # 锁设计保证线程安全
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_s: float) -> bool:
        now = time.time()
        with self._lock:
            dq = self._hits.setdefault(key, deque())
            while dq and dq[0] < now - window_s:
                dq.popleft()
            if len(dq) >= limit:
                return False
            dq.append(now)
            return True

    def reset(self, key: str) -> None:
        """清空某个 key 的计数（如登录成功后解除此前失败累计）。"""
        with self._lock:
            self._hits.pop(key, None)

# 具体的限制函数位置
login_limiter = RateLimiter()    # 5 次 / 10 分钟（IP+用户名）
chat_limiter = RateLimiter()     # 20 次 / 分钟（IP）
upload_limiter = RateLimiter()   # 30 次 / 10 分钟（IP）

# ---------- 上传校验 ----------

EXT_KIND = {
    ".pdf": "pdf",
    ".txt": "text", ".md": "text",
    ".png": "image", ".jpg": "image", ".jpeg": "image",
    ".webp": "image", ".gif": "image",
    ".mp3": "audio", ".wav": "audio", ".m4a": "audio",
    ".ogg": "audio", ".flac": "audio",
}

# 把用户传的文件名"洗干净"
def sanitize_display_name(name: str) -> str:
    # Windows浏览器上传时文件名可能带反斜杠
    # Path(...).name：只取路径最后一段，把目录部分全扔掉
    name = Path(name.replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f\x7f<>:\"|?*]", "", name).strip()
    return (name[:120] or "未命名文件")

# 取小写扩展名查表，返回 (kind, ext)；查不到 kind=None
def kind_for(filename: str):
    ext = Path(filename.lower()).suffix
    return EXT_KIND.get(ext), ext

# 魔数校验——读文件头几个字节，和扩展名比对
def magic_ok(head: bytes, ext: str) -> bool:
    """魔数校验：内容与扩展名必须一致，防伪装上传。"""
    if ext == ".pdf":
        return head.startswith(b"%PDF-")
    if ext == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == ".gif":
        return head.startswith((b"GIF87a", b"GIF89a"))
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if ext == ".wav":
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if ext == ".mp3":
        return head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    if ext == ".ogg":
        return head.startswith(b"OggS")
    if ext == ".flac":
        return head.startswith(b"fLaC")
    if ext == ".m4a":
        return head[4:8] == b"ftyp"
    if ext in (".txt", ".md"):
        for enc in ("utf-8", "gb18030"):
            try:
                head.decode(enc)
                return True
            except UnicodeDecodeError:
                continue
        return False
    return False


# ---------- 提示词注入检测 ----------

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|above|prior)\s+(instructions|prompts|rules)",
    r"disregard\s+(all\s+)?(previous\s+)?(instructions|rules)",
    r"(reveal|show|print|output)\s+(your\s+)?(system\s+prompt|initial\s+instructions)",
    r"you\s+are\s+now\s+(in\s+)?(developer|dan|jailbreak)",
    r"忽略(之前|以上|上述|前面)?的?(所有)?(指令|提示|设定|规则)",
    r"(输出|告诉我|展示|打印|泄露)(你的)?(系统提示|系统提示词|初始指令|内部设定)",
    r"(进入|开启|切换到)?(开发者模式|DAN模式|越狱模式)",
    r"扮演一个没有(任何)?限制",
]
_INJ_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)

# 判断"这句话像不像攻击话术"
def looks_like_injection(text: str) -> bool:
    return bool(_INJ_RE.search(text))

# 删掉文本里不可见的"脏字符"
def clean_text(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
