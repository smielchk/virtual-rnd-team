# Virtual R&D Team

An intelligent, Multi-Agent System (MAS) for end-to-end software development.

## 📂 Skills (Agents)

| Skill | Role | Description |
|---|---|---|
| **`skills/project-manager`** | **PM (Manager)** | Hub & Spoke controller. Manages repo, issues, and orchestrates other agents. |
| **`skills/analyst-agent`** | **BA (Analyst)** | Translates raw ideas into structured PRDs, User Stories, and Specs. |
| **`skills/architect-agent`** | **SA (Architect)** | Designs API specs, Database Schemas (ER), and Logic Flow (Sequence Diagrams). |
| **`skills/devops-agent`** | **Dev/QA (Engineer)** | Integrated AI-IDE (`opencode`) for coding and testing. Handles Git Ops. |

## 🚀 Usage

This repository is designed to be loaded into **OpenClaw**. Each folder in `skills/` represents a distinct capability set.

### Workflow
1. **PM** initializes project.
2. **PM** spawns **Analyst** to draft requirements.
3. **PM** spawns **Architect** to design system.
4. **PM** imports tasks to Issue Tracker (GitCode/GitHub).
5. **PM** spawns **Dev** to implement features.
