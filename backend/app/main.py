"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # must run before app.config reads env vars

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import settings
from app.core.errors import RequestIDMiddleware, register_exception_handlers
from app.core.llm_gateway import close_llm_gateway
from app.middleware import AuthMiddleware, RateLimitMiddleware
from app.routes import admin, auth, chat, export, health, interviews_v1, knowledge_base, llm_config, profiles, resume, resume_v1, templates


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: data dir + SQLite schema + legacy migration + model warmup + auth bootstrapping
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    import asyncio

    from app.services import embedding_service, kb_store
    from app.services import auth as auth_service
    from app.services import auth_store
    from app.services import profile_store, runtime_config_store, template_market_store, usage_store
    from app.services.kb_store import init_db, migrate_from_json

    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, init_db)
    await loop.run_in_executor(None, migrate_from_json)
    await loop.run_in_executor(None, auth_store.init_db)
    await loop.run_in_executor(None, auth_service.bootstrap_admin)
    await loop.run_in_executor(None, auth_store.purge_expired_tokens)
    await loop.run_in_executor(None, profile_store.init_db)
    await loop.run_in_executor(None, runtime_config_store.init_db)
    await loop.run_in_executor(None, runtime_config_store.load_and_apply)
    await loop.run_in_executor(None, usage_store.init_db)
    await loop.run_in_executor(None, template_market_store.init_db)
    embedding_service.warmup_async()

    yield

    from app.services.llm_client import close_client

    await close_llm_gateway()
    await close_client()


app = FastAPI(
    title="AI Resume Backend",
    description="基于大模型的学生个人简历撰写智能体 —— Python FastAPI 后端",
    version="2.0.0",
    lifespan=lifespan,
)

# add_middleware: last added = outermost = runs first on the request path.
# 期望顺序:CORS(最外) → Auth(解析用户) → RateLimit(按用户键控) → 路由
app.add_middleware(RateLimitMiddleware)
app.add_middleware(AuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestIDMiddleware)
register_exception_handlers(app)

app.include_router(interviews_v1.router, prefix="/api")
app.include_router(health.router, prefix="/api", tags=["Health"])
app.include_router(auth.router, prefix="/api", tags=["Auth"])
app.include_router(templates.router, prefix="/api", tags=["Templates"])
app.include_router(knowledge_base.router, prefix="/api", tags=["Knowledge Base"])
app.include_router(resume_v1.router, prefix="/api")
app.include_router(resume.router, prefix="/api", tags=["Resume Generation"])
app.include_router(export.router, prefix="/api", tags=["Export"])
app.include_router(chat.router, prefix="/api", tags=["Chat Proxy"])
app.include_router(profiles.router, prefix="/api", tags=["Resume Profiles"])
app.include_router(llm_config.router, prefix="/api", tags=["LLM Config"])
app.include_router(admin.router, prefix="/api", tags=["Admin"])


@app.get("/", include_in_schema=False)
async def root():
    static = settings.resolved_static_dir
    if static is not None:
        return FileResponse(static / "index.html")
    return {"message": "AI Resume Backend is running", "docs": "/docs"}


# ---------------------------------------------------------------------------
# 前端静态托管(SPA):发行包/单机部署时由后端直接服务前端产物,
# 单端口 8000 即可,无需 nginx/Node。/api 与 /docs 等具体路由优先匹配;
# 未知路径回退 index.html(history 路由刷新不 404)。
# ---------------------------------------------------------------------------
@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str):
    static = settings.resolved_static_dir
    if static is None:
        raise HTTPException(status_code=404, detail="前端静态资源未部署(未找到 index.html)")

    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not Found")

    static_root = static.resolve()
    if full_path.startswith(('/', '\\')) or '..' in Path(full_path).parts:
        raise HTTPException(status_code=404, detail='Not Found')
    candidate = (static_root / full_path).resolve()
    if candidate.is_file() and candidate.is_relative_to(static_root):
        return FileResponse(candidate)

    # 带扩展名的路径视为静态资源请求,缺失时 404,不回退 index.html
    if "." in full_path.rsplit("/", 1)[-1]:
        raise HTTPException(status_code=404, detail="Not Found")

    index = static / "index.html"
    return FileResponse(index)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
