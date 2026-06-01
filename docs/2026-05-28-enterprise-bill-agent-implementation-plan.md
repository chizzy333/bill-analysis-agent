# 企业级账单分析 Agent 实施计划

生成时间：2026-05-28 20:48:38 CST

目标：建设一个面向企业内部资产资源费用治理的账单分析 Agent。系统需要支持多来源账单接入、字段识别与口径确认、费用汇总、趋势分析、异常检测、成本归因、规则检索、结构化报告、追问钻取、审计追踪和结果导出，帮助财务、平台、运维、业务负责人快速理解成本结构并发现可治理问题。

核心原则：账单金额、排序、环比、聚合和异常规则由确定性代码或 SQL 完成；LLM 负责意图理解、字段语义辅助判断、任务编排、归因表达、报告生成和追问路由。系统必须可复核、可追溯、可权限控制、可评估、可回滚。

推荐技术栈：FastAPI、LangGraph 或 OpenAI Agents SDK、pandas、SQLAlchemy、PostgreSQL/MySQL、pgvector/Qdrant/Chroma、pytest、Docker、React/Next.js 或 Streamlit/Gradio、结构化日志与 trace。

---

## 1. 业务目标与适用范围

### 1.1 要解决的问题

账单分析 Agent 主要解决企业内部资源成本分析和成本治理问题，包括：

1. 每个计费周期的总费用、业务组费用、项目费用和资源类型费用。
2. 不同业务组费用排名、费用占比和费用变化。
3. 本期相对上期的费用升高、降低和波动。
4. 费用突增、费用突降、无归属费用、标签缺失、负责人缺失、重复计费、测试环境费用过高等异常。
5. 费用变化的事实依据、可能原因和待验证问题。
6. 针对异常项或高成本项生成排查建议和优化建议。
7. 将分析结果导出为报告、异常清单和治理任务清单。

### 1.2 适用数据源

第一阶段优先支持：

1. Excel 账单文件。
2. CSV 账单文件。
3. 手工上传的多周期账单明细。
4. 内部成本中心或业务组映射表。
5. 成本治理规则文档。

后续可扩展支持：

1. 云厂商账单 API。
2. 内部资产系统。
3. CMDB。
4. 资源利用率监控系统。
5. 财务系统。
6. 工单或审批系统。
7. 企业微信、飞书、钉钉等通知系统。

### 1.3 第一版边界

第一版只做分析和建议，不做自动资源释放、自动修改账单、自动扣款、自动调整预算等高风险动作。

第一版默认用户通过文件上传触发分析，不要求实时同步所有云厂商账单。

第一版允许生成治理建议和排查清单，但涉及资源删除、降配、预算修改、成本归属变更等动作必须人工确认或走审批系统。

---

## 2. 企业级设计原则

### 2.1 确定性计算优先

账单金额计算必须由 pandas、SQL 或专用计算函数完成。LLM 不直接对全量账单做求和、排序、环比或异常判断。

原因：账单场景要求可复核。如果金额来自 LLM 自由生成，无法满足企业审计、财务复算和事故追踪要求。

### 2.2 人工确认关键口径

以下字段必须支持用户确认：

1. 费用金额字段。
2. 计费周期字段。
3. 业务组字段。
4. 资源类型字段。
5. 资源 ID 字段。
6. 标签字段。
7. 负责人字段。

当存在多个候选金额字段，例如原价、应付金额、实付金额、折扣后金额时，系统必须提示用户确认本次分析口径。

### 2.3 权限边界优先

用户只能查看自己有权限的数据。权限控制应覆盖：

1. 上传文件。
2. 账单明细。
3. 聚合结果。
4. RAG 知识库检索结果。
5. 报告导出。
6. 追问钻取。
7. 历史分析记录。

不能只在前端隐藏数据，后端查询、工具调用、RAG 检索和导出都要做权限校验。

### 2.4 Agent 工具调用受控

Agent 只能调用受控工具，不能直接执行任意 SQL、任意 shell 命令或任意内部 API。

所有工具必须有：

1. 明确 schema。
2. 参数校验。
3. 权限校验。
4. 超时控制。
5. 错误返回。
6. 审计日志。

### 2.5 全链路可追踪

每次分析必须生成 run_id，并记录：

1. 输入文件。
2. 文件 hash。
3. 字段映射。
4. 用户确认动作。
5. 工具调用轨迹。
6. 聚合结果。
7. 异常规则命中。
8. RAG 引用来源。
9. 模型版本。
10. prompt 版本。
11. 报告版本。
12. 错误和耗时。

---

## 3. 总体架构

### 3.1 系统模块

系统建议拆成以下模块：

1. 文件接入模块：处理 Excel、CSV 上传、文件校验、文件元数据记录。
2. 账单解析模块：将原始文件解析为结构化表格。
3. 字段映射模块：识别原始字段与标准字段之间的关系。
4. 口径确认模块：让用户确认关键字段和分析口径。
5. 标准化入库模块：将账单转成统一 schema 并保存。
6. 分析计算模块：执行费用聚合、排行、占比、趋势、环比。
7. 异常检测模块：执行规则引擎，输出异常项和证据。
8. RAG 规则模块：检索成本规则、标签规范、预算阈值和治理策略。
9. Agent 编排模块：管理分析流程、追问路由、工具调用和报告生成。
10. 报告模块：生成结构化报告、异常清单、优化建议和导出文件。
11. 审计模块：记录 run_id、tool trace、模型调用和用户操作。
12. 权限模块：控制用户、角色、业务组和数据范围。
13. 评估模块：用 golden cases 做自动化回归。

