# 可靠性需求与方案文档（总目录）

> 本目录为工程内**可靠性分析**与**集成需求（TDD）**的唯一权威存放位置；原 `docs/reliability/` 与 `docs/requirements/` 已合并至此。

**版本**：v1.0 | **整理日期**：2026-03-24

---

## 目录结构

```
docs/reliability-requirements/
├── README.md                    ← 本文件（总览与导航）
├── analysis/                    ← 完整可靠性分析（PRD / 架构 / 实施 / 测试 / 审计 / 分步设计）
│   ├── 00_index.md
│   ├── 01_PRD.md … 07_reliability_integration_audit.md
│   ├── steps/                   ← Step 1～6 分步开发说明
│   └── …
└── requirements/                ← 基于审计拆分的 REQ-001～005、评审与总览
    ├── 00_requirements_overview.md
    ├── REQ-001_*.md … REQ-005_*.md
    ├── README.md                ← 需求完成报告与统计
    ├── REVIEW_SUMMARY.md
    ├── REQ_REVIEW_MATRIX.md
    └── SA_REVIEW_ANALYSIS.md
```

---

## 阅读路径建议

| 目标 | 入口 |
|------|------|
| 快速了解方案全貌与历史决策 | `analysis/00_index.md` |
| 产品/架构/实施/测试主文档 | `analysis/01_PRD.md`～`04_test_cases.md` |
| 集成差距审计（需求拆分依据） | `analysis/07_reliability_integration_audit.md` |
| 按迭代步骤实现 | `analysis/steps/step1_session_monitor.md`～`step6_integration.md` |
| 当前待办需求与依赖、交付顺序 | `requirements/00_requirements_overview.md` |
| 分项 TDD 需求（REQ-001～005） | `requirements/REQ-00*_*.md` |
| 需求侧评审结论与矩阵 | `requirements/REVIEW_SUMMARY.md`、`REQ_REVIEW_MATRIX.md` |

---

## 文档对应关系

- **analysis**：四方讨论后的 PRD、架构、实施路线、121 条测试用例、端到端理解、原流程细节、**集成审计**等，是「为什么做、做成什么样」的完整分析。
- **requirements**：以 `07_reliability_integration_audit.md` 为输入拆分的 **REQ-001～005**（补充修改与落地跟踪），是「按需求编号开发与验收」的工作集。

审计文档与 REQ 的章节映射见 `requirements/00_requirements_overview.md` §5 与 `requirements/README.md` 中的「审计问题映射」表。

---

## 维护说明

- 新增可靠性分析材料：放在 `analysis/`，并在 `analysis/00_index.md` 中登记（若适用）。
- 新增或变更集成需求：在 `requirements/` 中维护 REQ 文档与 `00_requirements_overview.md` 状态。
- 旧路径 `docs/reliability/`、`docs/requirements/` 仅保留跳转说明（见各目录下 `README.md`），避免书签失效。

---

_整理：与仓库目录合并同步 | 请勿在旧路径下新增长文档，以免分叉。_
