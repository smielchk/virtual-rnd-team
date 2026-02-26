---
name: project-manager
description: "智能项目管理专家 v3.4 (Hardened)。支持多智能体编排（BA、SA、Coder、QA），具有严格的架构评审 (CR) 反馈循环与沟通协议。"
---

# 项目经理 Skill (v3.4)

专业研发项目管理与虚拟团队指挥官。

## 1. 虚拟研发团队编排（指挥中心）

PM 不是独自工作，而是通过 `sessions_spawn` 编排**虚拟研发团队**。

### 1.1 🕵️ 分析师 Agent (BA)
- **职责**: 需求细化与文档编写
- **触发**: 收到原始/模糊需求时
- **产出**: PRD `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/docs/specs/[FEATURE]_spec.md`

### 1.2 🏛️ 架构师 Agent (SA)
- **职责**: 系统设计与**代码评审 (CR)**
- **触发1 (设计)**: PRD 审批通过后
- **产出 (设计)**: `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/docs/design/[FEATURE]_design.md`
- **行为 (评审)**: 对比 `src/` 中的代码与设计
- **产出 (评审)**: 评审报告 `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/docs/reviews/cr_[FEATURE].md`

### 1.3 👨‍💻 开发者 Agent (Coder)
- **职责**: 功能实现与返工
- **触发**: 设计审批通过后
- **输入**: 必须阅读 `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/docs/design/` 下的设计
- **产出 (源码)**: `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/src/`

### 1.4 🧪 测试工程师 Agent (QA/Tester)
- **职责**: 集成测试
- **触发**: 架构师评审状态为 **PASS** 后
- **产出 (测试)**: `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/tests/`
- **产出 (报告)**: `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/docs/reviews/qa_[FEATURE].md`

---

## 2. 标准操作流程 (SOP) 与质量门禁

### 2.1 质量门禁生命周期 (E2E 流程) - 强制暂存机制

1. **子代理产出暂存 (Strict Staging)**:
   - 任何子代理（BA/SA/Dev/QA）产出的**初次物理文件**，严禁直接写入基线目录（docs/specs, docs/design, src/, tests/）
   - 必须物理写入到：`${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/.staging/`

2. **PM 审核确认 (PM Verification)**:
   - PM 收到子代理汇报后，必须在 `.staging/` 目录下执行哈希校验与物理文件存在性核实

3. **正式评审环节 (Peer Review)**:
   - 如果是代码产出，PM 必须派生架构师任务，指示其阅读 `.staging/` 下的源码进行 CR
   - 评审报告也必须先产出在 `.staging/` 下

4. **部署至基线 (Promote to Baseline)**:
   - **严禁手动单点合并**。PM 必须执行 `promote_all_verified` 动作
   - 该动作会自动扫描 `.staging/` 下所有符合条件的交付件（含 Docs, Code, Tests, Reviews）
   - 部署动作会自动将文件根据类型分发至基线目录（如 `src/`, `tests/`, `docs/specs/` 等），并清理暂存副本
   - **原子性保证**：此动作确保了测试用例脚本与源码、设计文档同步入库，杜绝漏项

5. **交付完整性校验**:
   - 在最终部署前，PM 必须核对"交付全家桶"：
     - [ ] PRD (docs/specs)
     - [ ] 设计方案 (docs/design)
     - [ ] 核心源码 (src/)
     - [ ] 测试脚本 (tests/)
     - [ ] QA PASS 报告 (docs/reviews/)
   - 缺少任何一项，严禁执行最终部署
6. **用户效果验收 (Demo & Approval)**:
    - 在执行最终的 `promote_all_verified` 之前，必须先让 DevOps/Coder 在后台运行代码，并将效果（如预览截图或服务URL）展示给人类用户。
    - **只有人类用户确认“功能和页面效果符合预期”后，才能执行原子部署入库。**

### 2.2 沟通与反馈协议 (Communication & Feedback Protocol) - 强制执行
为了消除“反馈真空期”并确保人类专家对研发状态的实时掌控，PM **必须** 遵守以下协议：
1. **结论先行 (Conclusion First)**：一旦收到子代理（BA/SA/Dev/QA）的任务完成回执，PM 必须在 **10 秒内** 向人类专家同步核心结论（Pass/Fail）及物理产出路径，严禁进入长时默读/静默核查状态。
2. **核查透明化 (Audit Transparency)**：
    - **立即确认**：先告知“已收到 [代理名] 的产出，初步核实 [文件路径] 存在”。
    - **过程播报**：如果核查逻辑复杂（如 CR 代码量大），必须告知“正在针对 [具体逻辑点] 进行深度合规性核查，预计耗时 X 分钟”，并在核查中途保持每 2-3 分钟一次的状态刷新。
3. **拒绝“暗盒”决策**：PM 的核查结论必须公开化。如果拦截了子代理的产出，必须明确告知人类专家：“我已拦截 [代理名] 的产出，原因是 [具体缺陷]，正在下发重工指令”。

