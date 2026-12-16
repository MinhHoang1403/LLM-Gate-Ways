"""Route thông tin chung.

GET /api/models   danh sách model và mức suy luận (lấy từ lõi Rust GET /models)
GET /api/health   kiểm tra api, Postgres và lõi Rust còn sống
"""

import httpx
from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.db import SessionDep
from app.schemas import HealthOut
from app.services import core_client

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/models")
async def models():
    try:
        return await core_client.get_models()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=core_client.CORE_UNREACHABLE) from e


@router.get("/health", response_model=HealthOut)
async def health(session: SessionDep):
    try:
        await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return HealthOut(api=True, db=db_ok, core=await core_client.is_alive())
