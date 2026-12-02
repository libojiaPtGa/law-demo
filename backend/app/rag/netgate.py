"""网络闸门：短连接超时 + 短熔断。

模型通道（云端 / 本地 Ollama）不可达时，避免每次上传或提问都干等 TCP 超时：
首次连接失败后熔断 10 秒，期间直接走离线回退；连接成功立即解除。
注意：这里只对“真实连接失败”计熔断，自身抛出的“熔断中”不再续期。
"""
import time

import httpx

from ..core import config

_down_until: dict[str, float] = {}
COOLDOWN = 10.0


def timeout() -> httpx.Timeout:
    return httpx.Timeout(connect=6.0, read=config.HTTP_TIMEOUT, write=30.0, pool=5.0)


def check(base: str):
    """熔断期内直接抛错，由调用方降级。"""
    until = _down_until.get(base, 0.0)
    if time.time() < until:
        raise ConnectionError(f"通道 {base} 暂时不可用（约 {int(until - time.time())}s 后自动重试）")


def failed(base: str, exc: Exception):
    # 只把“连不上”视为通道故障；业务错误（400/401 等）由调用方自己处理
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        _down_until[base] = time.time() + COOLDOWN


def succeeded(base: str):
    _down_until.pop(base, None)
