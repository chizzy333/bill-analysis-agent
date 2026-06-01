from decimal import Decimal
from pathlib import Path

import pytest

from app.bill_analysis.analysis import (
    aggregate_cost,
    build_report_context,
    calculate_trend,
    detect_anomalies,
    infer_schema_candidates,
    normalize_records,
    parse_bill_file,
    validate_schema,
)


FIXTURE = Path(__file__).parent / "fixtures" / "huawei_sample.csv"
REAL_BILL = Path(__file__).parents[1] / "instance_bill_detail_20260525143515_12743_6f8baeaf-f58d-4cd0-9681-50f0032143f3_0.csv"


def test_parse_bill_file_handles_huawei_csv_bom_dash_and_amount_columns():
    dataset = parse_bill_file(FIXTURE)

    assert dataset.row_count == 4
    assert dataset.column_count == 43
    assert dataset.columns[0] == "账期"
    assert dataset.rows[0]["资源标签"] == "--"
    assert dataset.profile["应付金额(¥)"].numeric_count == 4
    assert dataset.profile["资源标签"].blankish_count == 2


def test_infer_schema_candidates_flags_amount_confirmation_for_multi_amount_bill():
    dataset = parse_bill_file(FIXTURE)

    candidates = infer_schema_candidates(dataset)

    assert candidates["billing_period"].source_column == "账期"
    assert candidates["business_group"].source_column == "企业项目"
    assert candidates["resource_type"].source_column == "产品类型"
    assert candidates["resource_id"].source_column == "资源ID"
    assert candidates["payable_amount"].source_column == "应付金额(¥)"
    assert candidates["actual_amount"].needs_confirmation is True
    assert "信用额度支付(¥)" in candidates["actual_amount"].alternatives


def test_validate_schema_requires_user_confirmation_for_ambiguous_amount_fields():
    dataset = parse_bill_file(FIXTURE)
    candidates = infer_schema_candidates(dataset)

    validation = validate_schema(candidates)

    assert validation.can_analyze is False
    assert validation.needs_confirmation == ["actual_amount"]
    assert "金额" in validation.messages[0]


def test_normalize_and_aggregate_cost_uses_confirmed_payable_amount_deterministically():
    dataset = parse_bill_file(FIXTURE)
    candidates = infer_schema_candidates(dataset)
    confirmed = {key: value.source_column for key, value in candidates.items() if value.source_column}
    confirmed["actual_amount"] = "应付金额(¥)"

    records = normalize_records(dataset, confirmed, source_file_id="fixture")
    summary = aggregate_cost(records, dimensions=["business_group", "resource_type"])

    assert len(records) == 4
    assert records[0].actual_amount == Decimal("75.01")
    assert summary.total_amount == Decimal("185.01")
    assert summary.by_dimension["business_group"][0].key == "bigdata"
    assert summary.by_dimension["business_group"][0].amount == Decimal("110.00")
    assert summary.by_dimension["resource_type"][0].key == "对象存储服务"


def test_single_period_bill_does_not_emit_trend_conclusion():
    dataset = parse_bill_file(FIXTURE)
    candidates = infer_schema_candidates(dataset)
    confirmed = {key: value.source_column for key, value in candidates.items() if value.source_column}
    confirmed["actual_amount"] = "应付金额(¥)"
    records = normalize_records(dataset, confirmed, source_file_id="fixture")

    trend = calculate_trend(records)

    assert trend.can_calculate is False
    assert trend.periods == ["2026-05"]
    assert "历史账期" in trend.limitation


def test_detect_anomalies_reports_evidence_for_missing_tags_owner_and_unassigned_project():
    dataset = parse_bill_file(FIXTURE)
    candidates = infer_schema_candidates(dataset)
    confirmed = {key: value.source_column for key, value in candidates.items() if value.source_column}
    confirmed["actual_amount"] = "应付金额(¥)"
    records = normalize_records(dataset, confirmed, source_file_id="fixture")

    anomalies = detect_anomalies(records)

    types = {item.anomaly_type for item in anomalies}
    assert {"missing_tags", "missing_owner", "unassigned_business_group"}.issubset(types)
    unassigned = [item for item in anomalies if item.anomaly_type == "unassigned_business_group"][0]
    assert unassigned.amount == Decimal("-14.00")
    assert unassigned.evidence["business_group"] == "未归集"


def test_build_report_context_separates_facts_limitations_and_source_manifest():
    dataset = parse_bill_file(FIXTURE)
    candidates = infer_schema_candidates(dataset)
    confirmed = {key: value.source_column for key, value in candidates.items() if value.source_column}
    confirmed["actual_amount"] = "应付金额(¥)"
    records = normalize_records(dataset, confirmed, source_file_id="fixture")
    summary = aggregate_cost(records, dimensions=["business_group", "resource_type"])
    trend = calculate_trend(records)
    anomalies = detect_anomalies(records)

    context = build_report_context(
        run_id="run_test",
        confirmed_fields=confirmed,
        summary=summary,
        trend=trend,
        anomalies=anomalies,
    )

    assert context["context_type"] == "report_generation"
    assert context["facts"]["total_amount"] == "185.01"
    assert context["limitations"] == [trend.limitation]
    assert context["source_manifest"][0]["source"] == "analysis_metric"
    assert "calculate_amount_from_raw_rows" in context["forbidden_actions"]


def test_real_bill_golden_case_aggregates_known_totals_without_llm():
    if not REAL_BILL.exists():
        pytest.skip("real bill fixture is not present in this workspace")

    dataset = parse_bill_file(REAL_BILL)
    candidates = infer_schema_candidates(dataset)
    confirmed = {key: value.source_column for key, value in candidates.items() if value.source_column}
    confirmed["actual_amount"] = "应付金额(¥)"
    records = normalize_records(dataset, confirmed, source_file_id="real_bill")

    summary = aggregate_cost(records, dimensions=["business_group", "resource_type"])

    assert dataset.row_count == 4308
    assert summary.total_amount == Decimal("162827.58000000")
    assert summary.by_dimension["business_group"][0].key == "default"
    assert summary.by_dimension["business_group"][0].amount == Decimal("152710.64000000")
