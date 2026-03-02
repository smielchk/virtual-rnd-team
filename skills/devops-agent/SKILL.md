---
name: devops
description: "End-to-end project management: environment setup, AI-powered smart sync, core git ops, and complex deployment (Docker/uv) with AI-IDE (opencode) integration."
---

# DevOps Agent Skill

## 1. Environment & Identity (Self-Healing)
- **Identity Check**: If `git config user.name` is missing, ask user: "I need your name and email for Git commits."
- **Auth**: If `gh auth status` fails, guide user to run `gh auth login`.
- **Tool Detection**: 
    - **Python**: Check for `python3-venv`, `pip`, and `uv`. **CRITICAL: If it's a Python project, prioritize using `uv` for package management (`uv run`, `uv add`, etc.).**
    - **Docker**: Check for `docker` AND `docker-compose`.
    - **AI-IDE**: Check for `opencode`. Install via `npm i -g opencode-ai` if missing.

## 2. Smart Sync & AI-IDE (opencode)
- **AI-Native IDE**: **CRITICAL** - For complex code maintenance, refactoring, or feature implementation, prefer using `opencode run`.
    - **Enforcing Requirements**: When invoking `opencode`, you MUST instruct it to read the `.staging/` BA and SA documents first, and write comprehensive tests.
    - Refer to [reference/OPENCODE_RECIPES.md](reference/OPENCODE_RECIPES.md) for strict prompt templates.
- **Security Scrub**: **CRITICAL** - Before any `git add` or `commit`, run `python3 scripts/safety_scrub.py .` to scan for hardcoded credentials. Force move them to `.env`.
- **Semantic Commits**: Analyze `git diff --cached` and generate messages based on [reference/GIT_CONVENTIONS.md](reference/GIT_CONVENTIONS.md).

## 3. Core Git Operations
- **Status**: `git status -sb`.
- **Sync**: `git pull --rebase origin $(git branch --show-current)`.
- **Auto-Push**: Automated `git add` -> `commit` -> `git push`.

## 4. Deployment Intelligence (README-First)
**CRITICAL**: Before running/deploying, ALWAYS read `README.md`.
- **Strategy Selection**: Identify if it's `uv run`, `npm start`, or `docker compose`.
- **Docker Strategy**: Prefer `docker compose` (V2).

## 5. Quality & Knowledge
- **Test-Driven Guarantee**: You must ensure comprehensive test cases (including End-to-End and Unit Tests) are written and passed to guarantee the new feature.
- **Incremental Regression**: In existing projects, always run existing tests in `tests/` to ensure new code does not break or affect old functionalities. All test cases MUST pass.
- **Traceability**: The implementation must strictly fulfill the original requirements provided by the BA/SA.
- **Doc Maintenance**: After fixing environment issues or adding deployment methods, update the project's `README.md` to save the knowledge.

## 6. Incremental Development Guidelines
- **Context First**: **CRITICAL** - Before development or modifying code, carefully read the BA (Business Analyst) and SA (System Architect) documents (usually in `.staging/` or `docs/`) to ensure the implementation strictly matches the requirements. Then read the existing implementation in `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/src/`.
- **Atomic Changes**: Prefer minimal changes that achieve the goal without destabilizing legacy logic.
- **Staging Requirement**: Modified files MUST be saved to `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/.staging/` as complete, ready-to-run files. Do not submit partial diffs.
- **Complex Workflows**: Refer to [reference/DEVELOPMENT_WORKFLOW.md](reference/DEVELOPMENT_WORKFLOW.md) for detailed development SOPs.

## 7. Demo & User Acceptance Preview (MR Hard Gate)
Before merging code (MR) or executing `promote_all_verified`, you MUST follow this sequence:
1. **Reporting & Docs**: Run `bash scripts/pre_mr_check.sh`. Do NOT hand-write markdown test reports. You must capture the STDOUT of this script and present it to the user. Ensure `README.md` and `user_manual.md` are completely generated or updated.
2. **Local Service Start**: Spin up the local service (e.g., `npm run dev`, `uv run`, or `docker-compose up -d`) in the background.
3. **Effect Display (Headless Fallback)**: Provide the user with the local access URL or terminal output to visually verify the functionality. **CRITICAL: If developing a GUI application in a headless server environment (no $DISPLAY), you MUST write a separate CLI demo script (e.g., `demo_cli.py`) or use `xvfb-run` to prove the underlying logic is connected and working.**
4. **User Confirmation Gate**: Explicitly ask the user "Please review the test report and the demo. Does this meet the requirements for creating a Merge Request (MR)?" (测试报告已出，效果如展示，请审核确认是否提MR？). 
5. **Final Execution**: **ONLY AFTER** the user's explicit approval should the code be merged/pushed, an MR created, or the PM signaled to execute `promote_all_verified`.

## Bundled Resources
- **Scripts**:
  - `scripts/safety_scrub.py`: Scans for leaked secrets.
  - `scripts/pre_mr_check.sh`: Automated script to validate test runs and doc updates before MR.
- **References**:
  - `reference/GIT_CONVENTIONS.md`: Commit and branching standards.
  - `reference/OPENCODE_RECIPES.md`: AI-IDE best practices.
  - `reference/DEVELOPMENT_WORKFLOW.md`: Advanced development and code integration SOP.
