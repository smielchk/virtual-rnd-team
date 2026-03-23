#!/usr/bin/env python3
"""
SessionMonitor CLI 集成测试

对应需求：REQ-001
测试用例：TC-001 ~ TC-014
"""
import json
import os
import sys
import tempfile
import shutil
import subprocess
from pathlib import Path
from datetime import datetime, timezone, timedelta
import pytest

# 添加项目路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class SessionCLITestBase:
    """CLI 测试基类"""
    
    @pytest.fixture
    def temp_workspace(self, tmp_path):
        """
        创建临时工作空间，模拟 VRT_WORKSPACE_ROOT 结构。
        WorkflowManager 会使用: VRT_WORKSPACE_ROOT/projects/<project_id>/
        """
        workspace_root = tmp_path / "vrt_workspace"
        workspace_root.mkdir()
        
        # WorkflowManager 会自动创建 projects/<project_id> 结构
        projects_dir = workspace_root / "projects"
        projects_dir.mkdir()
        project_dir = projects_dir / "test_project"
        project_dir.mkdir()
        staging_dir = project_dir / ".staging"
        staging_dir.mkdir()
        
        yield {
            "workspace_root": workspace_root,
            "project_dir": project_dir,
            "staging_dir": staging_dir,
            "project_name": "test_project"
        }
    
    def _run_cli(self, command_args, workspace_root):
        """执行 CLI 命令的辅助方法"""
        env = {**os.environ, "VRT_WORKSPACE_ROOT": str(workspace_root)}
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "src" / "main.py")] + command_args,
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
            env=env
        )
        return result


class TestSessionRegisterCLI(SessionCLITestBase):
    """TC-001: 注册子任务（基本流程）"""
    
    def test_register_session_basic(self, temp_workspace):
        """TC-001: 基本注册流程"""
        result = self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--agent", "architect-agent",
            "--phase", "architect",
            "--label", "设计架构文档",
            "--summary", "为 PRD 创建架构设计"
        ], temp_workspace["workspace_root"])
        
        # 验证命令返回成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证输出包含 session_id
        assert "agent:architect:subagent:12345" in result.stdout
        
        # 验证 session_registry.json 文件创建
        registry_file = temp_workspace["staging_dir"] / "session_registry.json"
        assert registry_file.exists(), "session_registry.json 未创建"
        
        # 验证数据结构
        with open(registry_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 找到新注册的 session
        sessions = data.get("sessions", [])
        target = next((s for s in sessions if s["sessionId"] == "agent:architect:subagent:12345"), None)
        
        assert target is not None, "Session 未找到"
        assert target["agentId"] == "architect-agent"
        assert target["phase"] == "architect"
        assert target["label"] == "设计架构文档"
        assert target["status"] == "SPAWNED"


class TestSessionPollCLI(SessionCLITestBase):
    """TC-002: 轮询更新子任务状态"""
    
    @pytest.fixture
    def temp_workspace_with_session(self, temp_workspace):
        """创建临时项目并注册一个 session"""
        # 注册 session
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--agent", "architect-agent",
            "--phase", "architect",
            "--label", "测试任务",
            "--summary", "测试摘要"
        ], temp_workspace["workspace_root"])
        
        yield temp_workspace
    
    def test_poll_session_status(self, temp_workspace_with_session):
        """TC-002: 轮询更新状态"""
        result = self._run_cli([
            "session-poll",
            "--repo", temp_workspace_with_session["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--status", "RUNNING",
            "--progress", "已完成 50%"
        ], temp_workspace_with_session["workspace_root"])
        
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证状态更新
        registry_file = temp_workspace_with_session["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        sessions = data.get("sessions", [])
        target = next((s for s in sessions if s["sessionId"] == "agent:architect:subagent:12345"), None)
        
        assert target is not None
        assert target["status"] == "RUNNING"


class TestSessionCompleteCLI(SessionCLITestBase):
    """TC-003: 标记任务完成"""
    
    @pytest.fixture
    def temp_workspace_with_running_session(self, temp_workspace):
        """创建临时项目并注册一个 RUNNING 状态的 session"""
        # 注册 session
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--agent", "architect-agent",
            "--phase", "architect",
            "--label", "测试任务",
            "--summary", "测试摘要"
        ], temp_workspace["workspace_root"])
        
        # 更新为 RUNNING
        self._run_cli([
            "session-poll",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--status", "RUNNING"
        ], temp_workspace["workspace_root"])
        
        yield temp_workspace
    
    def test_complete_session_with_artifacts(self, temp_workspace_with_running_session):
        """TC-003: 标记任务完成（带产出物）"""
        result = self._run_cli([
            "session-complete",
            "--repo", temp_workspace_with_running_session["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--artifacts", "docs/architecture/api_design.md", "docs/architecture/db_schema.md"
        ], temp_workspace_with_running_session["workspace_root"])
        
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证数据
        registry_file = temp_workspace_with_running_session["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        sessions = data.get("sessions", [])
        target = next((s for s in sessions if s["sessionId"] == "agent:architect:subagent:12345"), None)
        
        assert target is not None
        assert target["status"] == "COMPLETED"
        assert "docs/architecture/api_design.md" in target.get("actualArtifacts", [])
        assert target.get("completedAt") is not None


class TestSessionFailCLI(SessionCLITestBase):
    """TC-004: 标记任务失败"""
    
    @pytest.fixture
    def temp_workspace_with_running_session(self, temp_workspace):
        """创建临时项目并注册一个 RUNNING 状态的 session"""
        # 注册 session
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--agent", "architect-agent",
            "--phase", "architect",
            "--label", "测试任务",
            "--summary", "测试摘要"
        ], temp_workspace["workspace_root"])
        
        # 更新为 RUNNING
        self._run_cli([
            "session-poll",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--status", "RUNNING"
        ], temp_workspace["workspace_root"])
        
        yield temp_workspace
    
    def test_fail_session(self, temp_workspace_with_running_session):
        """TC-004: 标记任务失败"""
        result = self._run_cli([
            "session-fail",
            "--repo", temp_workspace_with_running_session["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--error", "未能找到 PRD 文件",
            "--error-type", "RESOURCE_NOT_FOUND"
        ], temp_workspace_with_running_session["workspace_root"])
        
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证数据
        registry_file = temp_workspace_with_running_session["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        sessions = data.get("sessions", [])
        target = next((s for s in sessions if s["sessionId"] == "agent:architect:subagent:12345"), None)
        
        assert target is not None
        assert target["status"] == "FAILED"
        assert "未能找到 PRD 文件" in target.get("lastError", "")


class TestStatusCommand(SessionCLITestBase):
    """TC-005: 查询 session 状态"""
    
    def test_status_shows_sessions(self, temp_workspace):
        """TC-005: status 命令显示 session 状态"""
        # 注册一个 session
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:001",
            "--agent", "test-agent",
            "--phase", "test",
            "--label", "测试任务",
            "--summary", "测试摘要"
        ], temp_workspace["workspace_root"])
        
        result = self._run_cli([
            "status",
            "--repo", temp_workspace["project_name"]
        ], temp_workspace["workspace_root"])
        
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证输出包含统计信息
        output = result.stdout + result.stderr
        assert "总任务" in output or "statistics" in output.lower() or "1" in output


