# Agent 可靠协作机制 — 文档总览

> 虚拟研发团队（VRT）Skills 工程可靠性增强方案
> 
> 版本：v1.0 | 日期：2026-03-18

---

## 文档结构

```
docs/reliability-requirements/
├── README.md                     ← 总目录（分析 + 需求合并导航）
├── analysis/                   ← 本目录：完整可靠性分析（你在这里）
│   ├── 00_index.md
│   ├── 01_PRD.md               ← 需求规格文档
│   ├── 02_architecture.md      ← 架构设计文档
│   ├── 03_implementation.md    ← 实施计划（迭代路线图）
│   ├── 04_test_cases.md        ← 测试用例（121 条）
│   ├── 07_reliability_integration_audit.md  ← 集成审计（REQ 拆分依据）
│   ├── steps/                  ← 按步骤拆分的开发文档
│   │   ├── step1_session_monitor.md     Step 1: SessionMonitor（P0, 22 条测试）
│   │   ├── step2_output_probe.md        Step 2: OutputProbe（P1, 27 条测试）
│   │   ├── step3_review_engine.md       Step 3: ReviewEngine（P0, 33 条测试）
│   │   ├── step4_cli_integration.md     Step 4: CLI 集成（P0, 16 条测试）
│   │   ├── step5_retry_dispatcher.md    Step 5: RetryDispatcher + STUCK（P1, 35 条测试）
│   │   └── step6_integration.md         Step 6: 全局集成（P0, 收尾）
│   └── …
└── requirements/               ← REQ-001～005、总览与评审（TDD 增补）
    ├── 00_requirements_overview.md
    └── REQ-*.md …
```

仓库内其他历史分析报告（若存在）仍可能在 `docs/` 根目录，例如：

```
docs/
├── tianqing_可靠性分析报告.md    ← 天清独立分析
├── claude_可靠性分析报告.md      ← Claude 深度分析
├── kiro_可靠性分析报告.md        ← Kiro 分析
├── claude_synthesis_report.md   ← Claude 综合报告
├── kiro_synthesis_report.md     ← Kiro 综合报告
├── reliability_collaboration_analysis.md  ← Cursor 分析
├── reliability_synthesis_report.md         ← Cursor 简要综合
└── system_design.md / user_manual.md      ← 现有工程文档
```

## 分析报告索引

| 报告 | 文件 | 核心贡献 |
|------|------|---------|
| **Cursor** | `reliability_collaboration_analysis.md` | 长期规划完整、降级模式定义、协议先行原则 |
| **Claude** | `claude_可靠性分析报告.md` | 完整可运行代码、审核清单详细、度量指标体系、4-Phase 路线图 |
| **Kiro** | `kiro_可靠性分析报告.md` | 模块化架构设计、按角色差异化超时、事件驱动模型、测试策略 |
| **Claude 综合** | `claude_synthesis_report.md` | 三方报告决策点对比与统一方案（推荐 3 次重试） |
| **Kiro 综合** | `kiro_synthesis_report.md` | 三方报告贡献归属、模块合并方案（推荐 1 次重试） |
| **天清** | `tianqing_可靠性分析报告.md` | PM 自身不可靠性分析、硬约束优于软协议、状态外置化 |

## 设计文档索引

| 文档 | 文件 | 说明 |
|------|------|------|
| **PRD** | `01_PRD.md` | 功能需求、非功能需求、验收标准 |
| **架构设计** | `02_architecture.md` | 模块设计、数据结构、接口、状态流转 |
| **实施计划** | `03_implementation.md` | 迭代路线图、工期估算、风险评估 |

## 核心决策记录

以下决策经过四方分析讨论后确定：

| 决策点 | 最终方案 | 理由 | 主要来源 |
|--------|---------|------|---------|
| 重试上限 | **1 次** | 保守安全，快速升级人工；2 次失败大概率是指令本身有问题 | Claude/Kiro 综合 + 天清 |
| 超时阈值 | **按角色差异化** (BA=10min, SA=20min, Dev=40min) | 不同角色合理执行时间差异大 | Kiro |
| 失败分类 | **4 类** (TIMEOUT/TRUNCATED/API_RATE_LIMIT/UNKNOWN) | 不同类型需要不同恢复策略 | Kiro |
| 审核检查 | **阻断/非阻断分级** | 阻断项必须通过，非阻断项作为质量参考 | Kiro |
| 数据结构 | **session_registry.json** | 2:1 多数，语义清晰 | 共识 |
| 审核执行 | **代码级 CLI 门禁**（天清独特贡献） | 不信任 PM 自觉性，硬约束优于软协议 | 天清 |
| 状态管理 | **workflow_state.json 扩展 + 检查点** | PM 对话记忆不可靠，状态必须外置 | 天清 |

---

_文档维护：天清 🐘 | 最后更新：2026-03-18_
