from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable, Protocol
from uuid import uuid4


SCHEMA_PATH = Path(__file__).parents[2] / "db" / "schema.mysql.sql"


class Cursor(Protocol):
    lastrowid: int

    def execute(self, statement: str, params: Any = None) -> Any: ...

    def executemany(self, statement: str, params: Any = None) -> Any: ...

    def fetchone(self) -> Any: ...

    def __enter__(self) -> "Cursor": ...

    def __exit__(self, exc_type, exc, traceback) -> bool: ...


class Connection(Protocol):
    def cursor(self) -> Cursor: ...

    def commit(self) -> None: ...


def load_mysql_schema() -> str:
    return SCHEMA_PATH.read_text(encoding="utf-8")


def compute_file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def split_mysql_statements(schema: str) -> list[str]:
    return [statement.strip() for statement in schema.split(";") if statement.strip()]


class MysqlRepository:
    def __init__(self, connection_factory: Callable[[], Connection]):
        self._connection_factory = connection_factory

    @classmethod
    def from_env(cls) -> "MysqlRepository":
        try:
            import pymysql
        except ModuleNotFoundError as exc:
            raise RuntimeError("PyMySQL is required for MySQL persistence. Install project dependencies first.") from exc

        def connect():
            return pymysql.connect(
                host=os.getenv("BILL_DB_HOST", "127.0.0.1"),
                port=int(os.getenv("BILL_DB_PORT", "3306")),
                user=os.getenv("BILL_DB_USER", "root"),
                password=os.getenv("BILL_DB_PASSWORD", ""),
                database=os.getenv("BILL_DB_NAME", "bill_analysis_agent"),
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=False,
            )

        return cls(connect)

    def init_schema(self) -> None:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            for statement in split_mysql_statements(load_mysql_schema()):
                cursor.execute(statement)
        connection.commit()

    def create_bill_file(
        self,
        original_filename: str,
        storage_path: str,
        file_hash: str,
        file_size: int,
        content_type: str | None,
        row_count: int,
        column_count: int,
        status: str,
    ) -> int:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO bill_file (
                  original_filename, storage_path, file_hash, file_size,
                  content_type, row_count, column_count, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (original_filename, storage_path, file_hash, file_size, content_type, row_count, column_count, status),
            )
            file_id = int(cursor.lastrowid)
        connection.commit()
        return file_id

    def create_bill_dataset(self, file_id: int, row_count: int, column_count: int, columns: list[str]) -> int:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO bill_dataset (file_id, row_count, column_count, columns_json)
                VALUES (%s, %s, %s, CAST(%s AS JSON))
                """,
                (file_id, row_count, column_count, json.dumps(columns, ensure_ascii=False)),
            )
            dataset_id = int(cursor.lastrowid)
        connection.commit()
        return dataset_id

    def get_bill_file(self, file_id: int) -> dict[str, Any] | None:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT file_id, original_filename, storage_path, file_hash, file_size,
                       content_type, row_count, column_count, status
                FROM bill_file
                WHERE file_id = %s
                """,
                (file_id,),
            )
            return cursor.fetchone()

    def get_bill_file_by_hash(self, file_hash: str) -> dict[str, Any] | None:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT file_id, original_filename, storage_path, file_hash, file_size,
                       content_type, row_count, column_count, status
                FROM bill_file
                WHERE file_hash = %s
                """,
                (file_hash,),
            )
            return cursor.fetchone()

    def get_latest_bill_dataset(self, file_id: int) -> dict[str, Any] | None:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT dataset_id, file_id, row_count, column_count, columns_json
                FROM bill_dataset
                WHERE file_id = %s
                ORDER BY dataset_id DESC
                LIMIT 1
                """,
                (file_id,),
            )
            return cursor.fetchone()

    def create_analysis_run(self, file_id: int, dataset_id: int, status: str, amount_field: str | None = None) -> str:
        run_id = f"run_{uuid4().hex}"
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO analysis_run (run_id, file_id, dataset_id, status, amount_field)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (run_id, file_id, dataset_id, status, amount_field),
            )
        connection.commit()
        return run_id

    def finish_analysis_run(
        self,
        run_id: str,
        status: str,
        total_amount: str | None = None,
        report_context: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE analysis_run
                SET status = %s,
                    total_amount = %s,
                    report_context_json = CAST(%s AS JSON),
                    error_message = %s
                WHERE run_id = %s
                """,
                (
                    status,
                    total_amount,
                    json.dumps(report_context, ensure_ascii=False) if report_context is not None else None,
                    error_message,
                    run_id,
                ),
            )
        connection.commit()

    def append_trace(
        self,
        run_id: str,
        node_name: str,
        status: str,
        input_summary: dict[str, Any] | None = None,
        output_summary: dict[str, Any] | None = None,
        elapsed_ms: int | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO agent_trace (
                  run_id, node_name, status, input_summary_json, output_summary_json,
                  error_code, error_message, elapsed_ms
                ) VALUES (%s, %s, %s, CAST(%s AS JSON), CAST(%s AS JSON), %s, %s, %s)
                """,
                (
                    run_id,
                    node_name,
                    status,
                    json.dumps(input_summary or {}, ensure_ascii=False),
                    json.dumps(output_summary or {}, ensure_ascii=False),
                    error_code,
                    error_message,
                    elapsed_ms,
                ),
            )
        connection.commit()

    def insert_bill_records(self, dataset_id: int, file_id: int, records: list[Any]) -> int:
        if not records:
            return 0
        rows = [
            (
                dataset_id,
                file_id,
                record.billing_period,
                record.bill_date,
                record.business_group,
                record.resource_type,
                record.resource_name,
                record.resource_id,
                record.vendor,
                record.region,
                record.tags,
                record.owner,
                str(record.original_amount),
                str(record.discount_amount),
                str(record.payable_amount),
                str(record.actual_amount),
                record.raw_record_id,
                record.source_file_id,
                json.dumps(record.raw, ensure_ascii=False),
            )
            for record in records
        ]
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO bill_record (
                  dataset_id, file_id, billing_period, bill_date, business_group,
                  resource_type, resource_name, resource_id, vendor, region, tags,
                  owner, original_amount, discount_amount, payable_amount,
                  actual_amount, raw_record_id, source_file_id, raw_json
                ) VALUES (
                  %s, %s, %s, %s, %s,
                  %s, %s, %s, %s, %s, %s,
                  %s, %s, %s, %s,
                  %s, %s, %s, CAST(%s AS JSON)
                )
                """,
                rows,
            )
        connection.commit()
        return len(rows)

    def insert_anomaly_items(self, run_id: str, anomalies: list[Any]) -> int:
        if not anomalies:
            return 0
        rows = [
            (
                run_id,
                anomaly.anomaly_type,
                anomaly.severity,
                anomaly.business_group,
                anomaly.resource_type,
                anomaly.resource_id,
                str(anomaly.amount),
                anomaly.rule_id,
                json.dumps(anomaly.evidence, ensure_ascii=False),
                anomaly.suggested_action,
            )
            for anomaly in anomalies
        ]
        connection = self._connection_factory()
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO anomaly_item (
                  run_id, anomaly_type, severity, business_group, resource_type,
                  resource_id, amount, rule_id, evidence_json, suggested_action
                ) VALUES (
                  %s, %s, %s, %s, %s,
                  %s, %s, %s, CAST(%s AS JSON), %s
                )
                """,
                rows,
            )
        connection.commit()
        return len(rows)
