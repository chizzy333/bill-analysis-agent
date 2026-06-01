from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


BLANKISH_VALUES = {"", "--", "-", "null", "NULL", "None", "{}"}
MONEY_COLUMNS = {
    "官网价(¥)",
    "优惠金额(¥)",
    "应付金额(¥)",
    "现金支付(¥)",
    "信用额度支付(¥)",
    "代金券抵扣(¥)",
    "现金券抵扣(¥)",
    "储值卡抵扣(¥)",
    "欠费金额(¥)",
    "已核销金额(¥)",
}


@dataclass(frozen=True)
class ColumnProfile:
    name: str
    blankish_count: int
    numeric_count: int
    unique_count: int
    sample_values: list[str]


@dataclass(frozen=True)
class BillDataset:
    path: Path
    columns: list[str]
    rows: list[dict[str, str]]
    profile: dict[str, ColumnProfile]

    @property
    def row_count(self) -> int:
        return len(self.rows)

    @property
    def column_count(self) -> int:
        return len(self.columns)


@dataclass(frozen=True)
class FieldCandidate:
    standard_field: str
    source_column: str | None
    confidence: float
    needs_confirmation: bool
    reason: str
    alternatives: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SchemaValidation:
    can_analyze: bool
    needs_confirmation: list[str]
    missing_required: list[str]
    messages: list[str]


@dataclass(frozen=True)
class BillRecord:
    billing_period: str | None
    bill_date: str | None
    business_group: str | None
    resource_type: str | None
    resource_name: str | None
    resource_id: str | None
    vendor: str | None
    region: str | None
    tags: str | None
    owner: str | None
    original_amount: Decimal
    discount_amount: Decimal
    payable_amount: Decimal
    actual_amount: Decimal
    raw_record_id: int
    source_file_id: str
    raw: dict[str, str]


@dataclass(frozen=True)
class DimensionTotal:
    key: str
    amount: Decimal
    ratio: Decimal
    count: int


@dataclass(frozen=True)
class CostSummary:
    total_amount: Decimal
    currency: str
    record_count: int
    by_dimension: dict[str, list[DimensionTotal]]


@dataclass(frozen=True)
class TrendResult:
    can_calculate: bool
    periods: list[str]
    limitation: str | None


@dataclass(frozen=True)
class AnomalyItem:
    anomaly_type: str
    severity: str
    business_group: str | None
    resource_type: str | None
    resource_id: str | None
    amount: Decimal
    rule_id: str
    evidence: dict[str, Any]
    suggested_action: str


def parse_bill_file(path: str | Path) -> BillDataset:
    source = Path(path)
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [{key: value for key, value in row.items()} for row in reader]
        columns = list(reader.fieldnames or [])

    profile = {column: _profile_column(column, rows) for column in columns}
    return BillDataset(path=source, columns=columns, rows=rows, profile=profile)


def infer_schema_candidates(dataset: BillDataset) -> dict[str, FieldCandidate]:
    columns = set(dataset.columns)
    mapping = {
        "billing_period": _pick(columns, ["账期", "计费月份", "计费周期", "billing_period"]),
        "bill_date": _pick(columns, ["日期", "账单日期", "bill_date"]),
        "business_group": _pick(columns, ["企业项目", "业务组", "部门", "成本中心", "project"]),
        "resource_type": _pick(columns, ["产品类型", "资源类型", "服务类型"]),
        "resource_name": _pick(columns, ["资源名称", "resource_name"]),
        "resource_id": _pick(columns, ["资源ID", "实例ID", "asset_id", "resource_id"]),
        "region": _pick(columns, ["区域", "地域", "region"]),
        "tags": _pick(columns, ["资源标签", "标签", "tags"]),
        "owner": _pick(columns, ["负责人", "owner"]),
        "original_amount": _pick(columns, ["官网价(¥)", "原价", "original_amount"]),
        "discount_amount": _pick(columns, ["优惠金额(¥)", "折扣金额", "discount_amount"]),
        "payable_amount": _pick(columns, ["应付金额(¥)", "应付金额", "payable_amount"]),
    }
    actual_alternatives = [
        column
        for column in ["现金支付(¥)", "信用额度支付(¥)", "代金券抵扣(¥)", "应付金额(¥)"]
        if column in columns
    ]
    actual_column = _pick(columns, ["实付金额", "actual_amount", "现金支付(¥)", "应付金额(¥)"])
    amount_like_columns = [column for column in dataset.columns if "金额" in column or "支付" in column or "抵扣" in column]
    needs_amount_confirmation = len(amount_like_columns) > 1

    candidates: dict[str, FieldCandidate] = {}
    for standard_field, source_column in mapping.items():
        candidates[standard_field] = FieldCandidate(
            standard_field=standard_field,
            source_column=source_column,
            confidence=0.95 if source_column else 0.0,
            needs_confirmation=False,
            reason="规则字段名匹配" if source_column else "未找到可用字段",
        )

    candidates["actual_amount"] = FieldCandidate(
        standard_field="actual_amount",
        source_column=actual_column,
        confidence=0.72 if actual_column else 0.0,
        needs_confirmation=needs_amount_confirmation,
        reason="存在多个金额/支付/抵扣字段，需要人工确认本次分析口径",
        alternatives=actual_alternatives,
    )
    return candidates