class TestDetectStuckCLI(SessionCLITestBase):
    """TC-006: 检测 STUCK session"""
    
    @pytest.fixture
    def temp_workspace_with_old_session(self, temp_workspace):
        """创建临时项目并注册一个超时的 session"""
        # 注册 session
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:subagent:stuck",
            "--agent", "analyst-agent",
            "--phase", "requirement",
            "--label", "超时测试任务",
            "--summary", "测试 STUCK 检测"
        ], temp_workspace["workspace_root"])
        
        # 手动修改 lastActivityAt 为 2 小时前
        registry_file = temp_workspace["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        old_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat().replace("+00:00", "Z")
        for session in data["sessions"]:
            if session["sessionId"] == "agent:test:subagent:stuck":
                session["lastActivityAt"] = old_time
        
        with open(registry_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        yield temp_workspace
    
    def test_detect_stuck_sessions(self, temp_workspace_with_old_session):
        """TC-006: 检测超时 session"""
        result = self._run_cli([
            "session-detect-stuck",
            "--repo", temp_workspace_with_old_session["project_name"],
            "--timeout", "7200"  # 2 小时
        ], temp_workspace_with_old_session["workspace_root"])
        
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证 session 被标记为 STUCK
        registry_file = temp_workspace_with_old_session["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        sessions = data.get("sessions", [])
        target = next((s for s in sessions if s["sessionId"] == "agent:test:subagent:stuck"), None)
        
        assert target is not None
        assert target["status"] == "STUCK"


class TestDuplicateRegister(SessionCLITestBase):
    """TC-007: 注册已存在的 session_id"""
    
    @pytest.fixture
    def temp_workspace_with_session(self, temp_workspace):
        """创建临时项目并注册一个 session"""
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--agent", "architect-agent",
            "--phase", "architect",
            "--label", "测试任务",
            "--summary", "测试摘要"
        ], temp_workspace["workspace_root"])
        
        yield temp_workspace
    
    def test_register_duplicate_session(self, temp_workspace_with_session):
        """TC-007: 重复注册应返回错误"""
        result = self._run_cli([
            "session-register",
            "--repo", temp_workspace_with_session["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--agent", "architect-agent",
            "--phase", "architect",
            "--label", "重复注册"
        ], temp_workspace_with_session["workspace_root"])
        
        # 应该返回非 0 错误码
        assert result.returncode != 0, "重复注册应返回错误"
        
        # 错误信息应包含提示
        error_output = result.stderr + result.stdout
        assert "已存在" in error_output


class TestNonExistentSession(SessionCLITestBase):
    """TC-008: 操作不存在的 session_id"""
    
    def test_complete_nonexistent_session(self, temp_workspace):
        """TC-008: 操作不存在的 session 应返回错误"""
        result = self._run_cli([
            "session-complete",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:nonexistent:123",
            "--artifacts", "test.md"
        ], temp_workspace["workspace_root"])
        
        # 应该返回非 0 错误码
        assert result.returncode != 0, "操作不存在的 session 应返回错误"
        
        # 错误信息应包含提示
        error_output = result.stderr + result.stdout
        assert "不存在" in error_output


class TestEmptyParameter(SessionCLITestBase):
    """TC-009: 空参数注册"""
    
    def test_register_with_empty_session_id(self, temp_workspace):
        """TC-009: 空参数应返回错误"""
        result = self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "",
            "--agent", "architect-agent",
            "--phase", "architect",
            "--label", "测试"
        ], temp_workspace["workspace_root"])
        
        # 应该返回非 0 错误码
        assert result.returncode != 0, "空参数应返回错误"


