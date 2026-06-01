from __future__ import annotations

from fastapi import HTTPException

from app.bill_analysis.persistence import MysqlRepository


def get_repository() -> MysqlRepository:
    try:
        return MysqlRepository.from_env()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail={"message": str(exc)}) from exc