def validate_schema(candidates: dict[str, FieldCandidate]) -> SchemaValidation:
    required = ["billing_period", "business_group", "resource_type", "resource_id", "actual_amount"]
    missing = [field_name for field_name in required if not candidates.get(field_name) or not candidates[field_name].source_column]
    confirmations = [field_name for field_name, candidate in candidates.items() if candidate.needs_confirmation]
    messages: list[str] = []
    if confirmations:
        messages.append("金额或关键字段存在多个候选，需要人工确认后才能继续分析。")
    if missing:
        messages.append(f"缺少必需字段：{', '.join(missing)}。")
    return SchemaValidation(
        can_analyze=not missing and not confirmations,
        needs_confirmation=confirmations,
        missing_required=missing,
        messages=messages,
    )


def normalize_records(dataset: BillDataset, confirmed_fields: dict[str, str], source_file_id: str) -> list[BillRecord]:
    records: list[BillRecord] = []
    for index, row in enumerate(dataset.rows, start=1):
        records.append(
            BillRecord(
                billing_period=_clean_value(row.get(confirmed_fields.get("billing_period", ""))),
                bill_date=_clean_value(row.get(confirmed_fields.get("bill_date", ""))),
                business_group=_clean_value(row.get(confirmed_fields.get("business_group", ""))),
                resource_type=_clean_value(row.get(confirmed_fields.get("resource_type", ""))),
                resource_name=_clean_value(row.get(confirmed_fields.get("resource_name", ""))),
                resource_id=_clean_value(row.get(confirmed_fields.get("resource_id", ""))),
                vendor="华为云",
                region=_clean_value(row.get(confirmed_fields.get("region", ""))),
                tags=_clean_value(row.get(confirmed_fields.get("tags", ""))),
                owner=_extract_owner(row, confirmed_fields),
                original_amount=_money(row.get(confirmed_fields.get("original_amount", ""))),
                discount_amount=_money(row.get(confirmed_fields.get("discount_amount", ""))),
                payable_amount=_money(row.get(confirmed_fields.get("payable_amount", ""))),
                actual_amount=_money(row.get(confirmed_fields.get("actual_amount", ""))),
                raw_record_id=index,
                source_file_id=source_file_id,
                raw=row,
            )
        )
    return records


def aggregate_cost(records: list[BillRecord], dimensions: list[str]) -> CostSummary:
    total = sum((record.actual_amount for record in records), Decimal("0"))
    by_dimension: dict[str, list[DimensionTotal]] = {}
    for dimension in dimensions:
        buckets: dict[str, dict[str, Any]] = defaultdict(lambda: {"amount": Decimal("0"), "count": 0})
        for record in records:
            key = getattr(record, dimension)
            bucket_key = key if key else "<missing>"
            buckets[bucket_key]["amount"] += record.actual_amount
            buckets[bucket_key]["count"] += 1
        by_dimension[dimension] = [
            DimensionTotal(
                key=key,
                amount=value["amount"],
                ratio=(value["amount"] / total) if total else Decimal("0"),
                count=value["count"],
            )
            for key, value in sorted(buckets.items(), key=lambda item: item[1]["amount"], reverse=True)
        ]
    return CostSummary(total_amount=total, currency="CNY", record_count=len(records), by_dimension=by_dimension)


def calculate_trend(records: list[BillRecord]) -> TrendResult:
    periods = sorted({record.billing_period for record in records if record.billing_period})
    if len(periods) < 2:
        return TrendResult(can_calculate=False, periods=periods, limitation="缺少历史账期，不能计算环比或趋势。")
    return TrendResult(can_calculate=True, periods=periods, limitation=None)


def detect_anomalies(records: list[BillRecord]) -> list[AnomalyItem]:
    anomalies: list[AnomalyItem] = []
    grouped: dict[tuple[str, str | None, str | None], dict[str, Any]] = defaultdict(
        lambda: {"amount": Decimal("0"), "count": 0, "sample": None}
    )

    for record in records:
        checks = []
        if _is_unassigned(record.business_group):
            checks.append(("unassigned_business_group", "medium", "RULE_MISSING_BUSINESS_GROUP"))
        if not record.tags:
            checks.append(("missing_tags", "low", "RULE_MISSING_TAGS"))
        if not record.owner:
            checks.append(("missing_owner", "low", "RULE_MISSING_OWNER"))

        for anomaly_type, severity, rule_id in checks:
            key = (anomaly_type, record.business_group, record.resource_type)
            grouped[key]["amount"] += record.actual_amount
            grouped[key]["count"] += 1
            grouped[key]["sample"] = grouped[key]["sample"] or record
            grouped[key]["severity"] = severity
            grouped[key]["rule_id"] = rule_id

    for (anomaly_type, business_group, resource_type), value in grouped.items():
        sample: BillRecord = value["sample"]
        anomalies.append(
            AnomalyItem(
                anomaly_type=anomaly_type,
                severity=value["severity"],
                business_group=business_group,
                resource_type=resource_type,
                resource_id=sample.resource_id,
                amount=value["amount"],
                rule_id=value["rule_id"],
                evidence={
                    "business_group": business_group,
                    "resource_type": resource_type,
                    "affected_records": value["count"],
                    "sample_raw_record_id": sample.raw_record_id,
                },
                suggested_action=_suggested_action(anomaly_type),
            )
        )
    return sorted(anomalies, key=lambda item: (item.severity, item.amount), reverse=True)


