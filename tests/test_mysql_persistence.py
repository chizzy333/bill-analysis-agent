from pathlib import Path

from app.bill_analysis.analysis import detect_anomalies, infer_schema_candidates, normalize_records, parse_bill_file
from app.bill_analysis.persistence import MysqlRepository, compute_file_sha256, load_mysql_schema


FIXTURE = Path(__file__).parent / "fixtures" / "huawei_sample.csv"


class FakeCursor:
    def __init__(self):
        self.statements = []
        self.params = []
        self.lastrowid = 0
        self.fetchone_result = None

    def execute(self, statement, params=None):
        self.statements.append(" ".join(statement.split()))
        self.params.append(params)
        self.lastrowid += 1

    def executemany(self, statement, params=None):
        self.statements.append(" ".join(statement.split()))
        self.params.append(params)
        self.lastrowid += len(params or [])

    def fetchone(self):
        return self.fetchone_result

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False


class FakeConnection:
    def __init__(self):
        self.cursor_obj = FakeCursor()
        self.commits = 0

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.commits += 1


def test_mysql_schema_contains_mvp_tables():
    schema = load_mysql_schema()

    for table in ["bill_file", "bill_dataset", "analysis_run", "agent_trace", "bill_record", "anomaly_item"]:
        assert f"CREATE TABLE IF NOT EXISTS {table}" in schema


def test_compute_file_sha256_is_stable_for_upload_deduplication():
    first = compute_file_sha256(FIXTURE)
    second = compute_file_sha256(FIXTURE)

    assert first == second
    assert len(first) == 64


def test_mysql_repository_inserts_file_dataset_run_and_trace_records():
    connection = FakeConnection()
    repo = MysqlRepository(lambda: connection)

    file_id = repo.create_bill_file(
        original_filename="huawei_sample.csv",
        storage_path="/tmp/huawei_sample.csv",
        file_hash="abc123",
        file_size=1234,
        content_type="text/csv",
        row_count=4,
        column_count=43,
        status="parsed",
    )
    dataset_id = repo.create_bill_dataset(file_id=file_id, row_count=4, column_count=43, columns=["账期", "应付金额(¥)"])
    run_id = repo.create_analysis_run(file_id=file_id, dataset_id=dataset_id, status="running")
    repo.append_trace(
        run_id=run_id,
        node_name="parse_table",
        status="success",
        input_summary={"file_id": file_id},
        output_summary={"row_count": 4},
        elapsed_ms=12,
    )

    statements = "\n".join(connection.cursor_obj.statements)
    assert "INSERT INTO bill_file" in statements
    assert "INSERT INTO bill_dataset" in statements
    assert "INSERT INTO analysis_run" in statements
    assert "INSERT INTO agent_trace" in statements
    assert connection.commits == 4


def test_mysql_repository_can_find_existing_file_and_latest_dataset_for_deduplication():
    connection = FakeConnection()
    repo = MysqlRepository(lambda: connection)
    connection.cursor_obj.fetchone_result = {"file_id": 9, "file_hash": "abc123"}

    found_file = repo.get_bill_file_by_hash("abc123")
    latest_dataset = repo.get_latest_bill_dataset(file_id=9)

    statements = "\n".join(connection.cursor_obj.statements)
    assert found_file["file_id"] == 9
    assert latest_dataset["file_id"] == 9
    assert "FROM bill_file" in statements
    assert "FROM bill_dataset" in statements


def test_mysql_repository_inserts_standardized_bill_records_and_anomaly_items():
    dataset = parse_bill_file(FIXTURE)
    candidates = infer_schema_candidates(dataset)
    confirmed = {key: value.source_column for key, value in candidates.items() if value.source_column}
    confirmed["actual_amount"] = "应付金额(¥)"
    records = normalize_records(dataset, confirmed, source_file_id="fixture")
    anomalies = detect_anomalies(records)
    connection = FakeConnection()
    repo = MysqlRepository(lambda: connection)

    repo.insert_bill_records(dataset_id=7, file_id=3, records=records)
    repo.insert_anomaly_items(run_id="run_test", anomalies=anomalies)

    statements = "\n".join(connection.cursor_obj.statements)
    assert "INSERT INTO bill_record" in statements
    assert "INSERT INTO anomaly_item" in statements
    assert connection.cursor_obj.params[0][0][0] == 7
    assert connection.cursor_obj.params[1][0][0] == "run_test"
