"""安全审计路由：最近事件列表。"""
from fastapi import APIRouter, Depends

from ..core.db import list_audit
from ..core.response import ok
from ..deps import current_user

router = APIRouter(tags=["security"])


@router.get("/security/events")
def security_events(user: str = Depends(current_user)):
    return ok({"events": list_audit(100)})
