# 企业级账单分析 Agent 阶段实施计划表

生成时间：2026-05-29 14:57:25 CST

来源计划：2026-05-28-enterprise-bill-agent-implementation-plan.md

目标：基于 FastAPI、LangGraph、pandas/SQL、数据库、RAG 和前端界面，建设一个可复核、可追踪、可权限控制、可评估、可恢复的企业级账单分析 Agent。系统第一版聚焦文件上传到账单报告生成闭环，后续逐步补齐权限、RAG、追问、导出、评估、生产接入和运维能力。

核心约束：账单金额、排序、占比、环比、异常规则必须由确定性代码、SQL 或规则引擎完成；LLM 只负责意图理解、字段语义辅助、流程路由、报告表达、归因解释和追问组织。所有关键口径必须可确认，所有分析结果必须可通过 run_id 回溯。LLM 上下文必须按节点最小化构造，经过权限过滤、裁剪、脱敏和来源标注，禁止把全量账单明细或任意 SQL 结果直接放入 prompt。

---

## 一、总体阶段划分

| 阶段 | 建议周期 | 阶段目标 | 核心交付 | 是否必须上线 |
|---|---:|---|---|---|
| 阶段 0：项目准备与口径冻结 | 2-3 天 | 明确数据口径、技术骨架、验收标准和 golden cases | 架构设计、字段标准、项目骨架、测试账单样例 | 是 |
| 阶段 1：MVP 分析闭环 | 2 周 | 完成从 Excel/CSV 上传到结构化报告生成的最小闭环 | 文件解析、字段识别、人工确认、聚合、异常、报告、run_id trace | 是 |
| 阶段 2：企业增强能力 | 2-4 周 | 补齐 RAG、权限、追问、导出、评估和 trace 查看 | 规则库、权限控制、追问钻取、导出、自动化回归 | 建议上线 |
| 阶段 3：生产化与系统集成 | 4-8 周 | 接入真实企业系统与周期性运营流程 | 云账单/CMDB/监控/工单/IM/月报/预算告警 | 按场景上线 |
| 阶段 4：持续治理与智能增强 | 持续迭代 | 优化准确率、规则质量、成本归因和治理闭环 | 规则运营、模型评估、治理任务闭环、BI 集成 | 持续 |

---

## 二、阶段 0：项目准备与口径冻结

阶段目标：在写业务代码前，把账单标准 schema、金额口径、异常规则、权限边界、目录结构、测试数据和验收标准冻结下来，避免后续 Agent 做出不可复核或不可审计的结果。

建议周期：2-3 天。

| 序号 | 任务 | 关键动作 | 交付物 | 验收标准 | 依赖 | 风险与控制 |
|---:|---|---|---|---|---|---|
| 0.1 | 确认第一版业务边界 | 明确第一版只做文件上传、分析、建议和报告，不做自动资源释放、降配、预算修改、账单改写 | MVP 范围说明 | 风险动作全部标为人工确认或审批后处理 | 业务方确认 | 防止 Agent 越权执行高风险动作 |
| 0.2 | 定义标准账单 schema | 固定 billing_period、business_group、resource_type、resource_id、actual_amount、owner、tags 等标准字段 | bill_record 字段字典 | 每个字段有类型、是否必填、空值含义和示例 | 计划书第 4 节 | 严格区分数据库 NULL、空字符串、trim 后空白、空 JSON、缺少字段 |
| 0.3 | 冻结金额分析口径 | 明确默认金额字段候选优先级，以及多金额字段必须人工确认 | 金额口径文档 | 同时存在原价、应付、实付时系统不得自动继续 | 财务/成本负责人 | 避免金额结论不可复核 |
| 0.4 | 设计异常规则 v1 | 固定至少 4 类 MVP 异常：费用突增、无业务组归属、标签缺失、负责人缺失；可加重复计费和测试环境费用偏高 | ruleset_v1.yaml 或规则表设计 | 每条规则有 rule_id、条件、阈值、证据字段、severity | 标准 schema | 阈值不写死在 prompt，必须在配置或数据库中 |
| 0.5 | 准备 golden cases | 准备正常单月、字段不标准、缺业务组、多业务组、两个月环比、费用突增、重复计费、标签缺失、负责人缺失、测试环境费用高账单 | tests/fixtures/golden_cases | 至少 5 个样例可跑，建议 10 个样例齐全 | 样例账单 | golden case 必须包含人工校验结果 |
| 0.6 | 确认技术栈和目录 | FastAPI + LangGraph + pandas + SQLAlchemy + PostgreSQL/MySQL + pytest；第一版前端可用 React/Next.js 或 Streamlit | 后端/前端目录结构 | 项目可启动，依赖可安装，测试命令可运行 | 开发环境 | 不在 MVP 阶段引入过重平台能力 |
| 0.7 | 设计 trace 与 run_id | 定义 analysis_run、agent_trace、tool trace、report version 和 prompt version | trace 字段设计 | 每次分析可按 run_id 回溯输入、确认、工具、结果、错误 | 数据库设计 | 日志不能保存完整敏感账单明细 |
| 0.8 | 设计上下文工程边界 | 明确 system、tenant、run、schema、report、followup、audit、RAG 上下文分层；定义禁止进入 LLM 的数据 | context 设计说明；source_manifest 规范 | 每类 Agent 的上下文输入、预算、脱敏策略和来源标注规则明确 | 标准 schema、权限设计 | 防止全量账单、越权数据、无来源数字进入 prompt |

