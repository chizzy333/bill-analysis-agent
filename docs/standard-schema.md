# 标准账单 Schema MVP

当前 MVP 使用以下标准字段承接真实账单：

| 标准字段 | 含义 | 华为云账单候选 |
|---|---|---|
| billing_period | 计费周期 | 账期 |
| bill_date | 账单日期 | 日期 |
| business_group | 业务组或项目归属 | 企业项目 |
| resource_type | 资源类型 | 产品类型 |
| resource_name | 资源名称 | 资源名称 |
| resource_id | 资源 ID | 资源ID |
| vendor | 供应商 | 当前由解析器标记为华为云 |
| region | 地域 | 区域 |
| tags | 资源标签 | 资源标签 |
| owner | 负责人 | 负责人字段或资源标签中的 Owner |
| original_amount | 原价 | 官网价(¥) |
| discount_amount | 优惠金额 | 优惠金额(¥) |
| payable_amount | 应付金额 | 应付金额(¥) |
| actual_amount | 本次分析金额口径 | 必须人工确认 |
| raw_record_id | 原始行号 | 解析时生成 |
| source_file_id | 来源文件 | 分析入口传入 |

## 空值规则

以下值在标准化时视为空值：

- 空字符串
- `--`
- `-`
- `null`
- `NULL`
- `None`
- `{}`

系统保留原始行 `raw`，用于后续 trace 和审计；分析计算只使用标准字段。

## 金额口径

当账单中同时存在多个金额类字段时，系统必须要求用户确认 `actual_amount`。MVP 测试中使用 `应付金额(¥)` 作为已确认口径，但这不是全局默认事实。
