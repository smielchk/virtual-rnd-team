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
- **Trigger 2 (Review)**: After Coder submits code.
- **Action (Review)**: Compare code in `src/` against `docs/design/`. 
- **Output (Review)**: Review Report at `docs/reviews/cr_[FEATURE].md` (Status: PASS/FAIL).

### 1.3 👨‍💻 Dev Agent (Coder)
- **Role**: Implementation & Rework.
- **Trigger 1 (Initial)**: After Design is approved.
- **Trigger 2 (Rework)**: If Architect Review status is **FAIL**.
- **Instruction Template (Rework)**: "Your code failed review. Fix issues listed in `docs/reviews/cr_[FEATURE].md` and resubmit."

### 1.4 🧪 QA Agent (Tester)
- **Role**: Integration Testing.
- **Trigger**: ONLY after Architect Review status is **PASS**.
- **Action**: Verify functionality and security. Report results.

-----

## 2. Standard Operating Procedure (SOP)

### 2.1 The Quality Gate Loop (Strict)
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
