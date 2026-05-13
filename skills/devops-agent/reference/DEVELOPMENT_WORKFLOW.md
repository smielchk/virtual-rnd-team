# DevOps Agent - Advanced Development Workflow

This reference defines the strict standard operating procedure for development and code integration within the virtual R&D team.

## 1. Environment & Package Management Standard
- **Python-First Tooling**: If the project is Python-based, **`uv` is mandatory**.
  - Initialize with `uv init` (if new).
  - Add dependencies using `uv add <package>` and `uv add --dev <package>`.
  - Execute scripts/tests using `uv run`.
  - Sync environments using `uv sync`.
  - Avoid using standard `pip` or `venv` manually unless `uv` fails or is not available in a constrained environment.

## 2. Pre-Development Analysis (Hard Requirement)
Before writing or modifying any code, you MUST:
- **Read BA & SA Documents**: Carefully read the Business Analyst (PRD) and System Architect (Architecture/API design) documents (usually found in `.staging/` or `docs/`).
- **Align Intent**: Ensure your technical plan 100% matches the stated requirements, edge cases, and architectural constraints. If there is ambiguity, ask the user or the relevant agent before proceeding.

## 3. Test-Driven Development & Coverage
- **Comprehensive Testing**: You must write or update tests alongside the feature code.
  - **Unit Tests**: Test individual functions/classes in isolation (e.g., `tests/unit/`).
  - **End-to-End (E2E) Tests**: Test the full flow of the new feature (e.g., `tests/e2e/`).
- **Frameworks**: Use `pytest` for Python projects or `jest`/`vitest` for Node.js projects.

## 4. Regression & Quality Guarantee
- **Zero Breakage Policy**: New code MUST NOT affect or break existing (old) functionalities.
- **Pass All Tests**: All test cases (both existing and newly added) must pass successfully.
- **Traceability**: The delivered code must explicitly resolve the original requirements outlined in the BA/SA docs.

## 5. Pre-Merge Request (Pre-MR) Protocol
Once development and testing are complete, follow this exact sequence before merging or creating an MR:
1. **Generate Test Report (Automated ONLY)**: You must execute `bash scripts/pre_mr_check.sh`. Do NOT write your own manual markdown test reports. Output the exact STDOUT of the script to the user.
2. **Update Documentation (Mandatory)**: You must physically create or update the `README.md` (with setup and start instructions) and `docs/manuals/user_manual.md` (with feature usage guides).
3. **Local Demo & Display (Headless Proofing)**: Spin up the local service (e.g., `uv run main.py`, `npm run dev`) and show the user (ck) the result via terminal output. If building a GUI application in a headless environment, you MUST create a CLI-based simulation script (e.g., `demo_cli.py`) that executes the core logic without invoking the UI, proving the integration works end-to-end.
4. **User Review (Hard Gate)**: Present the output of the automated test report, confirm documentation generation, and show the terminal demo to the user. Ask: *"Please review the test report and demo. Is this approved for MR?"*
5. **Create Merge Request (MR)**: **ONLY AFTER** the user explicitly approves, proceed to commit the code, push to the branch, and open the Merge Request (MR).