### 3.2 推荐数据流

用户上传账单文件。

系统记录文件元数据和 hash。

解析模块读取文件，生成原始表格数据。

字段映射模块抽样表头和部分行，识别标准字段候选。

系统展示字段映射结果，用户确认关键口径。

标准化模块将原始账单转成统一 schema。

分析计算模块执行聚合、趋势和环比。

异常检测模块输出异常项和命中规则。

RAG 模块检索内部成本治理规则。

Agent 生成报告，并区分事实、推断、建议和待验证问题。

用户可以基于报告继续追问某个业务组、资源、项目或异常项。

系统支持导出报告和异常清单。

---

## 4. 标准账单 Schema

### 4.1 标准字段

建议第一版定义以下标准字段：

1. billing_period：计费周期。
2. bill_date：账单日期。
3. business_group：业务组。
4. department：部门。
5. cost_center：成本中心。
6. project：项目。
7. app_id：应用或服务 ID。
8. resource_type：资源类型。
9. resource_name：资源名称。
10. resource_id：资源 ID。
11. vendor：供应商。
12. region：地域。
13. env：环境。
14. usage_amount：使用量。
15. usage_unit：使用单位。
16. unit_price：单价。
17. original_amount：原价。
18. discount_amount：折扣金额。
19. payable_amount：应付金额。
20. actual_amount：实付金额。
21. currency：币种。
22. owner：负责人。
23. tags：标签。
24. created_at：资源创建时间。
25. released_at：资源释放时间。
26. raw_record_id：原始记录 ID。
27. source_file_id：来源文件 ID。

### 4.2 字段映射规则

字段映射分为规则匹配和 LLM 辅助判断两层。

规则匹配示例：

1. 业务组、部门、成本中心、业务归属可以映射到 business_group 或 cost_center。
2. 产品类型、资源类型、服务类型可以映射到 resource_type。
3. 实例 ID、资源 ID、asset_id 可以映射到 resource_id。
4. 计费月份、账期、计费周期可以映射到 billing_period。
5. 实付金额、现金支付、费用金额可以映射到 actual_amount。

LLM 辅助判断只处理不确定字段。LLM 输出必须包含候选标准字段、置信度和理由。金额字段冲突时不能自动确认，必须交给用户确认。

### 4.3 空值处理

系统需要严格区分数据库 NULL、空字符串、trim 后空白字符串、空 JSON、缺少字段这几类情况。

例如：

1. business_group 为数据库 NULL，属于无归属。
2. business_group 为 ''，属于无归属，但需要在证据中标注为空字符串。
3. business_group 为 '   '，清洗后属于无归属。
4. tags 为 '{}'，属于标签内容为空。
5. tags 字段不存在，属于账单源缺少标签字段。

---

## 5. Agent 编排设计

### 5.1 状态对象

Agent 状态至少包含：

1. run_id。
2. user_id。
3. tenant_id 或 org_id。
4. file_id。
5. dataset_id。
6. billing_period。
7. schema_mapping。
8. confirmed_fields。
9. analysis_scope。
10. tool_results。
11. anomaly_items。
12. rag_references。
13. report_id。
14. current_stage。
15. error_state。

### 5.2 工作流节点

建议流程节点如下：

1. ingest_bill_file：接收账单文件。
2. parse_table：解析表格。
3. sample_rows：抽样表头和前若干行。
4. infer_schema：识别字段映射。
5. validate_schema：校验关键字段。
6. request_human_confirmation：请求用户确认口径。
7. normalize_records：标准化账单记录。
8. aggregate_cost：费用聚合。
9. calculate_trend：趋势和环比分析。
10. detect_anomalies：异常检测。
11. retrieve_policy：检索内部规则。
12. generate_report：生成报告。
13. answer_followup：处理用户追问。
14. export_result：导出结果。

### 5.3 中断与恢复

以下节点需要支持中断和恢复：

1. 字段确认。
2. 金额口径确认。
3. 大文件解析失败后的重试。
4. 报告生成失败后的重试。
5. 用户追问时基于已有 run_id 继续分析。

---

## 6. 上下文工程设计

上下文工程目标：让每个 Agent 节点只接收完成当前任务所需的最小上下文，保证账单事实、金额、排行、环比、异常命中和制度引用均可追溯。LLM 只能读取经过裁剪、脱敏、权限过滤和来源标注的结构化摘要，不能直接读取全量账单明细，也不能基于 prompt 自行计算金额。

### 6.1 总体原则

1. 按节点构造最小上下文，不为所有节点提供同一份大 prompt。
2. LangGraph state 只保存流程状态、ID、摘要和关键结果，不保存完整 DataFrame 或全量账单明细。
3. 数据库和受控工具是事实来源，LLM 上下文只是事实摘要和表达素材。
4. 每个进入 LLM 的数字、异常、引用都必须标注来源，例如 analysis_metric、anomaly_item、rag_reference、tool_result。
5. 权限过滤必须在 context builder 或更底层 repository/tool 中完成，不能依赖 prompt 约束。
6. 所有上下文都要经过裁剪、脱敏、来源标注和预算控制。
7. 追问上下文必须基于 run_id 动态构造，不能只把报告正文交给 LLM 猜测。

