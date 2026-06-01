from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.dependencies import get_repository
from app.api.schemas import AnalyzeFileRequest, CreateAnalysisRunRequest
from app.bill_analysis.persistence import MysqlRepository
from app.services.analysis_flow import SchemaConfirmationRequired, run_analysis_path
from app.services.upload_service import store_uploaded_bill


router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/admin/init-db")
def init_db(repository: MysqlRepository = Depends(get_repository)) -> dict[str, str]:
    repository.init_schema()
    return {"status": "initialized"}


@router.post("/files/upload")
def upload_file(file: UploadFile = File(...), repository: MysqlRepository = Depends(get_repository)) -> dict:
    return store_uploaded_bill(
        original_filename=file.filename,
        content_type=file.content_type,
        contents=file.file.read(),
        repository=repository,
    )


@router.post("/analysis/runs")
def create_analysis_run(
    request: CreateAnalysisRunRequest,
    repository: MysqlRepository = Depends(get_repository),
) -> dict:
    bill_file = repository.get_bill_file(request.file_id)
    if not bill_file:
        raise HTTPException(status_code=404, detail={"message": "file_id does not exist"})

    path = Path(bill_file["storage_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail={"message": "stored bill file does not exist"})

    run_id = repository.create_analysis_run(
        file_id=request.file_id,
        dataset_id=request.dataset_id,
        status="running",
        amount_field=request.amount_field,
    )

    try:
        result = run_analysis_path(
            path=path,
            amount_field=request.amount_field,
            run_id=run_id,
            source_file_id=path.name,
            repository=repository,
            file_id=request.file_id,
            dataset_id=request.dataset_id,
        )
        repository.finish_analysis_run(
            run_id=run_id,
            status="completed",
            total_amount=result["summary"]["total_amount"],
            report_context=result["report_context"],
        )
        return result
    except SchemaConfirmationRequired as exc:
        repository.finish_analysis_run(run_id=run_id, status="failed", error_message=exc.detail["message"])
        raise HTTPException(status_code=409, detail=exc.detail) from exc
    except HTTPException:
        repository.finish_analysis_run(run_id=run_id, status="failed", error_message="analysis failed")
        raise
    except Exception as exc:
        repository.finish_analysis_run(run_id=run_id, status="failed", error_message=str(exc))
        raise


@router.post("/analysis/file")
def analyze_file(request: AnalyzeFileRequest) -> dict:
    path = Path(request.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail={"message": "file_path does not exist"})

    try:
        return run_analysis_path(
            path=path,
            amount_field=request.amount_field,
            run_id=request.run_id or f"run_{uuid4().hex}",
            source_file_id=path.name,
        )
    except SchemaConfirmationRequired as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from exc