class TestNoArtifactsComplete(SessionCLITestBase):
    """TC-011: 无 artifacts 完成任务"""
    
    @pytest.fixture
    def temp_workspace_with_running_session(self, temp_workspace):
        """创建临时项目并注册一个 RUNNING 状态的 session"""
        self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:123",
            "--agent", "test-agent",
            "--phase", "test",
            "--label", "测试任务",
            "--summary", "测试摘要"
        ], temp_workspace["workspace_root"])
        
        self._run_cli([
            "session-poll",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:123",
            "--status", "RUNNING"
        ], temp_workspace["workspace_root"])
        
        yield temp_workspace
    
    def test_complete_without_artifacts(self, temp_workspace_with_running_session):
        """TC-011: 允许无产出物完成"""
        result = self._run_cli([
            "session-complete",
            "--repo", temp_workspace_with_running_session["project_name"],
            "--session-id", "agent:test:123"
        ], temp_workspace_with_running_session["workspace_root"])
        
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证状态更新
        registry_file = temp_workspace_with_running_session["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        sessions = data.get("sessions", [])
        target = next((s for s in sessions if s["sessionId"] == "agent:test:123"), None)
        
        assert target is not None
        assert target["status"] == "COMPLETED"


class TestRegistryNotExist(SessionCLITestBase):
    """TC-014: session_registry.json 不存在"""
    
    @pytest.fixture
    def temp_workspace_no_registry(self, tmp_path):
        """创建临时项目，但不创建 registry 文件"""
        workspace_root = tmp_path / "vrt_workspace"
        workspace_root.mkdir()
        projects_dir = workspace_root / "projects"
        projects_dir.mkdir()
        project_dir = projects_dir / "test_project"
        project_dir.mkdir()
        staging_dir = project_dir / ".staging"
        staging_dir.mkdir()
        # 不创建 registry 文件
        
        yield {
            "workspace_root": workspace_root,
            "project_dir": project_dir,
            "staging_dir": staging_dir,
            "project_name": "test_project"
        }
    
    def test_register_creates_registry(self, temp_workspace_no_registry):
        """TC-014: 注册时应自动创建 registry 文件"""
        result = self._run_cli([
            "session-register",
            "--repo", temp_workspace_no_registry["project_name"],
            "--session-id", "agent:test:new",
            "--agent", "test-agent",
            "--phase", "test",
            "--label", "测试"
        ], temp_workspace_no_registry["workspace_root"])
        
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证文件创建
        registry_file = temp_workspace_no_registry["staging_dir"] / "session_registry.json"
        assert registry_file.exists(), "session_registry.json 应被自动创建"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