### 6.2 上下文分层

建议将账单 Agent 上下文分成以下 9 层：

1. 系统规则上下文：Agent 角色、禁止 LLM 计算金额、禁止编造数字、禁止越权动作、报告分层规则、引用规则。
2. 租户/组织上下文：tenant_id、org_id、可见业务组、默认成本口径、默认金额字段偏好、标签规范版本、预算规则版本、权限摘要。
3. 当前 run 状态上下文：run_id、user_id、file_id、dataset_id、schema_mapping、confirmed_fields、analysis_scope、current_stage、error_state。
4. 文件/表结构上下文：表头、sheet、列类型、样例行、空值比例、唯一值数量、金额/日期/业务组/资源字段候选。
5. 字段确认上下文：字段候选、冲突项、置信度、推荐理由、风险说明、用户确认后的 confirmed_fields。
6. 确定性分析结果上下文：cost_summary、business_group_rank、resource_type_breakdown、trend_result、anomaly_items、data_quality_summary、analysis_limitations。
7. RAG 规则上下文：成本中心定义、标签规范、预算阈值、治理策略、排查手册、云厂商字段解释、审批流程及引用信息。
8. 追问上下文：user_question、intent、permission_scope、confirmed_fields 摘要、工具返回的小结果、RAG 引用和已知限制。
9. 审计与 trace 上下文：node_name、tool_name、input_summary、output_summary、elapsed_ms、error_code、model_name、prompt_version、schema_mapping_version、ruleset_version、rag_index_version、report_version。

### 6.3 不同 Agent 的上下文边界

1. Schema Agent：只能读取表头、样例行、字段统计、租户字段偏好和字段映射模板。输出字段候选、置信度、理由和 needs_confirmation。
2. Analysis Agent：主要读取 confirmed_fields、dataset_id、analysis_scope、规则配置和工具结果。费用计算、环比、异常检测由 SQL、pandas 或规则引擎完成，不依赖 LLM。
3. Policy Agent：读取异常摘要、业务组、资源类型、标签问题和 RAG 查询上下文，返回带引用的规则依据。
4. Report Agent：读取结构化分析结果、异常摘要、RAG 引用和限制说明，生成事实、推断、建议、待验证分离的报告。
5. Followup Agent：读取用户问题、run_id、权限范围和工具返回的小结果，不能仅根据历史报告正文回答。
6. Audit Agent：读取报告草稿、工具结果摘要、数字清单、引用清单和限制说明，检查报告是否编造数字、缺引用或混淆事实和推断。

### 6.4 Context Builder 代码结构

建议新增 app/context 目录，集中管理上下文构造，不在 LangGraph 节点中手写大段 prompt 输入。

```text
app/context/
  base.py
  tenant_context.py
  run_context.py
  schema_context.py
  report_context.py
  followup_context.py
  audit_context.py
  sanitizer.py
  budget.py
```

核心 builder：

1. build_schema_context(run_id, dataset_id)：构造字段识别上下文。
2. build_report_context(run_id)：构造报告生成上下文。
3. build_followup_context(run_id, user_question, intent)：构造追问回答上下文。
4. build_audit_context(run_id, report_id)：构造报告审计上下文。

每个 context builder 必须完成四件事：

1. 取数：从 repository、tool result 或数据库中读取必要数据。
2. 裁剪：只保留当前 LLM 调用需要的字段、top N 和摘要。
3. 脱敏：根据角色和用途处理 owner、resource_id、账号 ID、项目名等敏感字段。
4. 标注来源：为数字、异常、制度引用和限制说明记录 source_manifest。

### 6.5 LLM 上下文 Envelope

所有进入 LLM 的上下文建议统一包装为结构化 envelope：

```json
{
  "context_type": "report_generation",
  "run_id": "...",
  "tenant_id": "...",
  "permission_scope": {},
  "confirmed_fields": {},
  "analysis_scope": {},
  "facts": {},
  "rag_references": [],
  "limitations": [],
  "source_manifest": [
    {"name": "cost_summary", "source": "analysis_metric", "version": "..."},
    {"name": "anomaly_items", "source": "anomaly_item", "ruleset_version": "..."}
  ],
  "forbidden_actions": [
    "calculate_amount_from_raw_rows",
    "invent_numbers",
    "modify_budget",
    "delete_resources"
  ]
}
```

Prompt 中必须要求模型只能引用 envelope 中的 facts、rag_references 和 limitations。若上下文不足，应输出“待验证”或请求补充数据，不能补写结论。

### 6.6 上下文预算

建议第一版设置以下预算：

1. Schema Agent：最多 200 个列名、20 行样例、每列统计摘要；超过预算时先做列裁剪和字段候选筛选。
2. Report Agent：总览全量摘要，业务组排行 top 10，资源类型 top 10，异常 top 20，其余只提供数量和金额汇总。
3. Followup Agent：只取用户问题命中的维度和 drill_down 结果，默认 top 20。
4. Audit Agent：只取报告草稿、数字清单、引用清单、限制说明和工具结果摘要，不取原始行。
5. RAG：每次最多 5-8 条引用，每条 excerpt 控制在 500-800 字。

### 6.7 禁止进入 LLM 上下文的内容

