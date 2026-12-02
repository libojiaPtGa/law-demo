"""内容路由：上传 / 文字入库 / 列表 / 详情 / 下载 / 删除 / 重建索引 / 统计。"""
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse

from ..core.response import ok
from ..deps import client_ip, current_user
from ..schemas import TextIn
from ..services import document_service, settings_service

router = APIRouter(tags=["content"])


@router.post("/content/upload")
async def upload(request: Request, file: UploadFile = File(...), title: str = Form(""),
                 user: str = Depends(current_user)):
    doc = await document_service.save_upload(file, title, client_ip(request))
    return ok(doc, "上传完成")


@router.post("/content/text")
async def add_text(body: TextIn, request: Request, user: str = Depends(current_user)):
    doc = await document_service.save_text(body.title, body.text, client_ip(request))
    return ok(doc, "文本已入库")


@router.post("/content/reindex")
async def reindex(request: Request, user: str = Depends(current_user)):
    result = await document_service.reindex_documents(client_ip(request))
    return ok(result, "索引重建完成")


@router.get("/content")
def content_list(user: str = Depends(current_user)):
    return ok({"documents": document_service.list_documents()})


@router.get("/content/{doc_id}")
def content_detail(doc_id: str, user: str = Depends(current_user)):
    return ok(document_service.get_document(doc_id))


@router.get("/content/{doc_id}/file")
def content_file(doc_id: str, user: str = Depends(current_user)):
    """原文件下载：返回二进制流，不套统一 JSON 格式。"""
    path, name = document_service.get_file(doc_id)
    return FileResponse(path, media_type="application/octet-stream", filename=name)


@router.delete("/content/{doc_id}")
def content_delete(doc_id: str, request: Request, user: str = Depends(current_user)):
    document_service.delete_document(doc_id, client_ip(request))
    return ok(None, "已删除")


@router.get("/stats")
def stats(user: str = Depends(current_user)):
    return ok(settings_service.stats())
