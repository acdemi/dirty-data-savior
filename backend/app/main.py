import asyncio
from contextlib import asynccontextmanager, suppress
import logging
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import get_settings
from app.services.storage import purge_expired


logger = logging.getLogger(__name__)


async def _purge_safely() -> None:
    try:
        await asyncio.to_thread(purge_expired)
    except Exception:
        logger.exception("清理过期临时文件失败")


async def _periodic_cleanup() -> None:
    while True:
        interval = get_settings().tmp_clean_interval_min
        if interval <= 0:
            return
        await asyncio.sleep(interval * 60)
        await _purge_safely()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await _purge_safely()
    cleanup_task = asyncio.create_task(_periodic_cleanup())
    app.state.tmp_cleanup_task = cleanup_task
    try:
        yield
    finally:
        cleanup_task.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup_task


def create_app() -> FastAPI:
    application = FastAPI(
        title="Dirty Data Savior API",
        description="脏数据一键救星 - 数据自动体检与清洗后端服务",
        version="0.1.0",
        lifespan=lifespan,
    )

    settings = get_settings()
    allow_all_origins = "*" in settings.cors_origins
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if allow_all_origins else list(settings.cors_origins),
        allow_credentials=not allow_all_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router, prefix="/api")
    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
