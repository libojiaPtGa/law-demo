"""认证路由：登录 / 当前用户。"""
from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..deps import client_ip, current_user
from ..schemas import LoginIn
from ..services import auth_service

router = APIRouter(tags=["auth"])


@router.post("/auth/login")
def login(body: LoginIn, request: Request):
    return ok(auth_service.login(body.username, body.password, client_ip(request)), "登录成功")


@router.get("/auth/me")
def me(user: str = Depends(current_user)):
    return ok({"username": user})
