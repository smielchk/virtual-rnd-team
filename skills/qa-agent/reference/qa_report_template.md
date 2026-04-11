# QA Report 模板

> **输出路径**: `.staging/reviews/qa_report.md`
> **格式**: Markdown，所有占位符用 `[ ]` 标记
> **验收判定**: PASS / CONDITIONAL_PASS / FAIL

---

## 报告元信息

```markdown
# QA 审查报告

| 字段 | 值 |
|------|-----|
| 项目名 | [项目名称] |
| 审查日期 | [YYYY-MM-DD] |
| 审查级别 | L / M / S |
| QA Agent 版本 | [版本号] |
| Code Agent commit | [commit hash，如有] |
| 审查范围 | [文件列表] |
| 审查统计 | [文件数] 文件，[总行数] 行 |

## 审查范围明细

| 文件 | 类型 | 新增行 | 修改行 | 删除行 |
|------|------|--------|--------|--------|
| [path] | [src/test/config] | [n] | [n] | [n] |
| ... | ... | ... | ... | ... |
```

---

## 审查结论总览

```markdown
## 结论总览

| 维度 | 结论 | MUST 项 | SHOULD 项 | 阻断数 |
|------|------|---------|-----------|--------|
| F - 功能正确性 | PASS / FAIL / WARN | [通过]/[总数] | [通过]/[总数] | [n] |
| Q - 代码质量 | PASS / FAIL / WARN | [通过]/[总数] | [通过]/[总数] | [n] |
| S - 安全性 | PASS / FAIL / WARN | [通过]/[总数] | [通过]/[总数] | [n] |
| A - 架构合规 | PASS / FAIL / WARN | [通过]/[总数] | [通过]/[总数] | [n] |
| R1 - 运行时验证 | N/A / PASS / FAIL / WARN | [通过]/[总数] | [通过]/[总数] | [n] |
| R2 - 日志/指标 | N/A / PASS / FAIL / WARN | [通过]/[总数] | [通过]/[总数] | [n] |

### 总体验收判定

**[PASS / CONDITIONAL_PASS / FAIL]**

判定理由：[一句话说明判定依据]
```

---

## 各维度详细审查

对每个维度使用以下格式（以 F 维度为例，Q/S/A/R1/R2 同理）：

```markdown
## [维度 F] 功能正确性

### Checklist 结论

| # | 检查项 | 级别 | 结论 | 证据 |
|---|--------|------|------|------|
| F1 | [检查项描述] | MUST | PASS/FAIL/WARN | [文件:行号 / 测试名 / 工具输出] |
| F2 | [检查项描述] | MUST | PASS/FAIL/WARN | [证据] |
| ... | ... | ... | ... | ... |

### 发现列表

| bug_id | 描述 | 严重性 | 证据 |
|--------|------|--------|------|
| F-001 | [发现描述] | CRITICAL/MAJOR/MINOR | [文件:行号] |

### 维度结论

**[PASS / FAIL / WARN]**
[结论说明]
```

---

## 回归测试

```markdown
## 回归测试

### 影响范围推断

[列出本次改动影响的模块、API endpoint、数据模型]

### 执行的测试

| 测试套件 | 测试数 | 通过 | 失败 | 跳过 |
|---------|--------|------|------|------|
| [套件名] | [n] | [n] | [n] | [n] |

### 回归结论

**[PASS / FAIL]**
[说明]
```

---

## Self-Reflection 摘要

```markdown
## Self-Reflection 摘要

| 指标 | 数值 |
|------|------|
| 原始发现数 | [n] |
| 剔除的误报数（评分=0） | [n] |
| 降级的发现数（评分1-3） | [n] |
| 最终保留的发现数（评分≥4） | [n] |
```

---

## 阻断项清单

```markdown
## 阻断项清单

> 以下 MUST 项 FAIL，必须修复后才能放行。

| # | 检查项 | root_cause | fix_suggestion | 修复优先级 |
|---|--------|-----------|----------------|-----------|
| 1 | [检查项编号+描述] | [根因分析] | [修复建议] | P0/P1/P2 |
| ... | ... | ... | ... | ... |
```

---

## 修复建议汇总

```markdown
## 修复建议汇总

| bug_id | description | severity | evidence | root_cause | fix_suggestion | confidence |
|--------|------------|----------|----------|-----------|---------------|-----------|
| F-001 | [问题描述] | CRITICAL | [文件:行号] | [根因] | [修复建议，含代码片段] | [0-10] |
| Q-003 | [问题描述] | MAJOR | [文件:行号] | [根因] | [修复建议，含代码片段] | [0-10] |
| S-002 | [问题描述] | MINOR | [文件:行号] | [根因] | [修复建议，含代码片段] | [0-10] |

### 修复建议详情

#### F-001: [问题标题]

- **severity**: CRITICAL
- **evidence**: `src/api/auth.py:42`
- **root_cause**: [根因分析，说明为什么会出现此问题]
- **fix_suggestion**:
  ```python
  # 修复前
  query = f"SELECT * FROM users WHERE id = {user_id}"
  
  # 修复后
  query = "SELECT * FROM users WHERE id = %s"
  cursor.execute(query, (user_id,))
  ```
- **confidence**: 9

#### [后续建议项...]

### 建议的修复顺序

1. [P0 项 - 阻断]
2. [P1 项 - 重要]
3. [P2 项 - 改进]
```

---

## 知识沉淀

```markdown
## 知识沉淀

### 本次触发的沉淀

| 沉淀 ID | 问题简述 | 类型 | 目标文件 |
|---------|---------|------|---------|
| [SOLUTION-xxx] | [简述] | [security/functional/performance/architecture] | docs/solutions/{type}/xxx.md |

### 更新的 CLAUDE.md 摘要

- QA Tip: [一句话规则]
```
