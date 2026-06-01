from pathlib import Path

from scripts.run_flow import build_multipart_body, resolve_file_path


FIXTURE = Path(__file__).parent / "fixtures" / "huawei_sample.csv"


def test_build_multipart_body_contains_file_field_and_file_content():
    body = build_multipart_body("boundary-test", FIXTURE)

    assert b'Content-Disposition: form-data; name="file"; filename="huawei_sample.csv"' in body
    assert b"Content-Type: text/csv" in body
    assert b"\xe8\xb4\xa6\xe6\x9c\x9f" in body
    assert body.endswith(b"\r\n--boundary-test--\r\n")


def test_resolve_file_path_accepts_existing_file_argument():
    assert resolve_file_path(str(FIXTURE)) == FIXTURE.resolve()