1. 全量账单明细。
2. 任意 SQL 结果集。
3. 用户无权限的业务组、成本中心或项目数据。
4. 密钥、账号凭证、云厂商 token、数据库连接串。
5. 未脱敏的个人敏感信息。
6. 历史 run 的完整报告正文，除非用户明确要求并经过权限校验。
7. 模型中间推理过程或不具备事实来源的自由判断。

### 6.8 MVP 最小实现

第一版至少实现：

1. build_schema_context。
2. build_report_context。
3. build_followup_context。
4. build_audit_context，可以先做规则版审计上下文。
5. sanitize_context。
6. enforce_context_budget。

上下文工程的验收标准：字段识别只使用抽样和字段统计；报告生成只使用结构化分析结果和 RAG 引用；追问必须通过 run_id 调工具获取上下文；上下文中无越权数据、无全量账单明细、关键数字均有 source_manifest。

---

## 7. 工具设计

### 7.1 工具清单

第一版建议实现以下工具：

1. parse_bill_file(file_id)：解析 Excel 或 CSV。
2. infer_schema(dataset_id, sample_size)：识别字段映射候选。
3. validate_schema(schema_mapping)：校验可分析范围。
4. normalize_bill_records(dataset_id, schema_mapping)：标准化记录。
5. aggregate_cost(run_id, dimensions, filters)：按维度聚合费用。
6. calculate_trend(run_id, period_field, amount_field)：计算环比和趋势。
7. detect_anomalies(run_id, ruleset_id)：执行异常规则。
8. retrieve_policy(query, filters)：检索成本治理规则。
9. generate_report(run_id, report_type)：生成结构化报告。
10. drill_down(run_id, filters, dimensions)：追问钻取。
11. export_report(run_id, format)：导出报告。

### 7.2 工具输出规范

每个工具输出必须包含：

1. status。
2. result。
3. error_code。
4. error_message。
5. trace_meta。
6. elapsed_ms。

工具返回错误时，Agent 不应编造结果，应说明失败原因，并给出可恢复动作。

### 7.3 禁止能力

第一版工具禁止提供：

1. 任意 SQL 执行。
2. 任意文件系统访问。
3. 任意云资源删除。
4. 任意预算修改。
5. 任意账单数据改写。

---

## 8. 异常检测设计

### 8.1 第一版异常规则

第一版建议实现以下规则：

1. 费用突增：本期费用相对上期增长超过阈值，且增长金额超过最低金额阈值。
2. 费用突降：本期费用相对上期明显下降，需要确认是否账单缺失、资源释放或归属变化。
3. 无业务组归属：business_group 为数据库 NULL、空字符串或清洗后空白字符串。
4. 标签缺失：tags 为数据库 NULL、空字符串、空 JSON 或缺少必填标签键。
5. 负责人缺失：owner 为数据库 NULL 或空字符串。
6. 测试环境费用偏高：非生产环境费用超过业务组费用或总费用的指定比例。
7. 疑似重复计费：同 resource_id、计费周期、费用类型出现重复记录。
8. 单价异常：同资源类型、供应商、规格下单价显著高于中位数或规则阈值。

### 8.2 异常项输出字段

异常项至少包含：

1. anomaly_id。
2. anomaly_type。
3. severity。
4. business_group。
5. project。
6. resource_type。
7. resource_id。
8. amount。
9. baseline_amount。
10. change_amount。
11. change_ratio。
12. rule_id。
13. evidence。
14. suggested_action。
15. required_extra_data。
16. confidence。

### 8.3 异常分级

建议分为：

1. critical：金额大且高度确定，需要立即处理。
2. high：金额较大或影响范围较广，需要本周期处理。
3. medium：需要业务组确认。
4. low：治理建议或信息完整性问题。

---

## 9. RAG 规则库设计

### 9.1 知识库内容

知识库应包含：

1. 业务组与成本中心定义。
2. 标签规范。
3. 资源归属规则。
4. 预算阈值。
5. 测试环境治理规则。
6. 资源降本策略。
7. 常见账单异常排查手册。
8. 云厂商账单字段解释。
9. 内部审批和治理流程。

### 9.2 检索策略

建议使用混合检索：

1. 关键词检索命中明确规则。
2. 向量检索命中语义相近策略。
3. rerank 提高相关性。
4. metadata 过滤权限、业务组、文档版本和生效时间。

### 9.3 引用要求

报告中的规则性结论必须带引用来源。如果没有内部制度依据，只能标注为“系统建议”或“待业务确认”，不能写成确定制度。

---

## 10. 权限与安全

### 10.1 角色模型

建议第一版支持：

1. admin：系统管理员。
2. finance_admin：财务管理员，可看全局账单。
3. platform_admin：平台或运维负责人，可看资源层信息。
4. group_owner：业务组负责人，只能看本组。
5. viewer：普通查看者，只能看授权报告。

### 10.2 权限控制点

需要控制：

1. 文件上传。
2. 文件读取。
3. 明细查询。
4. 聚合查询。
5. 追问钻取。
6. RAG 检索。
7. 报告导出。
8. 历史 run 查看。

### 10.3 敏感数据处理

建议：

1. 日志不保存完整账单明细。
2. 文件 hash 和摘要可保存。
3. 导出文件可设置有效期。
4. 用户个人信息和供应商价格可按角色脱敏。
5. 错误信息不暴露数据库结构、密钥或内部路径。

---

## 11. 数据模型建议

### 11.1 核心表

建议设计以下表：

