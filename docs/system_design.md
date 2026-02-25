# Virtual R&D Team System Design (Hardened Edition)

## 1. Introduction
This document defines the technical architecture and engineering standards for the Virtual R&D Team. It ensures end-to-end consistency, physical isolation, and data integrity across multi-agent orchestration.

## 2. Core Architecture: Project-Local Isolation
Every project is a self-contained entity. All assets, metadata, and staging areas are strictly locked within the project's absolute path.

### 2.1 Base Workspace Root
`/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/${PROJECT_NAME}/`

### 2.2 Standard Directory Structure (Mandatory)
| Path | Responsibility | Owner |
| :--- | :--- | :--- |
| `docs/specs/` | Product Requirement Documents (PRD) | Analyst (BA) |
| `docs/design/` | System Architecture & API Designs | Architect (SA) |
| `docs/reviews/` | Audit Logs & Persistent Review History | PM / SA / QA |
| `src/` | Production Source Code | Developer (Dev) |
| `tests/` | Automated Test Suites | QA Agent |
| `.staging/` | Hidden Secure Buffer & Workflow Metadata | Workflow Manager |

## 3. Data Integrity & Concurrency Control
To prevent "Async Blackholes" and race conditions, the following mechanisms are enforced at the code level:

### 3.1 SHA-256 Checksum Fingerprinting
- **Submission**: Every artifact submitted by an agent generates a SHA-256 hash stored in `.staging/workflow_state.json`.
- **Sidecar Files**: A `.sha256` file is created next to the physical artifact in staging.
- **Verification**: The PM Agent performs a mandatory integrity check (hash comparison) before any deployment or approval.

### 3.2 File-Level Concurrency Locking
- **Exclusive Access**: `WorkflowManager` uses `fcntl.flock` (LOCK_EX) for all write operations on project state files.
- **Consistency**: Prevents state corruption during simultaneous artifact submissions from multiple sub-agents.

## 4. Quality Gate Lifecycle (E2E Flow)
1. **Requirement**: BA writes to `docs/specs/`.
2. **Design**: SA reads `docs/specs/`, writes blueprint to `.staging/`.
3. **Approval (Design)**: PM verifies SHA-256 and deploys to `docs/design/`.
4. **Development**: Coder reads `docs/design/`, writes source to `.staging/`.
5. **Review & Test**: SA performs CR and QA performs testing; results logged to `docs/reviews/`.
6. **Final Approval**: PM verifies SHA-256 + QA_PASS + CR_PASS, then deploys to `src/`.

## 5. Review Persistence (Context Continuity)
- **History Logs**: Every decision (Approve/Reject) is appended to `docs/reviews/history_[feature].md`.
- **Knowledge Transfer**: Subsequent agents must read the history file to understand prior technical decisions and prevent regression in design choices.

---
**Status**: ACTIVE & HARDENED
**Version**: 3.5.0 (Absolute Path & Concurrency Lock)
**Authority**: Manager Old K
