from __future__ import annotations

from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter

from app.bill_analysis.analysis import (
    FieldCandidate,
    aggregate_cost,
    build_report_context,
    calculate_trend,
    detect_anomalies,
    infer_schema_candidates,
    normalize_records,
    parse_bill_file,
    validate_schema,
)
from app.bill_analysis.persistence import MysqlRepository


class SchemaConfirmationRequired(Exception):
    def __init__(self, detail: dict):
        self.detail = detail
        super().__init__(detail["message"])


def run_analysis_path(
    path: Path,
    amount_field: str | None,
    run_id: str,
    source_file_id: str,
    repository: MysqlRepository | None = None,
    file_id: int | None = None,
    dataset_id: int | None = None,
) -> dict:
    dataset = parse_bill_file(path)
    trace(repository, run_id, "parse_table", {"path": str(path)}, {"row_count": dataset.row_count, "column_count": dataset.column_count})

    candidates = infer_schema_candidates(dataset)
    trace(repository, run_id, "infer_schema", {"columns": dataset.columns}, {"candidate_fields": list(candidates)})

    if amount_field:
        candidates["actual_amount"] = replace(
            candidates["actual_amount"],
            source_column=amount_field,
            needs_confirmation=False,
            reason="用户已确认金额分析口径",
        )

    validation = validate_schema(candidates)
    if not validation.can_analyze:
        raise SchemaConfirmationRequired(
            {
                "message": "schema confirmation required",
                "validation": asdict(validation),
                "needs_confirmation": validation.needs_confirmation,
                "candidates": serialize_candidates(candidates),
            }
        )

    confirmed_fields = {key: value.source_column for key, value in candidates.items() if value.source_column}
    records = normalize_records(dataset, confirmed_fields, source_file_id=source_file_id)
    trace(repository, run_id, "normalize_records", {"dataset_rows": dataset.row_count}, {"record_count": len(records)})

    if repository and file_id is not None and dataset_id is not None:
        inserted_records = repository.insert_bill_records(dataset_id=dataset_id, file_id=file_id, records=records)
        trace(
            repository,
            run_id,
            "persist_bill_records",
            {"dataset_id": dataset_id, "file_id": file_id},
            {"inserted_records": inserted_records},
        )

    summary = aggregate_cost(records, dimensions=["business_group", "resource_type"])
    trace(repository, run_id, "aggregate_cost", {"dimensions": ["business_group", "resource_type"]}, {"total_amount": str(summary.total_amount)})

    trend = calculate_trend(records)
    anomalies = detect_anomalies(records)
    trace(repository, run_id, "detect_anomalies", {"ruleset_id": "ruleset_v1"}, {"anomaly_count": len(anomalies)})

    if repository:
        inserted_anomalies = repository.insert_anomaly_items(run_id=run_id, anomalies=anomalies)
        trace(
            repository,
            run_id,
            "persist_anomaly_items",
            {"run_id": run_id},
            {"inserted_anomalies": inserted_anomalies},
        )

    report_context = build_report_context(
        run_id=run_id,
        confirmed_fields=confirmed_fields,
        summary=summary,
        trend=trend,
        anomalies=anomalies,
    )
    trace(repository, run_id, "build_report_context", {"run_id": run_id}, {"source_manifest": report_context["source_manifest"]})

    return {
        "run_id": run_id,
        "dataset": {
            "row_count": dataset.row_count,
            "column_count": dataset.column_count,
            "columns": dataset.columns,
        },
        "validation": asdict(validation),
        "confirmed_fields": confirmed_fields,
        "summary": {
            "total_amount": str(summary.total_amount),
            "currency": summary.currency,
            "record_count": summary.record_count,
        },
        "trend": asdict(trend),
        "anomaly_count": len(anomalies),
        "report_context": report_context,
    }


def trace(
    repository: MysqlRepository | None,
    run_id: str,
    node_name: str,
    input_summary: dict,
    output_summary: dict,
) -> None:
    if not repository:
        return
    started = perf_counter()
    repository.append_trace(
        run_id=run_id,
        node_name=node_name,
        status="success",
        input_summary=input_summary,
        output_summary=output_summary,
        elapsed_ms=max(0, int((perf_counter() - started) * 1000)),
    )


def serialize_candidates(candidates: dict[str, FieldCandidate]) -> dict[str, dict]:
    return {key: asdict(candidate) for key, candidate in candidates.items()}
