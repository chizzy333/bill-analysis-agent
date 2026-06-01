from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from app.bill_analysis.analysis import parse_bill_file
from app.bill_analysis.persistence import MysqlRepository, compute_file_sha256


def store_uploaded_bill(
    original_filename: str | None,
    content_type: str | None,
    contents: bytes,
    repository: MysqlRepository,
) -> dict:
    storage_dir = Path(os.getenv("BILL_STORAGE_DIR", "storage/uploads"))
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_path = storage_dir / f"{uuid4().hex}_{Path(original_filename or 'bill.csv').name}"
    storage_path.write_bytes(contents)

    dataset = parse_bill_file(storage_path)
    file_hash = compute_file_sha256(storage_path)
    existing_file = repository.get_bill_file_by_hash(file_hash)
    if existing_file:
        existing_dataset = repository.get_latest_bill_dataset(existing_file["file_id"])
        storage_path.unlink(missing_ok=True)
        return {
            "file_id": existing_file["file_id"],
            "dataset_id": existing_dataset["dataset_id"] if existing_dataset else None,
            "original_filename": existing_file["original_filename"],
            "file_hash": file_hash,
            "row_count": existing_file["row_count"],
            "column_count": existing_file["column_count"],
            "status": existing_file["status"],
            "duplicate": True,
        }

    file_id = repository.create_bill_file(
        original_filename=original_filename or storage_path.name,
        storage_path=str(storage_path),
        file_hash=file_hash,
        file_size=len(contents),
        content_type=content_type,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        status="parsed",
    )
    dataset_id = repository.create_bill_dataset(
        file_id=file_id,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        columns=dataset.columns,
    )
    return {
        "file_id": file_id,
        "dataset_id": dataset_id,
        "original_filename": original_filename,
        "file_hash": file_hash,
        "row_count": dataset.row_count,
        "column_count": dataset.column_count,
        "status": "parsed",
        "duplicate": False,
    }