1. bill_file：上传文件元数据。
2. bill_dataset：解析后的数据集。
3. bill_schema_mapping：字段映射。
4. bill_record：标准化账单明细。
5. analysis_run：分析任务。
6. analysis_metric：聚合指标。
7. anomaly_item：异常项。
8. recommendation_item：优化建议。
9. rag_reference：报告引用。
10. agent_trace：工具调用与模型执行记录。
11. export_file：导出文件记录。

### 11.2 关键索引

建议索引：

1. analysis_run(user_id, created_at)。
2. bill_record(dataset_id, billing_period)。
3. bill_record(business_group, billing_period)。
4. bill_record(resource_id, billing_period)。
5. anomaly_item(run_id, severity)。
6. analysis_metric(run_id, dimension_name)。
7. agent_trace(run_id, created_at)。

---

## 12. 报告输出设计

### 12.1 默认报告结构

报告默认包含：

1. 分析范围。
2. 数据字段完整性。
3. 总体费用概览。
4. 业务组费用排行。
5. 资源类型费用拆解。
6. 趋势和环比分析。
7. 异常账单发现。
8. 成本归因。
9. 优化建议。
10. 待补充信息。
11. 引用规则。
12. 分析限制。

### 12.2 事实、推断、建议分离

报告必须区分：

1. 事实：由账单数据和工具计算直接支持。
2. 推断：基于事实和规则给出的可能原因。
3. 建议：可执行的排查或治理动作。
4. 待验证：需要补充资源利用率、业务流量、发布记录或负责人确认的问题。

### 12.3 导出格式

第一版支持：

1. Markdown。
2. Excel 异常清单。
3. PDF 报告可作为后续增强。

---

## 13. 评估与验收

### 13.1 Golden Cases

需要准备以下测试账单：

1. 正常单月账单。
2. 字段名不标准账单。
3. 缺少业务组账单。
4. 多业务组账单。
5. 两个月环比账单。
6. 费用突增账单。
7. 重复计费账单。
8. 标签缺失账单。
9. 负责人缺失账单。
10. 测试环境费用过高账单。

### 13.2 评估指标

建议指标：

1. 字段识别准确率。
2. 总金额聚合误差。
3. 业务组费用聚合误差。
4. 环比计算准确率。
5. 异常召回率。
6. 异常误报率。
7. RAG 引用准确率。
8. 权限拦截成功率。
9. 工具调用成功率。
10. 平均分析耗时。
11. 报告结构完整率。

### 13.3 验收要求

第一版验收要求：

1. 总金额和人工 Excel 透视表一致。
2. 业务组排行和人工校验一致。
3. 无历史数据时不输出环比结论。
4. 缺少字段时能说明限制。
5. 异常项有证据和命中规则。
6. 报告不编造不存在的数据。
7. 每次分析可通过 run_id 回溯。

---

## 14. 产品页面建议

### 14.1 第一版页面

建议实现：

1. 账单上传页。
2. 字段映射确认页。
3. 分析任务进度页。
4. 报告查看页。
5. 异常清单页。
6. 追问对话页。
7. 导出页。

### 14.2 管理页面

后续可增加：

1. 规则库管理。
2. 字段映射模板管理。
3. 业务组权限管理。
4. 分析历史管理。
5. 评估集管理。
6. trace 查看页面。

---

## 15. 上线与运维

### 15.1 部署方式

建议第一版容器化部署：

1. API 服务容器。
2. Worker 容器。
3. 数据库。
4. 向量库。
5. 前端服务。

### 15.2 运行监控

需要监控：

1. API 请求量。
2. 分析任务成功率。
3. 文件解析失败率。
4. 工具调用失败率。
5. LLM 调用错误率。
6. 平均分析耗时。
7. token 使用量。
8. 导出任务失败率。
9. 权限拦截次数。

### 15.3 回滚策略

回滚策略包括：

1. 关闭自动调度。
2. 禁用新上传。
3. 保留历史 analysis_run。
4. 回退 prompt 版本。
5. 回退异常规则版本。
6. 回退 RAG 索引版本。
7. 查询历史报告时保留旧版本。

---

## 16. 实施里程碑

### 16.1 MVP 阶段

目标：完成从账单上传到报告生成的最小闭环。

范围：

1. Excel / CSV 上传。
2. 文件解析。
3. 字段识别。
4. 关键字段确认。
5. 费用汇总。
6. 业务组排行。
7. 资源类型拆解。
8. 基础异常检测。
9. 结构化报告。
10. run_id 和基础 trace。

建议周期：2 周。

### 16.2 企业增强阶段

目标：补齐企业级可控性和可评估能力。

范围：

1. RAG 规则库。
2. 权限控制。
3. 追问钻取。
4. 报告导出。
5. 异常清单导出。
6. golden cases。
7. 自动化回归测试。
8. trace 查看。

建议周期：2 到 4 周。

### 16.3 生产化阶段

目标：支持真实企业流程接入。

范围：

1. 接入数据库账单源。
2. 接入 CMDB 或资产系统。
3. 接入监控利用率。
4. 接入通知或工单系统。
5. 增加预算告警。
6. 支持定时月报。
7. 完善多角色权限。
8. 完善审计和运维监控。

建议周期：4 到 8 周。

---

## 17. 最小可交付版本定义

最小可交付版本必须具备：

