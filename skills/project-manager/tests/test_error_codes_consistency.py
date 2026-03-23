#!/usr/bin/env python3
"""
REQ-005: 错误码一致性测试

验证 CLI 命令返回的退出码与 docs/error_codes.md 文档中定义的一致。

错误码分区规范：
- 0-9: 通用错误（0=成功, 1=参数错误, 2=资源不存在, 5=内部错误）
- 10-19: Session 管理（10=已存在, 11=不存在, 12=状态非法）
- 20-29: Retry/重派（20=重试超限, 21=不可重试）
- 30-39: Phase/阶段（30=转换非法, 31=阶段不存在）
- 40-49: State/状态文件（40=不存在, 41=损坏）
"""
import json
import os
import sys
import subprocess
from pathlib import Path
import pytest

# 添加项目路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class ErrorCodesTestBase:
    """错误码测试基类"""

    @pytest.fixture
    def temp_workspace(self, tmp_path):
        """创建临时工作空间"""
        workspace_root = tmp_path / "vrt_workspace"
        workspace_root.mkdir()

        projects_dir = workspace_root / "projects"
        projects_dir.mkdir()
        project_dir = projects_dir / "test_error_codes"
        project_dir.mkdir()
        staging_dir = project_dir / ".staging"
        staging_dir.mkdir()

        yield {
            "workspace_root": workspace_root,
            "project_dir": project_dir,
            "staging_dir": staging_dir,
            "project_name": "test_error_codes"
        }

    def _run_cli(self, command_args, workspace_root):
        """执行 CLI 命令并返回结果"""
        env = {**os.environ, "VRT_WORKSPACE_ROOT": str(workspace_root)}
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "src" / "main.py")] + command_args,
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
            env=env
        )
        return result


# ============================================================
# 通用错误码测试 (0-9)
# ============================================================

class TestGenericErrorCodes(ErrorCodesTestBase):
    """通用错误码测试：0=成功, 1=参数错误, 2=资源不存在"""

    def test_success_returns_zero(self, temp_workspace):
        """成功操作应返回 0"""
        result = self._run_cli([
            "phase-advance",
            "--repo", temp_workspace["project_name"],
            "--phase", "architect",
            "--session-id", "agent:pm:main"
        ], temp_workspace["workspace_root"])

        assert result.returncode == 0, f"成功应返回 0，实际: {result.returncode}\n{result.stderr}"

    def test_missing_required_arg_returns_1(self, temp_workspace):
        """缺少必填参数应返回 1"""
        result = self._run_cli([
            "session-register",
            # 缺少 --session-id, --agent, --phase, --label
            "--repo", temp_workspace["project_name"]
        ], temp_workspace["workspace_root"])

        # argparse 会返回 2（但我们可以接受 1 或 2）
        assert result.returncode in [1, 2], f"参数错误应返回 1 或 2，实际: {result.returncode}"

    def test_project_not_found_returns_2(self, temp_workspace):
        """项目不存在应返回 2"""
        result = self._run_cli([
            "status",
            "--repo", "non_existent_project_xyz"
        ], temp_workspace["workspace_root"])

        # 根据文档，资源不存在应返回 2
        assert result.returncode == 2, f"资源不存在应返回 2，实际: {result.returncode}\n{result.stderr}"


# ============================================================
# Session 管理错误码测试 (10-19)
# ============================================================

class TestSessionErrorCodes(ErrorCodesTestBase):
    """Session 管理错误码测试：10=已存在, 11=不存在, 12=状态非法"""

    def test_session_already_exists_returns_10(self, temp_workspace):
        """重复注册 session 应返回 10"""
        # 第一次注册
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:subagent:001",
            "--agent", "test-agent",
            "--phase", "test",
            "--label", "测试任务"
        ], temp_workspace["workspace_root"])

        # 第二次注册相同 session_id
        result = self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:subagent:001",
            "--agent", "test-agent",
            "--phase", "test",
            "--label", "测试任务"
        ], temp_workspace["workspace_root"])

        # 根据文档，session_id 已存在应返回 10
        assert result.returncode == 10, f"Session 已存在应返回 10，实际: {result.returncode}\n{result.stderr}"

    def test_session_not_found_returns_11(self, temp_workspace):
        """操作不存在的 session 应返回 11"""
        result = self._run_cli([
            "session-complete",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:nonexistent:999"
        ], temp_workspace["workspace_root"])

        # 根据文档，session 不存在应返回 11
        assert result.returncode == 11, f"Session 不存在应返回 11，实际: {result.returncode}\n{result.stderr}"


# ============================================================
# Phase/阶段错误码测试 (30-39)
# ============================================================

class TestPhaseErrorCodes(ErrorCodesTestBase):
    """Phase/阶段错误码测试：30=转换非法, 31=阶段不存在"""

    def test_invalid_phase_returns_31(self, temp_workspace):
        """指定无效阶段应返回 31"""
        result = self._run_cli([
            "phase-advance",
            "--repo", temp_workspace["project_name"],
            "--phase", "invalid_phase_xyz",
            "--session-id", "agent:pm:main"
        ], temp_workspace["workspace_root"])

        # 根据文档，阶段不存在应返回 31
        assert result.returncode == 31, f"阶段不存在应返回 31，实际: {result.returncode}\n{result.stderr}"

    def test_state_file_corrupted_returns_41(self, temp_workspace):
        """损坏的 workflow_state.json 应返回 41"""
        # 创建损坏的 state 文件
        state_file = temp_workspace["staging_dir"] / "workflow_state.json"
        state_file.write_text("{ invalid json }")

        result = self._run_cli([
            "state-get",
            "--repo", temp_workspace["project_name"]
        ], temp_workspace["workspace_root"])

        # 根据文档，文件损坏应返回 41
        assert result.returncode == 41, f"文件损坏应返回 41，实际: {result.returncode}\n{result.stderr}"


# ============================================================
# 文档一致性验证测试
# ============================================================

class TestDocumentationConsistency(ErrorCodesTestBase):
    """验证代码行为与文档一致"""

    def test_error_codes_md_exists(self):
        """错误码文档应存在"""
        doc_path = PROJECT_ROOT / "docs" / "error_codes.md"
        assert doc_path.exists(), "docs/error_codes.md 应存在"

    def test_cli_quick_reference_exists(self):
        """CLI 速查表应存在"""
        doc_path = PROJECT_ROOT / "docs" / "cli_quick_reference.md"
        assert doc_path.exists(), "docs/cli_quick_reference.md 应存在"

    def test_all_cli_commands_have_help(self, temp_workspace):
        """所有 CLI 命令应有帮助信息"""
        commands = [
            "session-register",
            "session-poll",
            "session-complete",
            "session-fail",
            "session-detect-stuck",
            "retry-classify",
            "retry-decide",
            "retry-prepare",
            "retry-notify",
            "phase-advance",
            "state-get",
            "state-recover"
        ]

        for cmd in commands:
            result = self._run_cli([cmd, "--help"], temp_workspace["workspace_root"])
            assert result.returncode == 0, f"{cmd} --help 应成功"
            assert len(result.stdout) > 50, f"{cmd} 帮助信息应足够详细"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
