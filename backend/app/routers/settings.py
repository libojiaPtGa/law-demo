"""模型设置路由：读取 / 切换 / 连通性测试。"""
from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..deps import client_ip, current_user
from ..schemas import ProviderIn
from ..services import settings_service

router = APIRouter(tags=["settings"])


@router.get("/settings")
def get_settings(user: str = Depends(current_user)):
    return ok(settings_service.payload())


@router.put("/settings")
def put_settings(body: ProviderIn, request: Request, user: str = Depends(current_user)):
    return ok(settings_service.switch(body.provider, client_ip(request)), "已切换模型通道")


@router.post("/settings/test")
async def test_settings(body: ProviderIn, request: Request, user: str = Depends(current_user)):
    return ok(await settings_service.test(body.provider, client_ip(request)))
