"""服务层统一错误：设置service的错误返回，方便错误管理，让返回信息不在是一个单一的401，具体内容还需要猜测"""
from typing import Optional
# code_for_status()是为了设置更加详细的错误返回
from ..core.response import code_for_status


class ServiceError(Exception):
    """业务异常：status 为 HTTP 状态码，code 为业务码（不传则按状态码推导）。"""

    def __init__(self, status: int, message: str, code: Optional[int] = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code if code is not None else code_for_status(status)
