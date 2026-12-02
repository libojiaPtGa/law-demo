"""应用装配：初始化 → 中间件 → 统一错误映射 → 路由注册 → 静态前端。
启动：项目根目录 python run.py
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from .core import config
from .core.db import init_db
from .core.response import fail, ok
from .routers import auth, chat, content, security, settings
from .services.errors import ServiceError


def create_app() -> FastAPI:
    # 生命周期的钩子函数，在发起服务之前就直接加载数据库
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_db()
        yield

    app = FastAPI(title="律衡 · 法律知识库 RAG", lifespan=lifespan)

    # 只允许本机来源跨域（前端由本服务托管时同源，此项留给 Live Server 调试）
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"http://(127\.0\.0\.1|localhost)(:\d+)?",
        allow_methods=["*"],
        allow_headers=["*"],
    )


# 防止浏览器的安全问题，一个自动mime嗅探，一个防止嵌入，一个防止跳转时refer指出来自哪里（跳转时直接将你的url进去）
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response





# 统一报错格式业务处理错误，网络错误4xx，请求参数和路径不对的情况，以及一个兜底的请求错误
    @app.exception_handler(ServiceError)
    async def handle_service_error(_: Request, exc: ServiceError):
        """业务异常统一转成标准响应体。"""
        return JSONResponse(status_code=exc.status, content=fail(exc.status, exc.message, exc.code))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException):
        """HTTP 异常（404/405 等）同样套统一响应体。"""
        message = exc.detail if isinstance(exc.detail, str) else "请求失败"
        return JSONResponse(status_code=exc.status_code, content=fail(exc.status_code, message))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError):
        """参数校验失败：定位到具体字段并返回中文说明。"""
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        message = f"参数不合法：{loc or 'body'} {first.get('msg', '')}".strip()
        return JSONResponse(status_code=422, content=fail(422, message))

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception):
        """兜底：未捕获异常只回统一文案，细节写服务端日志，不外泄堆栈。"""
        print(f"[500] {type(exc).__name__}: {exc}")
        return JSONResponse(status_code=500, content=fail(500, "服务器内部错误，请稍后再试"))




# 联通测试
    @app.get("/api/health")
    def health():
        return ok({"ok": True, "service": "law-rag"})






# api总路由和静态挂载
    for module in (auth, content, chat, settings, security):
        app.include_router(module.router, prefix="/api")

    app.mount("/", StaticFiles(directory=str(config.FRONTEND_DIR), html=True), name="static")
    return app


app = create_app()
