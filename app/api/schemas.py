from __future__ import annotations

from pydantic import BaseModel, Field


class AnalyzeFileRequest(BaseModel):
    file_path: str = Field(..., description="Local CSV bill path for the MVP runner.")
    amount_field: str | None = Field(default=None, description="Confirmed amount column for this run.")
    run_id: str | None = None


class CreateAnalysisRunRequest(BaseModel):
    file_id: int
    dataset_id: int
    amount_field: str | None = Field(default=None, description="Confirmed amount column for this run.")
