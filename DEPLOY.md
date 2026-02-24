# 🚀 Deployment Guide: Virtual R&D Team

This guide details how to rapidly deploy the **OpenClaw Virtual R&D Team** (PM, BA, SA, Dev/QA Agents) in a new environment.

## 1. Prerequisites (基础环境)

Ensure the host machine has the following tools installed:

*   **OS**: Linux or macOS
*   **Python**: 3.10+ (ensure `pip` is available)
*   **Node.js**: v18+ (required for `opencode` coding agent)
*   **Git**: Latest version
*   **GitHub CLI (`gh`)**: For GitHub interactions (optional but recommended)

```bash
# Check dependencies
python3 --version && node -v && git --version
```

## 2. Installation (安装步骤)

### Step 1: Clone Repository
Clone this repository into your OpenClaw workspace (usually `~/.openclaw/workspace`).

```bash
cd ~/.openclaw/workspace
git clone https://github.com/edward-duanhua/virtual-rnd-team.git
```

### Step 2: Link Skills (建立软链)
Use symbolic links to connect the skills to OpenClaw's loading path. This ensures any updates in the repo are immediately reflected in the agents.

```bash
cd skills

# Remove existing folders if they exist (backup if needed)
# rm -rf project-manager analyst-agent architect-agent devops-agent

# Create Symlinks
ln -s ../virtual-rnd-team/skills/project-manager project-manager
ln -s ../virtual-rnd-team/skills/analyst-agent analyst-agent
ln -s ../virtual-rnd-team/skills/architect-agent architect-agent
ln -s ../virtual-rnd-team/skills/devops-agent devops-agent
```

### Step 3: Install Dependencies (依赖安装)

**Python Dependencies (for PM Agent):**
```bash
# Install core libraries used by project-manager scripts
python3 -m pip install python-dotenv requests
```

**Node.js Dependencies (for Dev Agent/Coder):**
```bash
# Install the AI coding engine
npm install -g opencode-ai
```

## 3. Configuration (关键配置)

The agents require API tokens to function. You must configure the `.env` file.

### Step 1: Configure PM Agent
```bash
cd ~/.openclaw/workspace/skills/project-manager

# Copy template
cp .env.example .env

# Edit configuration
nano .env
```

### Step 2: Fill Required Tokens
Inside `.env`, ensure these are set:

*   **`GITCODE_TOKEN`**: Your GitCode Personal Access Token (for Issue/Repo management).
*   **`LLM_API_KEY`**: Your OpenAI/Gemini API Key (for Analyst/Architect reasoning).
*   **`GITHUB_TOKEN`**: (Optional) If managing GitHub repos.

## 4. Verification (验证)

To verify the installation, run the following command in the OpenClaw chat interface or terminal:

1.  **Check Environment**:
    ```bash
    python3 skills/project-manager/scripts/project_control.py --help
    ```
2.  **Test Connectivity**:
    ```bash
    # (Assuming .env is set)
    python3 skills/project-manager/test_gitcode_conn.py
    ```

## 5. Quick Start Script (一键部署脚本)

Save as `setup_agents.sh`:

```bash
#!/bin/bash
set -e

echo ">>> Cloning Repository..."
cd ~/.openclaw/workspace
git clone https://github.com/edward-duanhua/virtual-rnd-team.git || echo "Repo already exists, skipping clone."

echo ">>> Linking Skills..."
cd skills
for agent in project-manager analyst-agent architect-agent devops-agent; do
    if [ ! -L "$agent" ]; then
        ln -s ../virtual-rnd-team/skills/$agent $agent
        echo "Linked $agent"
    else
        echo "$agent already linked."
    fi
done

echo ">>> Installing Python Deps..."
python3 -m pip install python-dotenv requests

echo ">>> Installing Node Deps..."
npm install -g opencode-ai

echo ">>> Setup Complete! Don't forget to edit skills/project-manager/.env"
```