1. 用户可以上传账单文件。
2. 系统可以识别并展示字段映射。
3. 用户可以确认费用口径。
4. 系统可以生成费用汇总和业务组排行。
5. 系统可以识别至少 4 类异常。
6. 系统可以生成结构化报告。
7. 报告中的事实、推断、建议分离。
8. 每次分析有 run_id。
9. 至少有 5 个 golden cases。
10. 金额计算结果可人工复核。

---

## 18. 后续扩展方向

可扩展方向包括：

1. 云账单 API 自动拉取。
2. 多供应商账单统一口径。
3. 资源利用率接入，识别疑似闲置资源。
4. 预算预测和预算告警。
5. 成本分摊规则引擎。
6. 自动生成治理工单。
7. 月度成本复盘自动化。
8. 与 BI 看板集成。
9. 与企业 IM 集成。
10. 多租户商业化版本。

---

## 19. 当前主流 Agent 搭建方式与选型

### 19.1 主流方式

当前企业级 Agent 搭建已经从“单个大 prompt + ReAct 循环”转向“状态化编排 + 受控工具 + 多 Agent 分工 + RAG + guardrails + human-in-the-loop + observability + evals”。

可选方式包括：

1. OpenAI Agents SDK：适合快速构建应用内 Agent，核心抽象包括 Agent、Tools、Handoffs、Guardrails、Tracing、Human-in-the-loop、Context management、MCP。优点是轻量、上手快、官方 tracing 完整；缺点是复杂状态图和强流程控制不如 LangGraph 直观。
2. LangGraph：适合 long-running、stateful、可恢复、可审计的企业流程。它支持状态图、条件边、持久化、人工中断、子图、测试和可观测性。适合作为本项目主编排框架。
3. Google ADK：适合 GCP / Gemini / BigQuery / Vertex AI 生态，ADK 2.0 强调 graph workflows 和 collaborative agents。如果账单数据主要来自 GCP Billing Export 和 BigQuery，可作为备选。
4. AWS Bedrock Agents：适合 AWS 原生 FinOps 场景，通过 Bedrock Agents、multi-agent collaboration、Action Groups、Lambda、IAM、Cognito、Amplify 构建托管 Agent。优点是 AWS 集成强；缺点是云厂商绑定明显。
5. AutoGen：适合多 Agent 对话、事件驱动协作、研究型任务和多角色讨论。对于账单分析这种强流程场景，不建议作为第一版主流程框架。
6. Semantic Kernel Agent Framework：适合 Microsoft / .NET / Azure 生态，适合把 Agent、插件、RAG、memory、orchestration 接入企业应用。
7. Dify / Coze / Copilot Studio：适合低代码原型验证和内部 demo。复杂账单计算、权限、审计和评估建议接外部后端服务。

### 19.2 本项目推荐选型

本项目推荐：

1. LangGraph 做主编排。
2. FastAPI 做后端 API。
3. pandas / SQL 做确定性账单计算。
4. PostgreSQL / MySQL 保存账单、分析结果、异常项和 trace。
5. pgvector / Qdrant / Chroma 做 RAG 规则库。
6. React / Next.js 或 Streamlit / Gradio 做第一版界面。
7. pytest + golden cases 做回归评估。
8. 后续按实际环境接 SSO、工单、企业 IM、云账单 API、CMDB 和 BI。

选型理由：账单分析需要强流程、强状态、人工确认、可恢复、可审计和可复算。LangGraph 比纯 ReAct 或开放式多 Agent 对话更适合；云厂商托管 Agent 适合特定云生态，但本项目目标是企业内部多来源资产资源账单，因此第一版不应绑定单一云厂商。

---

## 20. LangGraph 在本项目中的可调能力

如果使用 LangGraph，本项目可以自由控制以下内容：

1. 流程结构：定义 parse_file、infer_schema、validate_schema、human_confirm、aggregate_cost、calculate_trend、detect_anomalies、retrieve_policy、generate_report、export_result 等节点。
2. 共享状态：在 state 中保存 run_id、user_id、file_id、dataset_id、schema_mapping、confirmed_fields、cost_summary、trend_result、anomaly_items、rag_references、report_id、current_stage、error_state。
3. 条件分支：按字段完整性、置信度、是否有历史数据、是否有异常、是否需要导出、是否需要人工确认选择不同路径。
4. 工具调用方式：主流程强制调用确定性工具；追问场景允许 LLM 在受控工具集合中选择工具。
5. 人工确认：金额字段、计费周期、业务组字段、敏感导出、高风险治理建议都可以用 interrupt / human-in-the-loop 暂停并等待确认。
6. 持久化和恢复：通过 checkpoint 保存当前节点和 state，支持用户中断后继续同一个 run_id。
7. 错误处理：文件解析失败、字段识别不确定、RAG 未命中、模型调用失败、数据库超时等情况可以走不同 fallback 或重试边。
8. 子图：字段识别、费用分析、异常检测、RAG、报告生成、追问钻取可以拆成独立 subgraph。
9. 模型分层：字段识别可用便宜模型；报告生成和复杂归因用强模型；金额计算节点不使用 LLM。
10. 可观测和评估：每个节点输入、输出、耗时、错误、工具调用、token、RAG 引用都可以进入 trace，用 golden cases 回归比较。

建议第一版图结构：

Start → parse_file → infer_schema → validate_schema → 条件判断是否需要字段确认 → human_confirm_schema → normalize_records → aggregate_cost → calculate_trend → detect_anomalies → retrieve_policy → generate_report → End。

