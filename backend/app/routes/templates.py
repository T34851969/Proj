"""Prompt templates + resume template market (public listing / usage + admin CRUD)."""

from __future__ import annotations

import asyncio
import threading
import time
from collections import OrderedDict
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.models.schemas import (
    PromptTemplate,
    ResumeTemplate,
    TemplateCreateRequest,
    TemplateUpdateRequest,
    TemplateUsageResponse,
)
from app.routes.admin import _require_admin
from app.services import template_market_store as store
from app.services import usage_store
from app.services.template_service import load_templates

router = APIRouter()


@router.get("/prompt-templates", response_model=list[PromptTemplate])
async def get_prompt_templates():
    return await load_templates()


# ---------------------------------------------------------------------------
# 模板市场:公开接口(匿名可访问,见 middleware 白名单)
# ---------------------------------------------------------------------------

CategoryParam = Optional[Literal["tech", "campus", "business", "creative"]]
LayoutParam = Optional[Literal["single-column", "two-column", "banner-header"]]


@router.get("/templates", response_model=list[ResumeTemplate])
async def list_resume_templates(
    category: CategoryParam = None,
    layout: LayoutParam = None,
    q: str = Query(default="", max_length=50),
    sort: Literal["default", "popular"] = "default",
):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        lambda: store.list_templates(category=category, layout=layout, q=q, sort=sort),
    )


class UsageGuard:
    """轻量防刷:同一调用方(用户或 IP)对同一模板在窗口期内只计一次,
    且每分钟累计计数次数有上限。单进程内存台账,重启即清零(计数本身是运营参考值)。"""

    DEDUP_SECONDS = 600.0
    PER_MINUTE = 20
    MAX_KEYS = 20_000

    _seen: "OrderedDict[tuple[str, str], float]" = OrderedDict()
    _minute: dict[str, list[float]] = {}
    _lock = threading.Lock()

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._seen.clear()
            cls._minute.clear()

    @classmethod
    def allow(cls, caller: str, template_id: str) -> bool:
        now = time.monotonic()
        with cls._lock:
            last = cls._seen.get((caller, template_id))
            if last is not None and now - last < cls.DEDUP_SECONDS:
                return False
            hits = [t for t in cls._minute.get(caller, []) if now - t < 60.0]
            if len(hits) >= cls.PER_MINUTE:
                cls._minute[caller] = hits
                return False
            hits.append(now)
            cls._minute[caller] = hits
            cls._seen[(caller, template_id)] = now
            cls._seen.move_to_end((caller, template_id))
            while len(cls._seen) > cls.MAX_KEYS:
                cls._seen.popitem(last=False)
            if len(cls._minute) > cls.MAX_KEYS:
                cls._minute = {k: v for k, v in cls._minute.items() if v and now - v[-1] < 60.0}
            return True


@router.post("/templates/{template_id}/use", response_model=TemplateUsageResponse)
async def record_template_use(template_id: str, request: Request):
    user = getattr(request.state, "user", None)
    caller = (
        f"user:{user['username']}"
        if user
        else f"ip:{request.client.host if request.client else 'unknown'}"
    )
    counted = UsageGuard.allow(caller, template_id)
    loop = asyncio.get_running_loop()
    value = await loop.run_in_executor(
        None, lambda: store.increment_usage(template_id, count=counted)
    )
    if value is None:
        raise HTTPException(status_code=404, detail="模板不存在或未上架")
    return TemplateUsageResponse(id=template_id, usageCount=value, counted=counted)


# ---------------------------------------------------------------------------
# 模板市场:运营管理接口(登录 + admin,不受 AUTH_MODE=optional 绕过)
# ---------------------------------------------------------------------------

def _admin(request: Request) -> dict:
    """依赖注入形式的鉴权:先于请求体校验执行,匿名者拿到 401 而不是 422。"""
    return _require_admin(request)


def _validation_error(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


@router.get("/admin/templates", response_model=list[ResumeTemplate])
async def admin_list_templates(admin: dict = Depends(_admin)):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None, lambda: store.list_templates(include_unpublished=True)
    )


@router.post("/admin/templates", response_model=ResumeTemplate, status_code=201)
async def admin_create_template(payload: TemplateCreateRequest, admin: dict = Depends(_admin)):
    loop = asyncio.get_running_loop()
    try:
        created = await loop.run_in_executor(None, store.create_template, payload.model_dump())
    except store.TemplateValidationError as exc:
        raise _validation_error(exc) from exc
    usage_store.record_event(admin, "template_create", f"{created['id']} {created['name']}")
    return created


@router.put("/admin/templates/{template_id}", response_model=ResumeTemplate)
async def admin_update_template(template_id: str, payload: TemplateUpdateRequest, admin: dict = Depends(_admin)):
    loop = asyncio.get_running_loop()
    changes = payload.model_dump(exclude_unset=True)
    try:
        updated = await loop.run_in_executor(None, store.update_template, template_id, changes)
    except store.TemplateNotFound as exc:
        raise HTTPException(status_code=404, detail="模板不存在") from exc
    except store.TemplateValidationError as exc:
        raise _validation_error(exc) from exc
    usage_store.record_event(
        admin, "template_update", f"{updated['id']} {updated['name']} → {updated['status']}"
    )
    return updated


@router.delete("/admin/templates/{template_id}")
async def admin_delete_template(template_id: str, admin: dict = Depends(_admin)):
    loop = asyncio.get_running_loop()
    try:
        removed = await loop.run_in_executor(None, store.delete_template, template_id)
    except store.TemplateNotFound as exc:
        raise HTTPException(status_code=404, detail="模板不存在") from exc
    except store.TemplateProtected as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    usage_store.record_event(admin, "template_delete", f"{removed['id']} {removed['name']}")
    return {"ok": True}