阶段 0 退出标准：标准 schema 已确认；金额口径规则已确认；至少 5 个 golden cases 准备完成；MVP 异常规则 v1 已冻结；上下文工程边界、source_manifest 规范和禁止进入 LLM 的数据清单已确认；项目骨架与测试命令可运行。

---

## 三、阶段 1：MVP 分析闭环

阶段目标：完成从账单文件上传到结构化报告生成的最小可交付版本。这个阶段的重点不是聊天体验，而是确定性账单分析内核、LangGraph 主流程、人工确认和 run_id trace。

建议周期：2 周。

### 1.1 任务计划表

| 序号 | 任务 | 关键动作 | 交付物 | 验收标准 | 依赖 | 优先级 |
|---:|---|---|---|---|---|---|
| 1.1 | 文件上传与元数据记录 | 支持 Excel/CSV 上传；计算文件 hash；记录上传人、租户、大小、文件类型、状态 | bill_file 表；上传 API | 上传成功后生成 file_id；重复文件可识别 hash；错误文件有明确错误码 | 阶段 0 schema | P0 |
| 1.2 | 表格解析 | 用 pandas/openpyxl/csv 解析文件；保留原始列名、样例行、行数、列数 | parse_bill_file 工具 | 正常 Excel/CSV 可解析；空文件、损坏文件、超大文件返回错误 | 文件上传 | P0 |
| 1.3 | 字段映射候选 | 规则匹配优先，LLM 辅助不确定字段；通过 build_schema_context 提供表头、样例行、字段统计和模板摘要 | infer_schema_candidates 工具；build_schema_context | 字段不标准账单可给出候选；金额冲突必须标记需要确认；LLM 不接收全量账单 | 表格解析 | P0 |
| 1.4 | 字段校验 | 校验计费周期、金额、业务组、资源类型、resource_id 等关键字段是否足够分析 | validate_schema 工具 | 缺少必需字段时不继续分析，并说明限制 | 字段映射 | P0 |
| 1.5 | 人工确认流程 | 使用 LangGraph interrupt 暂停，前端展示候选字段，用户确认后恢复同一 run_id | human_confirm_schema 节点与 API | 金额字段冲突时必须暂停；确认后继续 normalize | LangGraph 主图 | P0 |
| 1.6 | 标准化入库 | 将原始账单映射到 bill_record；处理 NULL、空字符串、空白字符串、空 JSON 和缺字段 | normalize_bill_records 工具 | 标准化记录可按 dataset_id 查询；空值类型可追踪 | 字段确认 | P0 |
| 1.7 | 费用聚合 | 按总费用、业务组、资源类型聚合金额；计算占比和排行 | aggregate_cost 工具；analysis_metric 表 | 总金额和 Excel 人工透视表一致；业务组排行一致 | 标准化入库 | P0 |
| 1.8 | 趋势与环比 | 多周期数据计算本期、上期、变化金额、变化比例；单周期不输出环比结论 | calculate_trend 工具 | 无历史数据时明确说明不能计算环比 | 聚合结果 | P1 |
| 1.9 | 基础异常检测 | 实现费用突增、无业务组归属、标签缺失、负责人缺失，建议补充重复计费 | detect_anomalies 工具；anomaly_item 表 | 异常项有 rule_id、证据、金额、severity、建议动作 | 聚合与标准化数据 | P0 |
| 1.10 | 结构化报告生成 | 通过 build_report_context 提供结构化分析结果、异常摘要、RAG 引用和限制说明；报告包含分析范围、字段完整性、总览、排行、资源拆解、趋势、异常、建议、限制 | generate_report 工具；build_report_context；report 表/文件 | 报告区分事实、推断、建议、待验证；不得编造不存在数据；关键数字有 source_manifest | 异常检测 | P0 |
| 1.11 | LangGraph 主流程 | 实现 parse_file → infer_schema → validate_schema → human_confirm → normalize → aggregate → trend → anomalies → report | agent/graph.py | 一个 run_id 可从上传跑到报告；中断后可恢复 | 工具层 | P0 |
| 1.12 | 基础 trace | 记录节点输入摘要、输出摘要、耗时、错误码、模型版本、prompt 版本、工具调用结果、context_type 和 source_manifest 摘要 | agent_trace 表 | 失败 run 可定位失败节点、上下文来源和错误原因 | LangGraph 主流程 | P0 |
| 1.15 | MVP 上下文工程 | 实现 build_schema_context、build_report_context、build_followup_context、build_audit_context 规则版、sanitize_context、enforce_context_budget | app/context/* | 字段识别、报告、追问、审计均通过 context builder 构造上下文；无全量账单明细进入 LLM | 字段映射、报告、追问 | P0 |
| 1.13 | MVP 页面 | 上传页、字段确认页、任务进度页、报告查看页、异常清单页 | 前端页面或 Streamlit 原型 | 用户可完整完成一次账单分析 | 后端 API | P1 |
| 1.14 | MVP 测试 | pytest 覆盖解析、映射、聚合、环比、异常、报告结构；golden cases 回归 | tests/ | 至少 5 个 golden cases 通过；金额误差为 0 或在小数精度范围内 | 所有 MVP 模块 | P0 |

### 1.2 MVP 里程碑

| 周期 | 里程碑 | 完成定义 |
|---|---|---|
| 第 1-2 天 | 文件上传和解析完成 | 可上传 Excel/CSV，生成 file_id 和 dataset_id，解析失败有错误码 |
| 第 3-4 天 | 字段映射和人工确认完成 | 字段候选可展示，金额口径冲突可暂停并恢复 |
| 第 5-7 天 | 标准化、聚合、环比完成 | 总费用、业务组排行、资源类型拆解可复核 |
| 第 8-9 天 | 异常检测完成 | 至少 4 类异常有证据和 severity |
| 第 10-11 天 | LangGraph 主流程和 trace 完成 | run_id 可贯穿全流程，中断恢复可用 |
| 第 12-13 天 | 报告和页面完成 | 用户可看到报告、异常清单和限制说明 |
| 第 14 天 | MVP 验收与修复 | golden cases 通过，主要错误闭环修复 |

阶段 1 退出标准：用户可以上传账单文件；系统可以识别并展示字段映射；用户可以确认费用口径；系统可以生成费用汇总、业务组排行、资源类型拆解、至少 4 类异常和结构化报告；每次分析有 run_id、基础 trace 和上下文来源摘要；字段识别、报告和追问均通过 context builder 构造上下文；至少 5 个 golden cases 通过。

---

## 四、阶段 2：企业增强能力

阶段目标：把 MVP 从“能分析”增强为“企业内部可控、可查、可追问、可导出、可评估”的系统。

建议周期：2-4 周。

| 序号 | 任务 | 关键动作 | 交付物 | 验收标准 | 依赖 | 优先级 |
|---:|---|---|---|---|---|---|
| 2.1 | RAG 规则库 v1 | 导入成本中心定义、标签规范、预算阈值、测试环境治理规则、异常排查手册 | rag_documents、retriever | 报告中制度性结论有引用来源 | MVP 报告 | P0 |
| 2.2 | 混合检索与 metadata 过滤 | 支持关键词 + 向量检索；按 tenant、业务组、文档版本、生效时间过滤 | retrieve_policy 增强 | 无权限规则不可返回；过期规则不作为有效依据 | RAG 规则库 | P0 |
| 2.3 | 权限模型 | 实现 admin、finance_admin、platform_admin、group_owner、viewer 角色 | RBAC/ABAC 权限模块 | 查询、追问、导出、RAG 都做后端权限校验 | 用户体系 | P0 |
| 2.4 | 数据范围控制 | 按业务组、成本中心、租户控制 bill_record、analysis_metric、anomaly_item 可见范围 | 权限过滤器 | group_owner 只能查看本组数据 | 权限模型 | P0 |
| 2.5 | 追问钻取 | 支持按 run_id 追问业务组、资源类型、项目、资源 ID、异常项；通过 build_followup_context 动态构造最小上下文 | followup graph；drill_down 工具；build_followup_context | 追问答案来自工具结果，不从报告文本猜；上下文经过权限过滤和脱敏 | MVP run 数据 | P0 |
| 2.6 | 导出能力 | 支持 Markdown 报告、Excel 异常清单；记录导出文件有效期和权限 | export_report 工具 | 导出内容与页面一致；无权限不可导出 | 报告与权限 | P1 |
| 2.7 | 异常规则增强 | 增加费用突降、重复计费、单价异常、测试环境费用偏高 | ruleset_v2 | 异常有规则命中证据；阈值可配置 | 标准化数据 | P1 |
| 2.8 | 报告审计 Agent | 通过 build_audit_context 检查报告是否混淆事实/推断/建议，是否缺引用，是否出现未由工具支持的数字 | Audit Agent；build_audit_context | 审计失败时要求 Report Agent 修正；审计上下文不包含原始账单明细 | 报告生成 | P1 |
| 2.9 | trace 查看页 | 展示 run 节点、工具调用、耗时、错误、模型版本、prompt 版本 | trace 页面 | 运维可定位失败节点和工具错误 | agent_trace | P1 |
| 2.10 | golden cases 扩展 | 覆盖 10 类计划书样例，增加权限拦截、RAG 引用、导出一致性、上下文预算和脱敏测试 | 自动化评估集 | CI 可跑回归，关键指标可统计；能检测越权上下文和无来源数字 | MVP 测试 | P0 |
| 2.11 | 评估指标面板 | 统计字段识别准确率、聚合误差、异常召回/误报、RAG 引用准确率、工具成功率 | eval report | 每次发布前可比较指标变化 | golden cases | P1 |
| 2.12 | 错误恢复与重试 | 文件解析失败、模型失败、数据库超时、RAG 未命中走明确 fallback | 错误处理策略 | 用户能看到可恢复动作，不出现编造结果 | 全流程 | P0 |

阶段 2 退出标准：后端权限覆盖文件、明细、聚合、追问、RAG、导出和历史 run；报告具备规则引用；追问基于 run_id、受控工具和 build_followup_context；支持 Markdown/Excel 导出；10 类 golden cases 基本齐全；trace 可用于排障并能定位上下文来源、预算裁剪和脱敏结果。

---

## 五、阶段 3：生产化与系统集成

阶段目标：把系统接入真实企业数据源和治理流程，支持周期性账单分析、跨系统归因、通知、工单和运维监控。

建议周期：4-8 周。

| 序号 | 任务 | 关键动作 | 交付物 | 验收标准 | 依赖 | 优先级 |
|---:|---|---|---|---|---|---|
| 3.1 | 数据库账单源接入 | 从内部账单库或财务系统同步账单明细 | bill source adapter | 可按账期拉取数据，保留 source trace | 数据源权限 | P0 |
| 3.2 | 云厂商账单 API 接入 | 按优先级接入华为云/AWS/GCP/Azure 或内部云账单 API | provider adapters | API 拉取结果可映射到标准 schema | 云账号授权 | P1 |
| 3.3 | CMDB/资产系统接入 | 补充资源负责人、业务组、环境、应用、生命周期信息 | asset enrichment | 异常归因可引用资产事实 | CMDB API | P0 |
| 3.4 | 监控利用率接入 | 拉取 CPU、内存、磁盘、流量等利用率，用于闲置或低效资源识别 | utilization adapter | 优化建议可区分账单事实与利用率依据 | 监控系统 | P1 |
| 3.5 | 工单系统接入 | 将异常项转为治理任务，支持负责人确认和状态回写 | ticket adapter | 高严重异常可一键生成工单，状态可追踪 | 工单系统 | P1 |
| 3.6 | 企业 IM 通知 | 支持飞书/企微/钉钉通知月报、异常摘要、待确认任务 | notification adapter | 通知包含 run_id 和可追踪链接 | IM 机器人 | P1 |
| 3.7 | 定时月报 | 支持按账期定时生成报告，失败重试和告警 | scheduler/worker | 月报自动生成，有失败告警和重跑入口 | 数据源稳定 | P0 |
| 3.8 | 预算告警 | 接入预算阈值，识别超预算、接近预算和异常增长 | budget rules | 告警有阈值、账期、业务组和证据 | 预算数据 | P1 |
| 3.9 | 多角色权限完善 | 接入 SSO/LDAP/OIDC，支持组织架构和业务组授权同步 | enterprise auth | 离职、调岗、授权变更可同步 | 企业身份系统 | P0 |
| 3.10 | 运维监控 | 监控 API 请求量、任务成功率、解析失败率、工具失败率、LLM 错误率、耗时、token、导出失败率、权限拦截 | metrics dashboard | 关键指标有告警阈值 | 部署环境 | P0 |
| 3.11 | 发布与回滚 | 支持关闭自动调度、禁用新上传、回退 prompt、回退规则、回退 RAG 索引 | release playbook | 新版本异常时可回滚且历史报告可查 | 运维流程 | P0 |

阶段 3 退出标准：至少一个真实账单源和一个资产/CMDB 数据源接入；定时月报可运行；生产权限接入企业身份体系；关键任务有监控告警；异常可进入治理流程；具备明确回滚策略。

---

## 六、阶段 4：持续治理与智能增强

阶段目标：系统上线后持续提升字段识别、异常规则、归因解释、治理建议和组织协作效率，让 Agent 从分析工具演进为成本治理运营系统。

| 序号 | 任务 | 关键动作 | 交付物 | 验收标准 | 频率 |
|---:|---|---|---|---|---|
| 4.1 | 规则运营 | 根据真实误报/漏报调整异常规则、阈值和 severity | ruleset 版本 | 每次规则变更可回溯；历史报告保留旧规则版本 | 每月 |
| 4.2 | 字段映射模板沉淀 | 将常见供应商、业务系统、财务表模板沉淀为规则 | mapping templates | 常见账单无需 LLM 即可高置信映射 | 持续 |
| 4.3 | 评估集扩充 | 将线上失败 case 脱敏加入 golden cases | eval fixtures | 发布前能覆盖历史问题 | 每次发布 |
| 4.4 | 成本归因增强 | 接入发布记录、业务流量、资源利用率、容量变更，提升归因可信度 | attribution module | 报告明确事实、推断和待验证依据 | 持续 |
| 4.5 | 治理闭环 | 跟踪建议采纳、工单完成、成本节省金额和复发情况 | governance dashboard | 能统计节省金额和治理完成率 | 每月 |
| 4.6 | BI 集成 | 将聚合指标和异常项输出到 BI 数据集 | BI dataset | 财务和业务负责人可在看板查看趋势 | 按需 |
| 4.7 | 模型与 prompt 评估 | 对 schema 推断、报告质量、RAG 引用做离线对比 | model eval report | 模型升级前后指标可比较 | 每次模型变更 |

阶段 4 退出标准：无固定退出，作为持续运营机制。关键是每次线上问题都能进入规则、测试、prompt 或工具改进闭环。

---

## 七、跨阶段关键依赖

| 依赖项 | 影响范围 | 建议处理方式 |
|---|---|---|
| 账单样例与人工校验结果 | 聚合、环比、异常、报告验收 | 阶段 0 必须准备，至少覆盖 5 个 golden cases |
| 金额口径确认 | 所有财务结论 | 多金额字段必须人工确认，确认动作写入 trace |
| 标准 schema | 数据库、工具、报告、权限 | 阶段 0 冻结 MVP 字段，后续通过 migration 扩展 |
| 权限数据 | 文件、明细、聚合、RAG、导出、上下文构造 | MVP 可先简化，阶段 2 必须后端强制校验，context builder 不能返回越权数据 |
| 规则文档 | RAG、报告制度依据、上下文引用 | 阶段 2 前完成文档收集、版本、生效时间和权限 metadata，进入 LLM 的引用必须包含 citation |
| CMDB/资产数据 | 成本归因和优化建议 | 阶段 3 接入，不应阻塞 MVP |
| 监控利用率数据 | 闲置资源和低效资源识别 | 阶段 3 接入，MVP 报告中只能标为待验证 |
| 企业身份系统 | 多角色权限和审计 | 阶段 3 接入，阶段 2 可用内部用户表模拟 |
| 上下文工程规范 | LLM 调用、追问、报告、审计 | 阶段 0 定义 context envelope、source_manifest、sanitize_context 和预算规则；MVP 必须落地 builder |

---

## 八、验收指标表

| 指标 | MVP 阶段目标 | 企业增强阶段目标 | 生产化阶段目标 |
|---|---:|---:|---:|
| 总金额聚合误差 | 0 或小数精度内 | 0 或小数精度内 | 0 或小数精度内 |
| 业务组费用聚合误差 | 0 或小数精度内 | 0 或小数精度内 | 0 或小数精度内 |
| 字段识别准确率 | >= 80% | >= 90% | >= 95%，常见模板规则优先 |
| 异常规则召回率 | 覆盖 golden cases 中 4 类异常 | 覆盖 8 类异常 | 结合真实线上 case 持续提升 |
| 异常误报率 | 人工复核可接受 | 有误报分析与规则调参机制 | 有月度规则运营机制 |
| RAG 引用准确率 | 暂不强制或基础规则引用 | 关键制度结论必须有引用 | 引用按权限、版本、生效时间过滤 |
| 权限拦截成功率 | 可简化 | 后端关键入口 100% 拦截 | 接入企业身份后持续审计 |
| 工具调用成功率 | 核心工具可跑通 | 有失败码和恢复动作 | 有监控和告警 |
| 报告结构完整率 | 默认报告结构完整 | 审计 Agent 检查 | 纳入发布评估 |
| LLM 上下文来源覆盖率 | 关键数字有 source_manifest | facts、anomaly、rag_references 均有来源 | 纳入发布评估和审计 |
| LLM 上下文越权率 | 0 | 0 | 0，纳入安全审计 |
| 全量明细入 prompt 次数 | 0 | 0 | 0，发现即阻断发布 |
| run_id 回溯能力 | 基础 trace | trace 页面可查看 | 可用于生产排障和审计 |

---

## 九、推荐开发排期

| 时间 | 工作重点 | 每日/阶段产出 |
|---|---|---|
| 第 1 周前半 | 阶段 0 + 文件解析 + 字段映射 + 上下文工程骨架 | schema、golden cases、上传解析、字段候选、app/context 骨架 |
| 第 1 周后半 | 人工确认 + 标准化 + 聚合 | interrupt/resume、bill_record、aggregate_cost |
| 第 2 周前半 | 环比 + 异常 + 报告 | calculate_trend、detect_anomalies、generate_report |
| 第 2 周后半 | LangGraph 串联 + trace + MVP 页面 + 回归 | 主流程闭环、run_id trace、MVP 验收 |
| 第 3-4 周 | RAG + 权限 + 追问 + 导出 | retrieve_policy、RBAC、followup graph、export_report |
| 第 5-6 周 | golden cases 扩展 + trace 页面 + 错误恢复 | eval report、trace UI、fallback/retry |
| 第 7 周起 | 真实数据源和企业系统接入 | 账单源 adapter、CMDB、IM、工单、定时月报 |

---

## 十、优先级建议

P0 必须先做：标准 schema、金额口径确认、golden cases、上下文工程规范、文件解析、字段映射、人工确认、标准化、聚合、异常检测、结构化报告、run_id trace、LangGraph 主流程、build_schema_context、build_report_context、sanitize_context、enforce_context_budget。

P1 紧随其后：趋势环比、MVP 页面、RAG、权限、追问、导出、trace 页面、异常规则增强、自动化回归。

P2 后续增强：云厂商 API、CMDB、监控利用率、工单、IM、定时月报、预算告警、BI 集成、治理闭环。

不建议第一版做：自动删除资源、自动降配、自动修改预算、自动修改账单归属、任意 SQL 执行、任意文件系统访问、开放式多 Agent 自由聊天。

---

## 十一、下一步执行清单

| 顺序 | 下一步 | 产出 |
|---:|---|---|
| 1 | 建立项目仓库和后端目录结构 | FastAPI + LangGraph 项目骨架 |
| 2 | 编写标准账单 schema 和数据库 migration | bill_file、bill_dataset、bill_record、analysis_run、agent_trace 等表 |
| 3 | 准备 5-10 个 golden cases | fixtures + expected JSON/CSV |
| 4 | 实现 parse_bill_file、build_schema_context 和 infer_schema_candidates | 文件解析、字段识别上下文和字段候选工具 |
| 5 | 实现人工确认 API 和 LangGraph interrupt/resume | 字段确认闭环 |
| 6 | 实现 normalize、aggregate、trend、anomaly | 确定性账单分析内核 |
| 7 | 实现 build_report_context 和 generate_report | 结构化报告，事实/推断/建议/待验证分离，关键数字有来源 |
| 8 | 串联 LangGraph 主流程 | 一个 run_id 完成全链路 |
| 9 | 补充 trace、上下文来源记录和测试 | MVP 可验收、可回溯，可验证上下文无越权、无全量明细、关键数字有来源 |
| 10 | 再进入 RAG、权限、追问和导出 | 企业增强能力 |
