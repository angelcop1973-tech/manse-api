"""만세력 REST API. 실행: MANSE_API_KEYS=... uvicorn app:app"""
import hmac
import os

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

import engine

app = FastAPI(title="Manse API", version="0.1.0")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(key: str | None = Security(api_key_header)) -> None:
    keys = [k.strip() for k in os.environ.get("MANSE_API_KEYS", "").split(",") if k.strip()]
    if not keys:
        raise HTTPException(503, "서버에 API 키가 설정되지 않았습니다")
    if not key or not any(hmac.compare_digest(key.encode(), k.encode()) for k in keys):
        raise HTTPException(401, "API 키가 없거나 올바르지 않습니다")


class ChartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    year: int = Field(ge=engine.MIN_YEAR, le=engine.MAX_YEAR)
    month: int = Field(ge=1, le=12)
    day: int = Field(ge=1, le=31)
    hour: int | None = Field(None, ge=0, le=23)
    minute: int = Field(0, ge=0, le=59)
    timezone: str = "Asia/Seoul"
    longitude: float = Field(engine.SEOUL_LONGITUDE, ge=-180, le=180)
    solar_time: bool = True
    zi_rule: str = Field("next_day", pattern="^(next_day|same_day)$")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chart", dependencies=[Depends(require_api_key)])
def chart(req: ChartRequest) -> dict:
    data = req.model_dump()
    data["timezone_name"] = data.pop("timezone")
    try:
        return engine.get_chart(**data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
