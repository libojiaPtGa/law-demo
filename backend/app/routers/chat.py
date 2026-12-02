"""问答路由。"""
from fastapi import APIRouter, Depends, Request

from ..core.response import ok
from ..deps import client_ip, current_user
from ..schemas import ChatIn
from ..services import chat_service

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(body: ChatIn, request: Request, user: str = Depends(current_user)):
    return ok(await chat_service.answer(body.question, client_ip(request)))
