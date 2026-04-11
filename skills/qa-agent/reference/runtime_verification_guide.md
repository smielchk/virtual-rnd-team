# 运行时验证指南（Python B/S）

> **来源**: PRD §4.5、Harness Engineering 验证金字塔
> **关联 REQ**: REQ-050 ~ REQ-055
> **适用范围**: 仅 Python B/S 架构项目（Flask / Django / FastAPI）

---

## 1. 适用条件

运行时验证（Phase B）**仅在以下条件同时满足时执行**：

1. 项目 `tech_stack` 为 `python-flask`、`python-django` 或 `python-fastapi`
2. SA 在 baseline 阶段标记项目为 Python B/S 架构
3. PM 在输入协议中传入 `runtime_config`
4. 审查级别为 **S（深度）**（L/M 级不执行运行时验证）

不满足条件时，R1/R2 维度标记为 **N/A**。

---

## 2. 前置检查

### 2.1 检测项目环境配置

按优先级检测：

| 检测文件 | 操作 |
|---------|------|
| `pyproject.toml` + `uv.lock` | `uv sync` 安装依赖 |
| `requirements.txt` | `uv venv && uv pip install -r requirements.txt` |
| 无配置文件 | `uv venv` + 根据代码推断依赖手动安装 |

### 2.2 检查端口可用性

```bash
# 检查目标端口是否被占用
lsof -i :8000 || echo "端口 8000 可用"
```

如端口被占用，尝试其他端口（8001、8080 等）。

---

## 3. 环境搭建

```bash
# Step 1: 创建隔离虚拟环境
uv venv /tmp/qa-venv-$$

# Step 2: 安装依赖（根据检测到的配置文件选择）
# 方式 A: pyproject.toml 项目
cd /tmp/qa-venv-$$ && uv sync --project [staging_path]

# 方式 B: requirements.txt 项目
uv pip install -r [staging_path]/requirements.txt

# Step 3: 数据库准备（如需要）
# SQLite: 确保项目配置指向临时数据库文件
# PostgreSQL/MySQL: 如有 Docker Compose，使用 docker compose up -d
```

---

## 4. 服务启动

```bash
# 后台启动服务（使用 runtime_config 中的 start_command）
# Flask 示例
cd [staging_path] && /tmp/qa-venv-$$/bin/python -m flask run --port 8000 &

# FastAPI 示例
cd [staging_path] && /tmp/qa-venv-$$/bin/uvicorn main:app --port 8000 &

# Django 示例
cd [staging_path] && /tmp/qa-venv-$$/bin/python manage.py runserver 8000 &

# Step 2: 等待服务就绪（端口探测）
sleep 3
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/ 2>/dev/null

# Step 3: 记录启动日志
# 服务启动失败（R1.1 FAIL）→ 阻断，不执行后续验证
```

> **R1.1 阻断规则**: 服务启动失败 = R1.1 FAIL = 阻断项，后续 R1.2-R1.7 及全部 R2 验证无法执行（REQ-054）。

---

## 5. R1 维度验证步骤

### R1.2 API 状态码验证

```bash
# 验证核心 API 端点返回预期状态码
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/health
# 预期: 200

curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:8000/api/items \
  -H "Content-Type: application/json" -d '{"name":"test"}'
# 预期: 201
```

### R1.3 数据格式验证

```bash
# 验证响应 JSON 结构符合预期
curl -s http://localhost:8000/api/items | python3 -m json.tool
# 检查字段完整性、类型正确性
```

### R1.4 页面渲染验证

```
使用 browser 工具:
1. navigate → http://localhost:8000/
2. screenshot → 检查是否白屏
3. 预期: 页面加载完成，有可见内容
```

### R1.5 核心交互路径

```
使用 browser 工具:
1. navigate → 目标页面
2. click → 按钮/链接
3. fill → 表单字段
4. screenshot → 验证交互结果
```

### R1.6 错误页面验证

```bash
# 请求不存在路由
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/nonexistent
# 预期: 404（非白屏）

# 验证错误页面有内容
curl -s http://localhost:8000/nonexistent
# 预期: 包含错误提示文本
```

### R1.7 CRUD 完整性验证

```bash
# CREATE
curl -s -X POST http://localhost:8000/api/items \
  -H "Content-Type: application/json" -d '{"name":"qa-test"}'

# READ
curl -s http://localhost:8000/api/items/1

# UPDATE
curl -s -X PUT http://localhost:8000/api/items/1 \
  -H "Content-Type: application/json" -d '{"name":"qa-test-updated"}'

# DELETE
curl -s -o /dev/null -w "%{http_code}" -X DELETE http://localhost:8000/api/items/1
```

---

## 6. R2 维度验证步骤

### R2.1 ERROR 日志过滤

```bash
# 过滤启动后日志中的 ERROR 级别条目
# 预期: 无 ERROR 条目
grep -i "ERROR" [log_file_path] || echo "无 ERROR 日志"
```

### R2.2 traceback 扫描

```bash
# 扫描未处理的异常堆栈
grep -i "Traceback\|Exception" [log_file_path] || echo "无异常堆栈"
```

### R2.3 响应延迟测量

```bash
# 测量核心请求响应时间
curl -s -o /dev/null -w "time_total: %{time_total}s\n" http://localhost:8000/api/items
# 对比 PRD 中定义的阈值（如有）
```

### R2.4 内存泄漏检测（可选）

```bash
# 连续请求前后的内存对比
ps -o pid,rss,command -p [server_pid]

# 执行 N 次请求循环
for i in $(seq 1 100); do curl -s http://localhost:8000/api/items > /dev/null; done

# 再次检查内存
ps -o pid,rss,command -p [server_pid]
# 预期: RSS 增长不明显
```

---

## 7. 清理流程

```bash
# Step 1: 停止后台服务进程
kill $(lsof -t -i :8000) 2>/dev/null

# Step 2: 等待进程退出
sleep 2

# Step 3: 删除虚拟环境
rm -rf /tmp/qa-venv-$$

# Step 4: 确认端口释放
lsof -i :8000 || echo "端口已释放"

# Step 5: 清理临时数据库（如使用 SQLite 临时文件）
rm -f /tmp/qa-test-*.db
```

---

## 8. 故障处理

| 故障 | 处理方式 |
|------|---------|
| 服务启动失败 | R1.1 FAIL → **阻断**，不执行后续验证，记录启动错误日志 |
| 端口被占用 | 尝试其他端口（8001→8080→9000），在报告中注明 |
| 依赖安装失败 | 记录缺失依赖，标记为 FAIL，报告中列出缺失列表 |
| 进程僵尸 | `kill -9 $(lsof -t -i :8000)` 强制终止 |
| venv 损坏 | `rm -rf /tmp/qa-venv-* && 重新创建` |
| 数据库连接失败 | 检查配置文件中的连接参数，记录具体错误 |
