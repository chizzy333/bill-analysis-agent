# Bill Analysis Agent

企业级账单分析 Agent 的 MVP 骨架。当前版本先落地计划中的确定性分析内核和最小 FastAPI 入口：

- CSV 账单解析，支持 UTF-8 BOM 和 `--` 等占位空值。
- 规则优先的字段映射候选。
- 多金额字段人工确认门闩。
- 标准化账单记录。
- 总费用、业务组、资源类型聚合。
- 单账期趋势限制说明。
- 基础异常检测：未归集业务组、标签缺失、负责人缺失。
- 报告上下文构造，包含 facts、limitations、source_manifest 和 forbidden_actions。

## 运行测试

```bash
python3 -m pytest
```

或者：

```bash
make test
```

## MySQL 落地

当前版本已经把文件元数据、数据集元数据、分析 run 和 trace 设计为 MySQL 持久化。

先安装项目依赖：

```bash
make install
```

创建数据库，例如：

```sql
CREATE DATABASE bill_analysis_agent
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;
```

设置连接环境变量，可参考 [.env.example](/Users/chenzijin/Desktop/bill-analysis-agent/.env.example)：

```bash
export BILL_DB_HOST=127.0.0.1
export BILL_DB_PORT=3306
export BILL_DB_USER=root
export BILL_DB_PASSWORD='your-password'
export BILL_DB_NAME=bill_analysis_agent
```

初始化表：

```bash
make db-init
```

## 启动 API

推荐启动方式：

```bash
make dev
```

`make dev` 会在启动前自动加载项目根目录下的 `.env`。

```bash
fastapi dev app/main.py
```

如果本地没有 `fastapi` 命令，也可以使用：

```bash
python3 -m uvicorn app.main:app --reload
```

如果你启用了 `direnv`，项目里的 [.envrc](/Users/chenzijin/Desktop/bill-analysis-agent/.envrc) 会在进入目录时自动加载 `.env`。首次进入目录后执行一次：

```bash
direnv allow
```

## API

健康检查：

```bash
curl http://127.0.0.1:8000/health
```

分析本地账单文件：

```bash
curl -X POST http://127.0.0.1:8000/analysis/file \
  -H 'Content-Type: application/json' \
  -d '{
    "file_path": "/Users/chenzijin/Desktop/bill-analysis-agent/instance_bill_detail_20260525143515_12743_6f8baeaf-f58d-4cd0-9681-50f0032143f3_0.csv",
    "amount_field": "应付金额(¥)",
    "run_id": "run_local_real_bill"
  }'
```

不传 `amount_field` 时，系统会返回 `409`，提示需要确认金额口径。这是有意设计，避免在存在官网价、优惠金额、应付金额、现金支付、信用额度支付等多个金额字段时自动给出不可复核结论。

### 上传 + run 流程

上传账单：

```bash
make upload-real
```

返回 `file_id` 和 `dataset_id` 后创建分析 run：

```bash
curl -X POST http://127.0.0.1:8000/analysis/runs \
  -H 'Content-Type: application/json' \
  -d '{
    "file_id": 1,
    "dataset_id": 1,
    "amount_field": "应付金额(¥)"
  }'
```

## 当前边界

当前版本还不是完整生产系统。它已经具备 MySQL 表结构、上传元数据、analysis_run 和 agent_trace 落地，但还没有 bill_record 全量明细入库、LangGraph 持久化、人机中断恢复、RAG、权限、导出、前端和 trace 页面。下一步应继续补 bill_record 入库、字段确认恢复和 LangGraph 主流程。
