from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app, get_repository


FIXTURE = Path(__file__).parent / "fixtures" / "huawei_sample.csv"


class FakeRepository:
    def __init__(self):
        self.files = {}
        self.datasets = {}
        self.runs = {}
        self.traces = []
        self.bill_records = []
        self.anomaly_items = []
        self.next_file_id = 1
        self.next_dataset_id = 1

    def create_bill_file(self, **kwargs):
        file_id = self.next_file_id
        self.next_file_id += 1
        self.files[file_id] = {"file_id": file_id, **kwargs}
        return file_id

    def create_bill_dataset(self, **kwargs):
        dataset_id = self.next_dataset_id
        self.next_dataset_id += 1
        self.datasets[dataset_id] = {"dataset_id": dataset_id, **kwargs}
        return dataset_id

    def get_bill_file(self, file_id):
        return self.files.get(file_id)

    def get_bill_file_by_hash(self, file_hash):
        for record in self.files.values():
            if record["file_hash"] == file_hash:
                return record
        return None

    def get_latest_bill_dataset(self, file_id):
        matches = [record for record in self.datasets.values() if record["file_id"] == file_id]
        return matches[-1] if matches else None

    def create_analysis_run(self, **kwargs):
        run_id = "run_fake_1"
        self.runs[run_id] = {"run_id": run_id, **kwargs}
        return run_id

    def finish_analysis_run(self, **kwargs):
        self.runs[kwargs["run_id"]].update(kwargs)

    def append_trace(self, **kwargs):
        self.traces.append(kwargs)

    def insert_bill_records(self, **kwargs):
        self.bill_records.extend(kwargs["records"])

    def insert_anomaly_items(self, **kwargs):
        self.anomaly_items.extend(kwargs["anomalies"])


def test_upload_file_persists_file_and_dataset_metadata():
    repo = FakeRepository()
    app.dependency_overrides[get_repository] = lambda: repo
    client = TestClient(app)

    with FIXTURE.open("rb") as handle:
        response = client.post("/files/upload", files={"file": ("huawei_sample.csv", handle, "text/csv")})

    app.dependency_overrides.clear()
    assert response.status_code == 200
    payload = response.json()
    assert payload["file_id"] == 1
    assert payload["dataset_id"] == 1
    assert payload["row_count"] == 4
    assert repo.files[1]["file_hash"]
    assert repo.datasets[1]["columns"][0] == "账期"


def test_upload_file_is_idempotent_for_same_file_hash():
    repo = FakeRepository()
    app.dependency_overrides[get_repository] = lambda: repo
    client = TestClient(app)

    with FIXTURE.open("rb") as handle:
        first = client.post("/files/upload", files={"file": ("huawei_sample.csv", handle, "text/csv")})
    with FIXTURE.open("rb") as handle:
        second = client.post("/files/upload", files={"file": ("huawei_sample.csv", handle, "text/csv")})

    app.dependency_overrides.clear()
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["file_id"] == first.json()["file_id"]
    assert second.json()["dataset_id"] == first.json()["dataset_id"]
    assert second.json()["duplicate"] is True
    assert len(repo.files) == 1


def test_create_analysis_run_from_uploaded_file_persists_trace_and_result_summary():
    repo = FakeRepository()
    app.dependency_overrides[get_repository] = lambda: repo
    client = TestClient(app)

    with FIXTURE.open("rb") as handle:
        upload = client.post("/files/upload", files={"file": ("huawei_sample.csv", handle, "text/csv")}).json()
    response = client.post(
        "/analysis/runs",
        json={"file_id": upload["file_id"], "dataset_id": upload["dataset_id"], "amount_field": "应付金额(¥)"},
    )

    app.dependency_overrides.clear()
    assert response.status_code == 200
    payload = response.json()
    assert payload["run_id"] == "run_fake_1"
    assert payload["summary"]["total_amount"] == "185.01"
    assert repo.runs["run_fake_1"]["status"] == "completed"
    assert len(repo.bill_records) == 4
    assert {item.anomaly_type for item in repo.anomaly_items} >= {"missing_tags", "missing_owner"}
    assert [trace["node_name"] for trace in repo.traces] == [
        "parse_table",
        "infer_schema",
        "normalize_records",
        "persist_bill_records",
        "aggregate_cost",
        "detect_anomalies",
        "persist_anomaly_items",
        "build_report_context",
    ]
