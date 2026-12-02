"""统一响应格式（全站接口共用）。

成功：
    {"code": 0, "message": "ok", "data": <业务数据>}

失败：
    {"code": <业务码>, "message": "<中文原因>", "data": null}

约定：
- HTTP 状态码保留语义（401/404/413/429/500…），前端可据 status 做统一处理；
- 业务码给前端做细分（例如 40100 未登录、41300 文件过大、42900 频率限制）；
- 二进制下载（/content/{id}/file）返回文件流，不套本格式。
"""
from typing import Any, Optional

STATUS_TO_CODE = {
    400: 40000,  # 参数错误
    401: 40100,  # 未登录 / 登录失效
    403: 40300,  # 无权限
    404: 40400,  # 资源不存在
    405: 40500,  # 方法不允许
    409: 40900,  # 状态冲突
    413: 41300,  # 文件过大
    415: 41500,  # 媒体类型不支持
    422: 42200,  # 参数校验失败
    429: 42900,  # 频率限制
    500: 50000,  # 服务器内部错误
    502: 50200,  # 上游服务异常
    503: 50300,  # 服务不可用
}

# 错误状态码码转业务码
def code_for_status(status: int) -> int:

    return STATUS_TO_CODE.get(status, status * 100)


def ok(data: Any = None, message: str = "ok") -> dict:
    """成功响应。"""
    return {"code": 0, "message": message, "data": data}


def fail(status: int, message: str, code: Optional[int] = None) -> dict:
    """失败响应。"""
    return {"code": code if code is not None else code_for_status(status),
            "message": message, "data": None}
