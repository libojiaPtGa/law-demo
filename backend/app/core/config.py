"""全局配置：路径、写死的登录凭据、模型通道参数。
所有可调项集中在这里，其他模块只读不写。
（load_dotenv 默认不覆盖已存在的环境变量）。
"""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent.parent       # backend/app
BASE_DIR = APP_DIR.parent                              # backend/
PROJECT_DIR = BASE_DIR.parent                          # law_project/
FRONTEND_DIR = PROJECT_DIR / "static"                  # 前端静态目录（index.html 所在）
# override=False（默认）：只补充进程环境变量里没有的键，已有环境变量优先
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "law_rag.db"
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# 签名密钥：首次启动生成并持久化，重启后 token 仍有效
_SECRET_FILE = DATA_DIR / ".secret"
if _SECRET_FILE.exists():
    SECRET_KEY = _SECRET_FILE.read_text(encoding="utf-8").strip()
else:
    SECRET_KEY = secrets.token_hex(32)
    _SECRET_FILE.write_text(SECRET_KEY, encoding="utf-8")

# ---- 登录----
LOGIN_USERNAME = "liptga"
LOGIN_PASSWORD = "123456"
TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", "12"))

# ---- 上传与检索 ----
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
MAX_TEXT_CHARS = 200_000          # 单文档提取文字上限
MAX_QUESTION_CHARS = 2000
CHUNK_SIZE = 500
CHUNK_OVERLAP = 80
TOP_K = 4
MIN_CHUNK_SIM = 0.20              # 检索片段最低相似度
LEGAL_SIM_THRESHOLD = 0.42        # 真实嵌入下，语义放行阈值
OFFLINE_SIM_THRESHOLD = 0.35      # 离线哈希嵌入下的放行阈值

# ---- 本地通道（Ollama）----
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5:7b")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")

# ---- DeepSeek（官方无 embeddings 接口，嵌入走独立通道 EMBED_PROVIDER）----
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
DEEPSEEK_CHAT_MODEL = os.getenv("DEEPSEEK_CHAT_MODEL", "deepseek-chat")

# ---- 千问 DashScope（OpenAI 兼容模式；QWEN_API_KEY / DASHSCOPE_API_KEY 均可）----
QWEN_API_KEY = (os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY") or "").strip()
QWEN_BASE_URL = os.getenv(
    "QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1").rstrip("/")
QWEN_CHAT_MODEL = os.getenv("QWEN_CHAT_MODEL", "qwen-plus")
QWEN_EMBED_MODEL = os.getenv("QWEN_EMBED_MODEL", "text-embedding-v3")

# ---- 通用 OpenAI 兼容（自定义，如硅基流动）----
CLOUD_BASE_URL = os.getenv("CLOUD_BASE_URL", "https://api.siliconflow.cn/v1").rstrip("/")
CLOUD_API_KEY = os.getenv("CLOUD_API_KEY", "").strip()
CLOUD_CHAT_MODEL = os.getenv("CLOUD_CHAT_MODEL", "deepseek-ai/DeepSeek-V3")
CLOUD_EMBED_MODEL = os.getenv("CLOUD_EMBED_MODEL", "BAAI/bge-m3")
CLOUD_ASR_MODEL = os.getenv("CLOUD_ASR_MODEL", "")

# 通道注册表：前端选项、切换校验、嵌入/对话共用同一份配置
PROVIDERS = {
    "local": {
        "name": "本地 Ollama", "kind": "ollama", "base_url": OLLAMA_BASE_URL,
        "api_key": "", "chat_model": OLLAMA_CHAT_MODEL, "embed_model": OLLAMA_EMBED_MODEL,
        "desc": "本机部署，数据不出本机",
    },
    "deepseek": {
        "name": "DeepSeek", "kind": "openai", "base_url": DEEPSEEK_BASE_URL,
        "api_key": DEEPSEEK_API_KEY, "chat_model": DEEPSEEK_CHAT_MODEL, "embed_model": "",
        "desc": "DeepSeek 官方 API（无嵌入接口，嵌入走 EMBED_PROVIDER）",
    },
    "qwen": {
        "name": "千问 · DashScope", "kind": "openai", "base_url": QWEN_BASE_URL,
        "api_key": QWEN_API_KEY, "chat_model": QWEN_CHAT_MODEL, "embed_model": QWEN_EMBED_MODEL,
        "desc": "阿里云百炼兼容接口，对话与嵌入都支持",
    },
    "cloud": {
        "name": "自定义 OpenAI 兼容", "kind": "openai", "base_url": CLOUD_BASE_URL,
        "api_key": CLOUD_API_KEY, "chat_model": CLOUD_CHAT_MODEL, "embed_model": CLOUD_EMBED_MODEL,
        "desc": "自填地址与模型，如硅基流动",
    },
}

DEFAULT_PROVIDER = os.getenv("MODEL_PROVIDER", "local")
if DEFAULT_PROVIDER not in PROVIDERS:
    DEFAULT_PROVIDER = "local"


def _default_embed_provider() -> str:
    """嵌入通道：显式 EMBED_PROVIDER 优先；否则沿用对话通道（有嵌入模型时）；
    再退到千问（有 key 时）；最后本地 Ollama。DeepSeek 无嵌入接口，不会被选中。"""
    explicit = os.getenv("EMBED_PROVIDER", "").strip()
    if explicit in PROVIDERS and PROVIDERS[explicit]["embed_model"]:
        return explicit
    if PROVIDERS[DEFAULT_PROVIDER]["embed_model"]:
        return DEFAULT_PROVIDER
    if QWEN_API_KEY and PROVIDERS["qwen"]["embed_model"]:
        return "qwen"
    return "local"


EMBED_PROVIDER = _default_embed_provider()

HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "90"))

# 单次 embeddings 请求的文本条数上限：千问 text-embedding-v3 限制 batch <= 10，
# 统一按批次切分（本地 Ollama 批量更大，但小批次同样可用）。
EMBED_BATCH = max(1, int(os.getenv("EMBED_BATCH", "10")))

OFFLINE_SIG = "offline:hash512"
OFFLINE_DIM = 512
