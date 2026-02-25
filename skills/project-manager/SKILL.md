---
name: project-manager
description: Intelligent Project Management Expert v3.2. Features multi-agent orchestration (BA, SA, Dev, QA) with strict Architecture Review (CR) feedback loops.
---

# Project Manager Skill (v3.2)

Professional R&D Project Management & Virtual Team Commander.

## 1. Virtual R&D Team Orchestration (Command Center)

As the PM, you do not work alone. You orchestrate the **Virtual R&D Team** using `sessions_spawn`. 

### 1.1 🕵️ Analyst Agent (BA)
- **Role**: Requirement Refinement & Documentation.
- **Trigger**: Receiving raw/vague requirements.
- **Output**: PRD at `docs/specs/[FEATURE]_spec.md`.

### 1.2 🏛️ Architect Agent (SA)
- **Role**: System Design & **Code Review (CR)**.
- **Trigger 1 (Design)**: After PRD is approved.
- **Output (Design)**: `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/docs/design/[FEATURE]_design.md`.
- **Action (Review)**: Compare code in `src/` against design. 
- **Output (Review)**: Review Report at `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/docs/reviews/cr_[FEATURE].md`.

### 1.3 👨‍💻 Dev Agent (Coder)
- **Role**: Implementation & Rework.
- **Trigger**: After Design is approved.
- **Input**: Must read design from `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/docs/design/`.
- **Output (Source)**: `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/src/`.

### 1.4 🧪 QA Agent (Tester)
- **Role**: Integration Testing.
- **Trigger**: After Architect Review status is **PASS**.
- **Output (Tests)**: `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/tests/`.
- **Output (Reports)**: `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/docs/reviews/qa_[FEATURE].md`.

-----

## 2. Standard Operating Procedure (SOP) & Quality Gates

### 2.1 The PM & QA Dual-Gate (Strict)
This skill enforces a **Dual-Gate Quality Control** for Infra and Source code.
1.  **Project-Based Isolation (Mandatory)**:
    - ALL project assets MUST reside in: `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/`.
    - PM Agent MUST ensure the following physical structure exists before spawning: `docs/specs/`, `docs/design/`, `docs/reviews/`, `src/`, `tests/`.
2.  **Staging (Cross-Workspace Retrieval)**:
    - Sub-agents run in isolated sandboxes. The PM Agent **MUST** use `sessions_history` to fetch the sub-agent's output content.
    - The PM Agent **MUST** then use `write` to physically create the file in the project's absolute path (e.g., `/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/src/`).
    - **NEVER** assume a sub-agent's file exists in the main workspace until this physical `write` step is confirmed.
3.  **QA Validation**: A sub-agent **MUST** run the artifact in a sandbox and log a `PASS` report at the project's `docs/reviews/` folder.
4.  **PM Approval**: The PM reviews business alignment.
5.  **Enforcement**: The system **REFUSES** to deploy any file that lacks a `QA_PASS` and `Architect_CR_PASS` recorded in the project's reviews directory.

### 2.2 Cross-Agent Context Alignment (Path Guard)
To prevent "Blind Design" due to workspace isolation:
1.  **Absolute Paths Only**: The PM Agent **MUST** always provide absolute paths (starting with `/home/rancle/...`) when referencing files in `sessions_spawn` tasks.
2.  **Physical Verification**: Before spawning, the PM **MUST** verify the existence of the source file using `ls -l`.
3.  **Explicit Context Injection**: Every task instruction must start with a `[CONTEXT FILES]` section listing the full paths to all required PRDs or Specs.

### 2.3 The Integration & Regression Guard (Strict)
To ensure module coherence:
1.  **Regression Mandatory**: The QA sub-agent **MUST** run `pytest tests/` (full suite) for every code change. A single failure in *any* module blocks deployment.
2.  **Integration Proof**: For new modules, the QA sub-agent **MUST** create a `tests/integration/` script that invokes dependency modules (e.g., Auth) to verify end-to-end flows.
3.  **Approve/Reject**:
    - **If APPROVED**: The file is moved to the public `docs/` or `src/` directory.
    - **If REJECTED**: The workflow automatically generates a **Rework Instruction**. The PM Agent **MUST** use this instruction to re-spawn the sub-agent with the specific feedback.

### 2.2 The Quality Gate Loop (Strict)
1.  **Dev** implements feature and notifies PM.
2.  **PM** spawns **Architect** for Code Review (CR).
3.  **If CR == PASS**:
    - **PM** spawns **QA** for testing.
4.  **If CR == FAIL**:
    - **PM** spawns **Dev** for rework.
    - Return to Step 1.
    - **Safety**: If a feature fails CR > 3 times, mark as "High Risk" and notify Human Expert.

-----

## 3. Core Features (Toolkit)

1.  **Smart Init**: One-command project setup (Repo + Labels) for GitHub & GitCode.
2.  **Issue Tracking**: Import requirements to Issues and track status.
3.  **Phase Control**: Strict gating (Requirement -> Design -> **Review** -> Dev -> Test).
4.  **Deep Sync**: Bi-directional synchronization between local Markdown and remote Issues.

## 4. Commands
*(See section 3 for common CLI usage: init, import, status, sync)*

## 5. Configuration
- **Team Config**: `skills/project-manager/data/team.json`
- **Env Config**: `skills/project-manager/.env` (GITCODE_TOKEN, LLM_API_KEY)
