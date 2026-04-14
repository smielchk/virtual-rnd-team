# QA 审查报告: [FEATURE_NAME]

## 0. 元信息
- **项目**: [PROJECT_NAME]
- **PRD**: `[REQ_[FEATURE]_xxx]`
- **审查日期**: [ISO_DATE]
- **审查模式**: [Standard / Incremental]
- **审查对象**: `.staging/src/`

## 1. 需求覆盖率审计

| REQ ID | 是否实现 | 对应源码文件 | 备注 |
|--------|---------|-------------|------|
| [REQ_[FEATURE]_001] | ✅ / ❌ | src/xxx.py | ... |
| [REQ_[FEATURE]_002] | ✅ / ❌ | src/xxx.py | ... |

- **覆盖率**: X / Y (XX%)

## 2. 对抗性维度审查

### 2.1 功能正确性 (Functional Correctness)
- [ ] TC_001: ✅ PASS / ❌ FAIL
- [ ] TC_002: ✅ PASS / ❌ FAIL
- **小结**: ...

### 2.2 安全性 (Security)
- **检查项**:
  - [ ] 无硬编码密钥/凭证
  - [ ] 输入校验完备 (注入防护)
  - [ ] 权限控制正确
- **小结**: ...

### 2.3 性能与稳定性 (Performance & Stability)
- **检查项**:
  - [ ] 无明显 N+1 查询
  - [ ] 无无限循环/递归风险
  - [ ] 错误处理完备 (无裸 except)
- **小结**: ...

### 2.4 兼容性与规范 (Compatibility & Standards)
- **检查项**:
  - [ ] 代码风格一致
  - [ ] 依赖版本无冲突
  - [ ] API 契约与设计文档一致
- **小结**: ...

## 3. 缺陷清单

| BUG ID | 严重级别 | 关联 TC | 描述 | 定位文件:行 |
|--------|---------|---------|------|------------|
| BUG_001 | CRITICAL / HIGH / MEDIUM / LOW | TC_001 | ... | src/xxx.py:L42 |

## 4. 回归测试结果 (增量模式专用)

| 历史功能 | 回归结果 | 备注 |
|---------|---------|------|
| [REQ_[OLD]_xxx] | ✅ PASS / ❌ FAIL | ... |

- **结论**: 回归未引入新问题 / 发现 N 个回归缺陷

## 5. 总结与签章

- **通过测试**: X / Y
- **失败测试**: Z
- **缺陷统计**: CRITICAL: N, HIGH: N, MEDIUM: N, LOW: N
- **判定**:

<!-- 最终签章（系统晋升锁正则扫描，严禁使用其他变体）-->
- 无 CRITICAL/HIGH 缺陷且覆盖率 100%: `[QA_PASSED]`
- 存在 CRITICAL/HIGH 缺陷或覆盖率不足: `[QA_FAILED]`