def build_report_context(
    run_id: str,
    confirmed_fields: dict[str, str],
    summary: CostSummary,
    trend: TrendResult,
    anomalies: list[AnomalyItem],
) -> dict[str, Any]:
    return {
        "context_type": "report_generation",
        "run_id": run_id,
        "confirmed_fields": confirmed_fields,
        "facts": {
            "total_amount": str(summary.total_amount),
            "currency": summary.currency,
            "record_count": summary.record_count,
            "by_dimension": {
                dimension: [
                    {"key": total.key, "amount": str(total.amount), "ratio": str(total.ratio), "count": total.count}
                    for total in totals[:10]
                ]
                for dimension, totals in summary.by_dimension.items()
            },
            "anomaly_count": len(anomalies),
            "anomalies": [
                {
                    "type": anomaly.anomaly_type,
                    "severity": anomaly.severity,
                    "amount": str(anomaly.amount),
                    "rule_id": anomaly.rule_id,
                    "evidence": anomaly.evidence,
                    "suggested_action": anomaly.suggested_action,
                }
                for anomaly in anomalies[:20]
            ],
        },
        "limitations": [trend.limitation] if trend.limitation else [],
        "source_manifest": [
            {"name": "cost_summary", "source": "analysis_metric", "version": "mvp_v1"},
            {"name": "anomaly_items", "source": "anomaly_item", "ruleset_version": "ruleset_v1"},
            {"name": "trend_result", "source": "calculate_trend_tool", "version": "mvp_v1"},
        ],
        "forbidden_actions": [
            "calculate_amount_from_raw_rows",
            "invent_numbers",
            "modify_budget",
            "delete_resources",
        ],
    }


def _profile_column(column: str, rows: list[dict[str, str]]) -> ColumnProfile:
    values = [row.get(column, "") for row in rows]
    samples: list[str] = []
    for value in values:
        cleaned = str(value or "").strip()
        if cleaned and cleaned not in samples:
            samples.append(cleaned)
        if len(samples) == 5:
            break
    return ColumnProfile(
        name=column,
        blankish_count=sum(1 for value in values if _is_blankish(value)),
        numeric_count=sum(1 for value in values if _is_numeric(value)),
        unique_count=len({str(value or "").strip() for value in values}),
        sample_values=samples,
    )


def _pick(columns: set[str], names: list[str]) -> str | None:
    for name in names:
        if name in columns:
            return name
    return None


def _money(value: Any) -> Decimal:
    cleaned = str(value or "").strip().replace(",", "")
    if cleaned in BLANKISH_VALUES:
        return Decimal("0")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return Decimal("0")


def _clean_value(value: Any) -> str | None:
    cleaned = str(value or "").strip()
    return None if cleaned in BLANKISH_VALUES else cleaned


def _is_blankish(value: Any) -> bool:
    return str(value or "").strip() in BLANKISH_VALUES


def _is_numeric(value: Any) -> bool:
    if _is_blankish(value):
        return False
    try:
        Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation:
        return False
    return True


def _extract_owner(row: dict[str, str], confirmed_fields: dict[str, str]) -> str | None:
    owner_column = confirmed_fields.get("owner")
    if owner_column:
        owner = _clean_value(row.get(owner_column))
        if owner:
            return owner
    tags_column = confirmed_fields.get("tags")
    tags = row.get(tags_column, "") if tags_column else ""
    for part in str(tags or "").split(";"):
        if ":" not in part:
            continue
        key, value = part.split(":", 1)
        if key.strip().lower() in {"owner", "负责人"}:
            return _clean_value(value)
    return None


def _is_unassigned(business_group: str | None) -> bool:
    return business_group is None or business_group.strip() in {"", "未归集", "未分配", "unknown", "UNKNOWN"}


def _suggested_action(anomaly_type: str) -> str:
    actions = {
        "unassigned_business_group": "确认资源归属并补齐企业项目或成本中心。",
        "missing_tags": "补齐资源标签，至少包含成本中心、环境和负责人等治理标签。",
        "missing_owner": "补充负责人字段或在资源标签中维护 Owner。",
    }
    return actions[anomaly_type]