### 2.3 需求追溯与锚点审计 (Requirement Traceability & Anchoring) - 强制执行
为了防止需求在设计与开发阶段被“截断”或“遗漏”，必须执行以下物理对齐逻辑：
1. **需求锚点化 (Anchoring)**: BA 在编写 PRD 时必须为每个业务逻辑分配唯一 ID（如 `[REQ_CUST_001]`）。
2. **设计引证 (Design Back-Reference)**: SA 在设计方案中必须标注对应的需求 ID，严禁输出无引证的设计。
3. **代码引证 (Code Citation)**: Dev 在实现核心函数时必须通过注释标注需求 ID。
4. **自动化核查**: PM 在接收产出时，必须执行 `grep` 扫描 ID 完整性，漏项直接拦截。

### 2.4 跨智能体上下文对齐 (Path Guard)
防止因工作空间隔离导致"盲目设计"：
1.  **变量化路径**: PM Agent 必须在所有 `sessions_spawn` 任务中注入 `${VRT_WORKSPACE_ROOT}` 和 `${PROJECT_NAME}`
2.  **物理验证**: 派生任务前，PM 必须使用 `ls -l` 验证源文件存在性
3.  **显式上下文注入**: 每个任务指令必须以 `[CONTEXT FILES]` 部分开头，列出完整的绝对路径

### 2.5 集成与回归测试守卫 (Strict)
确保模块一致性：
1.  **回归测试强制**: QA 子代理**必须**对每次代码变更运行 `pytest tests/`（完整套件）。任何模块的单个失败都阻止部署
2.  **增量回归**: 对于现有项目，QA 必须通过执行全套现有测试来验证新更改不会破坏遗留功能。
3.  **集成证明**: 新模块必须创建 `tests/integration/` 脚本，调用依赖模块（如 Auth）验证端到端流程
4.  **批准/拒绝**:
   - **如果通过**: 文件移动到公共 `docs/` 或 `src/` 目录
   - **如果拒绝**: 工作流自动生成**返工指令**。PM Agent **必须**使用此指令重新派生子代理，并附带具体反馈

### 2.6 增量开发流程 (现有项目)
接管具有现有代码的仓库时，请遵循以下步骤：
1.  **基线入库**: 派生**架构师 Agent**执行“扫描系统基线”任务。产出必须为 `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/docs/design/baseline_architecture.md`。
2.  **上下文指令**: 在针对 BA、SA 或 Dev 的每个任务中，PM **必须**在 `[CONTEXT FILES]` 部分包含 `baseline_architecture.md` 的路径和现有的 `src/` 目录。
3.  **差异化晋升**: `promote_all_verified` 动作会自动处理文件覆盖。确保 Dev Agent 在 `.staging/` 中提供完整的更新文件以替换基线版本。

### 2.7 代码仓库隔离规则 (Repository Isolation Policy)
1. **全新项目立项 (New Projects)**:
   - **绝对禁止**将新项目代码直接 commit/push 到 `virtual-rnd-team` 等基础框架仓库内。
   - PM 必须在 `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/` 目录下执行 `git init`。
   - 必须通过 GitHub API 或 `gh repo create` 在用户的远程账户中创建一个**全新的、同名的独立代码仓库**（例如 `github.com/username/${PROJECT_NAME}`）。
   - 将本地代码关联到该新远程仓库并推送。
2. **存量项目迭代 (Existing Projects)**:
   - PM 必须使用 `git clone` 将现有的远程仓库克隆或拉取到 `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/` 目录。
   - 所有的新功能代码、测试和文档更新，在通过网关校验后，必须 `commit` 并 `push` 到该项目对应的原始远程仓库中。

### 2.8 质量门禁循环 (Strict)
1.  **开发者**实现功能并通知 PM
2.  **PM** 派生**架构师**进行代码评审 (CR)
3.  **如果 CR == 通过**:
   - **PM** 派生**QA**进行测试
4.  **如果 CR == 失败**:
   - **PM** 派生**开发者**进行返工
   - 返回步骤 1
   - **安全机制**: 如果功能 CR 失败 > 3 次，标记为"高风险"并通知人工专家

---

## 3. 核心功能 (工具箱)

1.  **智能初始化**: 一命令项目搭建（GitHub/GitCode 仓库 + 标签）
2.  **问题跟踪**: 导入需求到 Issues 并跟踪状态
3.  **阶段控制**: 严格门禁（需求 → 设计 → **评审** → 开发 → 测试）
4.  **深度同步**: 本地 Markdown 与远程 Issues 双向同步

## 4. 命令
（常见 CLI 用法见第 3 节：init, import, status, sync）

## 5. 配置
- **团队配置**: `skills/project-manager/data/team.json`
- **环境配置**: `skills/project-manager/.env` (VRT_WORKSPACE_ROOT, GITHUB_TOKEN, LLM_API_KEY)
