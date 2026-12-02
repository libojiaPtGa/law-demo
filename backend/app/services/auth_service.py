"""认证服务：登录限流、凭据校验、签发 token、审计日志。"""
from ..core import config, security
from ..core.db import audit
from .errors import ServiceError


def login(username: str, password: str, ip: str) -> dict:
    """登录：限制（5 次 / 10 分钟）成功即清零。"""
    key = f"{ip}:{username}"
    if not security.credentials_ok(username, password):
        if not security.login_limiter.allow(key, 5, 600):
            audit(ip, "login_locked", f"用户 {username} 尝试过于频繁", "warn")
            raise ServiceError(429, "尝试次数过多，请 10 分钟后再试")
        audit(ip, "login_fail", f"用户 {username}", "warn")
        raise ServiceError(401, "用户名或密码错误")
    security.login_limiter.reset(key)
    audit(ip, "login_ok", f"用户 {username}")
    return {"token": security.make_token(username),
            "expires_in": config.TOKEN_TTL_HOURS * 3600, "username": username}
