"""路由依赖：客户端 IP 与登录校验（所有受保护接口复用）"""
from fastapi import Request
from .core import security
from .services.errors import ServiceError

# 判ip
def client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"

# 判签
def current_user(request: Request) -> str:
    """ Bearer token，校验签名与有效期失败抛 401 业务异常。"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise ServiceError(401, "未登录，请先登录")
    payload = security.verify_token(auth[7:])
    if not payload:
        raise ServiceError(401, "登录已过期，请重新登录")
    return payload["sub"]