追问流程建议：

User question → classify_intent → drill_down / aggregate_cost / retrieve_policy / export_report → answer_followup → End。

---

## 21. Agent 协作设计

### 21.1 推荐协作模式

本项目推荐“Supervisor + 专家 Agent + 受控工具 + 共享状态”的模式，而不是多个 Agent 自由聊天。

核心角色：

1. Supervisor Agent：理解用户意图、创建 run_id、控制流程、路由任务、汇总最终结果。
2. Schema Agent：识别字段映射、判断字段置信度、提出需要人工确认的字段。
3. Analysis Agent：组织费用汇总、排行、趋势、环比分析，调用确定性计算工具。
4. Policy Agent：从 RAG 规则库检索成本中心规则、标签规范、预算阈值和治理策略。
5. Report Agent：根据结构化结果生成报告。
6. Audit Agent：检查报告是否混淆事实与推断、是否编造数字、是否缺少限制说明和引用来源。

底层工具：

1. parse_bill_file。
2. infer_schema_candidates。
3. normalize_records。
4. aggregate_cost。
5. calculate_trend。
6. detect_anomalies。
7. retrieve_policy。
8. export_report。

### 21.2 协作流程

标准流程：

1. 用户上传账单。
2. Supervisor 创建 run_id。
3. Schema Agent 读取表头和样例行，输出字段映射候选。
4. 如果金额字段、周期字段、业务组字段不确定，流程暂停要求用户确认。
5. 用户确认后，Analysis Agent 调用 aggregate_cost 和 calculate_trend。
6. detect_anomalies 工具输出异常项和证据。
7. Policy Agent 根据异常项和费用结构检索公司规则。
8. Report Agent 生成结构化报告。
9. Audit Agent 校验报告。
10. Supervisor 输出最终报告或要求 Report Agent 修正。

### 21.3 协作数据格式

Agent 之间优先传结构化 JSON，不传大段自然语言。

Schema Agent 输出示例：

```json
{
  "billing_period": {
    "source_column": "计费月份",
    "confidence": 0.98,
    "needs_confirmation": false
  },
  "actual_amount": {
    "source_column": "实付金额",
    "confidence": 0.82,
    "needs_confirmation": true,
    "reason": "同时存在应付金额和实付金额，需要用户确认分析口径"
  },
  "business_group": {
    "source_column": "业务组",
    "confidence": 0.95,
    "needs_confirmation": false
  }
}
```

Analysis Agent 输出示例：

```json
{
  "total_cost": 238421.56,
  "currency": "CNY",
  "top_business_groups": [
    {
      "business_group": "A组",
      "amount": 98421.12,
      "ratio": 0.4128
    }
  ],
  "calculation_source": "aggregate_cost_tool",
  "run_id": "run_20260529_001"
}
```

Anomaly 工具输出示例：

```json
{
  "anomalies": [
    {
      "type": "cost_spike",
      "business_group": "A组",
      "current_amount": 98421.12,
      "previous_amount": 61200.00,
      "change_ratio": 0.6088,
      "evidence": "环比增长 60.88%，增长金额 37221.12",
      "severity": "high"
    }
  ]
}
```

### 21.4 协作原则

1. 不要让每个 Agent 都能调用所有工具。按职责分配工具。
2. 不要让 Agent 之间只传自然语言。必须保存结构化中间结果。
3. 不要让 LLM 做金额计算。计算必须由 pandas / SQL / 确定性工具完成。
4. 不要缺少最终审计节点。正式报告必须检查事实、推断、建议和待验证问题是否分离。
5. 所有 Agent 和工具共享 run_id，方便追踪和复盘。
6. 第一版不要过度拆分。建议先做 Supervisor、Schema、Analysis、Report 四个 Agent，异常检测先作为工具实现。

---

## 22. GitHub 参考项目观察

已检索 GitHub 上的账单、云成本、FinOps、invoice agent 相关项目。公开项目里有不少 FinOps / 云成本分析 Agent，但没有看到一个完全等同于本项目目标的“企业内部资产资源账单分析 Agent”。可参考项目如下。

### 22.1 AWS Bedrock FinOps Guidance

项目：aws-solutions-library-samples/guidance-for-cost-analysis-and-optimization-with-amazon-bedrock-agents。

地址：https://github.com/aws-solutions-library-samples/guidance-for-cost-analysis-and-optimization-with-amazon-bedrock-agents

框架：Amazon Bedrock Agents + multi-agent collaboration + AWS Lambda Action Groups + Amazon Nova + Cognito + Amplify + Cost Explorer + Trusted Advisor。

架构：

1. FinOpsSupervisorAgent：主协调 Agent，使用 `AgentCollaboration: SUPERVISOR`。
2. CostAnalysisAgent：成本分析 Agent，调用 AWS Cost Explorer，处理历史成本、当前成本、forecast、按 Service / Usage Type / Account / Region / Billing Entity 聚合。
3. CostOptimizationAgent：成本优化 Agent，调用 AWS Trusted Advisor Cost Optimization，处理闲置资源、低利用资源、RI 机会、节省建议和受影响资源。
4. Action Groups：通过 Lambda 调 AWS Cost Explorer 和 Trusted Advisor。
5. 前端：Amplify 承载 Secure Chat UI。
6. 权限：Cognito + STS + IAM。

可借鉴点：

