from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import uuid
from pathlib import Path
from urllib import request
from urllib.error import HTTPError, URLError


DEFAULT_AMOUNT_FIELD = "应付金额(¥)"


def main() -> int:
    args = parse_args()
    file_path = resolve_file_path(args.file)
    base_url = args.base_url.rstrip("/")

    try:
        health = get_json(f"{base_url}/health")
        if health.get("status") != "ok":
            raise RuntimeError(f"health check returned unexpected payload: {health}")

        upload = upload_file(f"{base_url}/files/upload", file_path)
        dataset_id = upload.get("dataset_id")
        if dataset_id is None:
            raise RuntimeError(f"upload response did not include dataset_id: {upload}")

        run = post_json(
            f"{base_url}/analysis/runs",
            {
                "file_id": upload["file_id"],
                "dataset_id": dataset_id,
                "amount_field": args.amount_field,
            },
        )
    except (HTTPError, URLError, RuntimeError) as exc:
        print(f"flow failed: {format_error(exc)}", file=sys.stderr)
        return 1

    print_summary(upload, run)
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Upload a bill file and run the full analysis flow.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Bill analysis API base URL.")
    parser.add_argument("--file", help="Bill CSV file path. If omitted, the script prompts for one.")
    parser.add_argument("--amount-field", default=DEFAULT_AMOUNT_FIELD, help="Confirmed amount column for analysis.")
    return parser.parse_args()


def resolve_file_path(value: str | None) -> Path:
    raw_path = value or input("Bill file path: ").strip()
    path = Path(raw_path).expanduser().resolve()
    if not path.exists():
        raise RuntimeError(f"file does not exist: {path}")
    if not path.is_file():
        raise RuntimeError(f"path is not a file: {path}")
    return path


def get_json(url: str) -> dict:
    with request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def post_json(url: str, payload: dict) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with request.urlopen(req, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def upload_file(url: str, file_path: Path) -> dict:
    boundary = f"----bill-analysis-{uuid.uuid4().hex}"
    body = build_multipart_body(boundary, file_path)
    req = request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(body)),
        },
        method="POST",
    )
    with request.urlopen(req, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def build_multipart_body(boundary: str, file_path: Path) -> bytes:
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    header = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf-8")
    footer = f"\r\n--{boundary}--\r\n".encode("utf-8")
    return header + file_path.read_bytes() + footer


def print_summary(upload: dict, run: dict) -> None:
    summary = run.get("summary", {})
    print("Flow completed")
    print(f"  file_id: {upload.get('file_id')}")
    print(f"  dataset_id: {upload.get('dataset_id')}")
    print(f"  duplicate_upload: {upload.get('duplicate')}")
    print(f"  run_id: {run.get('run_id')}")
    print(f"  total_amount: {summary.get('total_amount')} {summary.get('currency')}")
    print(f"  record_count: {summary.get('record_count')}")
    print(f"  anomaly_count: {run.get('anomaly_count')}")


def format_error(exc: BaseException) -> str:
    if isinstance(exc, HTTPError):
        body = exc.read().decode("utf-8", errors="replace")
        return f"HTTP {exc.code}: {body}"
    return str(exc)


if __name__ == "__main__":
    raise SystemExit(main())