1. Supervisor + 专家 Agent 分工。
2. 成本分析和成本优化分离。
3. Action Group 工具边界明确。
4. 强制模型不自己算账，只展示工具/API 返回的数据。
5. 使用真实成本 API，而不是让 LLM 生成数字。
6. 企业应用需要鉴权、权限、前端和部署模板。

不宜照搬点：

1. 强绑定 AWS。
2. 主要是 CloudFormation 声明式方案，不是通用代码框架。
3. 不处理 Excel / CSV 上传、企业内部业务组、成本中心、字段映射、多来源资产资源账单。
4. 通用评估、审计和字段口径治理不是主线。

### 22.2 aws-samples/sample-agentic-cost-optimizer

地址：https://github.com/aws-samples/sample-agentic-cost-optimizer

观察：项目是 AWS Samples 的 Sample Agentic Cost Optimizer，包含 docs、evals、infra、scripts 等目录，近期仍有提交。提交信息显示有 analysis agent、report agent 和 eval tests。

可借鉴点：

1. 成本优化 Agent 的工程目录结构。
2. evals 目录和 analysis/report agent 的分层。
3. infra 部署结构。
4. 成本优化和报告生成分离。

限制：偏 AWS 成本优化生态，需要进一步 clone 和运行后才能确认具体实现质量。

### 22.3 erick163/multi-agent-bigquery

地址：https://github.com/erick163/multi-agent-bigquery

观察：描述为 Multi-agent system for GCP billing analysis built with Google ADK。目录包含 agent.py、agents.py、configs 等。

可借鉴点：

1. GCP Billing + BigQuery + ADK 的账单分析路径。
2. 多 Agent 分析 BigQuery 成本数据的结构。
3. 如果后续接 GCP Billing Export，可参考其数据查询方式。

限制：项目较小，提交少，成熟度未知。

### 22.4 Cletrics/finops-agents

地址：https://github.com/Cletrics/finops-agents

观察：仓库描述为 34 FinOps specialist AI agents + 6 named-pattern playbooks，目录包含 cloud-cost、commitments、data-platforms、governance、integrations、kubernetes 等。

可借鉴点：

1. FinOps 专家角色拆分。
2. 云成本治理 playbook。
3. 成本分析、commitment、Kubernetes、数据平台、治理、集成等领域划分。

限制：更像 Agent/Playbook/Skill 资源库，不是完整账单分析应用系统。

### 22.5 alex-jb/cost-audit-agent

地址：https://github.com/alex-jb/cost-audit-agent

观察：描述为 Monthly cloud bill auditor，覆盖 Vercel、Anthropic、OpenPanel、HyperDX、Supabase、GitHub Actions 等多个 provider，定位是 dollar-tagged waste。目录包含 cost_audit_agent、tests、README.zh-CN.md、CI/security 相关配置。

可借鉴点：

1. 多 provider adapter 思路。
2. 月度账单审计和 waste finder 产品形态。
3. 测试和安全 CI。
4. SaaS / 开发工具账单审计能力。

限制：不是企业业务组资产资源账单，不包含复杂成本中心和字段映射。

---

## 23. Hermes Agent 源码可借鉴点

Hermes Agent 不是 LangGraph 实现的。它是自研 Agent runtime，核心是 `AIAgent.run_conversation` 的 tool-calling loop，加上 `model_tools.py + tools/registry.py` 的工具分发系统。

Hermes 源码中的可借鉴设计：

1. Tool Registry：每个工具自注册 schema、handler、metadata，再由统一分发器执行。
2. Tool Result 回填：模型发起 tool call，工具执行后把结构化结果回填到对话上下文。
3. 上下文压缩：长会话时不无限塞历史，而是压缩旧上下文。
4. Skills 机制：把可复用流程沉淀成技能文档，在后续任务中自动加载。
5. Memory 机制：保存跨会话偏好、环境事实和稳定知识。
6. 多入口统一 Agent loop：CLI、Gateway、Cron 都进入同一个运行时。
7. Delegation：复杂任务可以委派给隔离上下文的子 Agent。
8. Trace 思路：记录模型、工具、session、错误和执行轨迹。

本项目可借鉴但不照搬：

1. 借鉴工具注册和工具分发机制。
2. 借鉴 skills / playbook 文档化思想，用于沉淀账单规则和处理流程。
3. 借鉴 trace 和 session 记录思想。
4. 不建议用 Hermes 的通用 agent loop 作为业务主编排。企业账单分析应使用 LangGraph 或明确状态机控制流程。

---

## 24. 对本项目的最终架构建议

综合以上调研，本项目建议采用如下架构：

1. LangGraph 作为主流程编排框架。
2. FastAPI 作为业务后端。
3. React / Next.js 或 Streamlit 作为界面。
4. pandas / SQLAlchemy / SQL 作为确定性分析计算层。
5. PostgreSQL / MySQL 作为结构化存储。
6. pgvector / Qdrant / Chroma 作为 RAG 规则库。
7. Supervisor + Schema Agent + Analysis Agent + Report Agent 作为第一版 Agent 分工。
8. detect_anomalies、aggregate_cost、calculate_trend、retrieve_policy、export_report 作为受控工具。
9. Audit Agent 和 Optimization Agent 作为第二版增强。
10. golden cases + trace + run_id + report version 作为验收和审计底座。

第一版不要追求开放式自主 Agent。目标是构建一个可控、可复核、可审计、可恢复的企业级账单分析流程。
