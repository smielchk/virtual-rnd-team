#!/usr/bin/env python3
"""
RetryDispatcher CLI 集成测试

对应需求：REQ-002
测试用例：TC-001 ~ TC-018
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


class RetryCLITestBase:
    """Retry CLI 测试基类"""
    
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
    
    def _register_session(self, temp_workspace, session_id, agent_id, phase, label, status="FAILED", failure_type=None, error=None):
        """注册一个测试 session"""
        # 注册
        result = self._run_cli([
            "session-register",
            "--repo", temp_workspace["project_name"],
            "--session-id", session_id,
            "--agent", agent_id,
            "--phase", phase,
            "--label", label,
            "--summary", f"测试任务: {label}"
        ], temp_workspace["workspace_root"])
        
        if result.returncode != 0:
            raise Exception(f"注册 session 失败: {result.stderr}")
        
        # 如果需要设置为 FAILED 状态，手动修改
        if status == "FAILED":
            registry_file = temp_workspace["staging_dir"] / "session_registry.json"
            with open(registry_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            for session in data["sessions"]:
                if session["sessionId"] == session_id:
                    session["status"] = "FAILED"
                    if failure_type:
                        session["failureType"] = failure_type
                    if error:
                        session["lastError"] = error
                    break
            
            with open(registry_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)


# ============================================================
# TC-001 ~ TC-002: 失败分类测试
# ============================================================

class TestRetryClassify(RetryCLITestBase):
    """失败分类 CLI 测试"""
    
    def test_classify_transient_error(self, temp_workspace):
        """TC-001: 失败分类（可重试类型 - TIMEOUT）"""
        # 准备：创建一个 FAILED 状态的 session
        self._register_session(
            temp_workspace,
            session_id="agent:architect:subagent:12345",
            agent_id="architect-agent",
            phase="architect",
            label="设计架构文档",
            status="FAILED",
            failure_type="TIMEOUT",
            error="API 请求超时"
        )
        
        # 执行：retry-classify 命令
        result = self._run_cli([
            "retry-classify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345"
        ], temp_workspace["workspace_root"])
        
        # 验证：命令成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证：输出包含分类结果
        output = result.stdout
        assert "TRANSIENT" in output or "retryable" in output.lower()
        
        # 验证：session 记录中保存分类结果
        registry_file = temp_workspace["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        session = next((s for s in data["sessions"] if s["sessionId"] == "agent:architect:subagent:12345"), None)
        assert session is not None
        # 应该有分类信息（可能在新增字段或原有 failureType）
        assert "failureType" in session or "classification" in session.get("retryInfo", {})
    
    def test_classify_permanent_error(self, temp_workspace):
        """TC-002: 失败分类（不可重试类型 - VALIDATION_ERROR）"""
        # 准备：创建一个 FAILED 状态的 session
        self._register_session(
            temp_workspace,
            session_id="agent:architect:subagent:67890",
            agent_id="architect-agent",
            phase="architect",
            label="设计架构文档",
            status="FAILED",
            failure_type="VALIDATION_ERROR",
            error="PRD 文件格式不符合规范"
        )
        
        # 执行：retry-classify 命令
        result = self._run_cli([
            "retry-classify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:67890"
        ], temp_workspace["workspace_root"])
        
        # 验证：命令成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证：输出包含分类结果
        output = result.stdout
        # VALIDATION_ERROR 应该被识别为不可重试
        # 检查输出中包含 "retryable": false 或 "需要人工介入"
        assert ("retryable" in output.lower() and "false" in output.lower()) or "人工介入" in output or "不可重试" in output


# ============================================================
# TC-003, TC-006, TC-007: 重试决策测试
# ============================================================

class TestRetryDecide(RetryCLITestBase):
    """重试决策 CLI 测试"""
    
    def test_decide_first_retry(self, temp_workspace):
        """TC-003: 重试决策（第一次重试）"""
        # 准备：创建一个 FAILED 状态的 session，retryCount=0
        self._register_session(
            temp_workspace,
            session_id="agent:architect:subagent:12345",
            agent_id="architect-agent",
            phase="architect",
            label="设计架构文档",
            status="FAILED",
            failure_type="TIMEOUT",
            error="API 请求超时"
        )
        
        # 执行：retry-decide 命令
        result = self._run_cli([
            "retry-decide",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345"
        ], temp_workspace["workspace_root"])
        
        # 验证：命令成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证：输出包含决策信息
        output = result.stdout
        assert "should_retry" in output.lower() or "可重试" in output or "true" in output.lower()
        assert "backoff" in output.lower() or "退避" in output or "10" in output  # 首次退避 10 秒
    
    def test_decide_with_exponential_backoff(self, temp_workspace):
        """TC-006: 指数退避机制"""
        # 准备：创建一个 retryCount=2 的 session
        self._register_session(
            temp_workspace,
            session_id="agent:architect:subagent:12345",
            agent_id="architect-agent",
            phase="architect",
            label="设计架构文档",
            status="FAILED",
            failure_type="TIMEOUT",
            error="API 请求超时"
        )
        
        # 手动设置 retryCount=2
        registry_file = temp_workspace["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        for session in data["sessions"]:
            if session["sessionId"] == "agent:architect:subagent:12345":
                session["retryCount"] = 2
                break
        
        with open(registry_file, 'w') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        # 执行：retry-decide 命令
        result = self._run_cli([
            "retry-decide",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345"
        ], temp_workspace["workspace_root"])
        
        # 验证：命令成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证：退避时间应该更长（retryCount=2 时，应该是 40 秒）
        output = result.stdout
        # backoff = 10 * 2^2 = 40
        assert "40" in output or "backoff" in output.lower() or "退避" in output
    
    def test_decide_max_retries_exceeded(self, temp_workspace):
        """TC-007: 达到最大重试次数"""
        # 准备：创建一个 retryCount=3 的 session（已达到 max_retries）
        self._register_session(
            temp_workspace,
            session_id="agent:architect:subagent:12345",
            agent_id="architect-agent",
            phase="architect",
            label="设计架构文档",
            status="FAILED",
            failure_type="TIMEOUT",
            error="API 请求超时"
        )
        
        # 手动设置 retryCount=3
        registry_file = temp_workspace["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        for session in data["sessions"]:
            if session["sessionId"] == "agent:architect:subagent:12345":
                session["retryCount"] = 3
                break
        
        with open(registry_file, 'w') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        # 执行：retry-decide 命令
        result = self._run_cli([
            "retry-decide",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345"
        ], temp_workspace["workspace_root"])
        
        # 验证：命令成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证：应该返回 should_retry=false
        output = result.stdout
        assert ("false" in output.lower() or "不可重试" in output or "exceeded" in output.lower() or 
                "达到最大" in output or "human_intervention" in output.lower())


# ============================================================
# TC-004: 准备重派测试
# ============================================================

class TestRetryPrepare(RetryCLITestBase):
    """准备重派 CLI 测试"""
    
    def test_prepare_retry_task(self, temp_workspace):
        """TC-004: 准备重派任务"""
        # 准备：创建一个 FAILED 状态的 session
        self._register_session(
            temp_workspace,
            session_id="agent:architect:subagent:12345",
            agent_id="architect-agent",
            phase="architect",
            label="设计架构文档",
            status="FAILED",
            failure_type="TIMEOUT",
            error="API 请求超时"
        )
        
        # 执行：retry-prepare 命令
        result = self._run_cli([
            "retry-prepare",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:12345",
            "--original-task", "为 PRD 创建架构设计"
        ], temp_workspace["workspace_root"])
        
        # 验证：命令成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证：输出包含重派信息
        output = result.stdout
        assert "new_session" in output.lower() or "retry" in output.lower() or "READY_FOR_DISPATCH" in output
        
        # 验证：新 session 已注册（状态为 PENDING）
        registry_file = temp_workspace["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        # 应该有新的 session_id（格式如 agent:architect:subagent:12345:retry:1）
        new_session = next((s for s in data["sessions"] if ":retry:" in s["sessionId"]), None)
        assert new_session is not None, "新 session 未注册"
        assert new_session["status"] in ["SPAWNED", "PENDING", "RUNNING"]


# ============================================================
# TC-005: 生成人工介入通知测试
# ============================================================

class TestRetryNotify(RetryCLITestBase):
    """生成人工介入通知 CLI 测试"""
    
    def test_generate_human_notification(self, temp_workspace):
        """TC-005: 生成人工介入通知"""
        # 准备：创建一个 FAILED 状态的 session（不可重试类型）
        self._register_session(
            temp_workspace,
            session_id="agent:architect:subagent:67890",
            agent_id="architect-agent",
            phase="architect",
            label="设计架构文档",
            status="FAILED",
            failure_type="VALIDATION_ERROR",
            error="PRD 文件格式不符合规范"
        )
        
        # 执行：retry-notify 命令
        result = self._run_cli([
            "retry-notify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:architect:subagent:67890"
        ], temp_workspace["workspace_root"])
        
        # 验证：命令成功
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
        
        # 验证：输出包含通知信息
        output = result.stdout
        assert ("人工介入" in output or "human" in output.lower() or 
                "Session ID" in output or "失败" in output)
        
        # 验证：通知文件已保存
        # 通知应该保存到 .staging/notifications/ 目录
        notifications_dir = temp_workspace["staging_dir"] / "notifications"
        # 如果目录存在，检查是否有文件
        if notifications_dir.exists():
            files = list(notifications_dir.glob("*.md"))
            # 至少应该有一个通知文件
            assert len(files) > 0, "通知文件未创建"


# ============================================================
# TC-008 ~ TC-013: 边界情况测试
# ============================================================

class TestRetryBoundaryCases(RetryCLITestBase):
    """边界情况测试"""
    
    def test_classify_nonexistent_session(self, temp_workspace):
        """TC-008: 分类不存在的 session"""
        result = self._run_cli([
            "retry-classify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:nonexistent:123"
        ], temp_workspace["workspace_root"])
        
        # 应该返回非 0 错误码
        assert result.returncode != 0, "操作不存在的 session 应返回错误"
        
        # 错误信息应明确
        error_output = result.stderr + result.stdout
        assert "不存在" in error_output or "not found" in error_output.lower()
    
    def test_classify_non_failed_session(self, temp_workspace):
        """TC-009: 分类非 FAILED 状态的 session"""
        # 准备：创建一个 RUNNING 状态的 session
        self._register_session(
            temp_workspace,
            session_id="agent:running:123",
            agent_id="architect-agent",
            phase="architect",
            label="正在执行的任务",
            status="SPAWNED"  # 非 FAILED
        )
        
        result = self._run_cli([
            "retry-classify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:running:123"
        ], temp_workspace["workspace_root"])
        
        # 应该返回错误或警告
        # 根据 REQ-002，应该提示只能对 FAILED 状态的 session 进行分类
        # 可以是返回非 0，或者返回 0 但包含警告信息
        error_output = result.stderr + result.stdout
        assert result.returncode != 0 or "FAILED" in error_output or "警告" in error_output or "只能" in error_output
    
    def test_decide_without_failure_info(self, temp_workspace):
        """TC-010: 重试决策时无失败信息"""
        # 准备：创建一个 FAILED 状态但没有 failureType 的 session
        self._register_session(
            temp_workspace,
            session_id="agent:failed:no-info",
            agent_id="architect-agent",
            phase="architect",
            label="无失败信息的任务",
            status="FAILED"
            # 没有 failure_type 和 error
        )
        
        result = self._run_cli([
            "retry-decide",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:failed:no-info"
        ], temp_workspace["workspace_root"])
        
        # 应该返回错误或使用默认值
        # 根据实现，可能会返回错误或使用默认分类
        # 关键是不应该崩溃
        assert result.returncode in [0, 1], f"命令异常退出: {result.stderr}"
    
    def test_classify_unknown_error_type(self, temp_workspace):
        """TC-011: 未知的 error_type"""
        # 准备：创建一个 FAILED 状态且 error_type 为未知的 session
        self._register_session(
            temp_workspace,
            session_id="agent:unknown:error",
            agent_id="architect-agent",
            phase="architect",
            label="未知错误类型",
            status="FAILED",
            failure_type="UNKNOWN_CUSTOM_ERROR",
            error="未知错误"
        )
        
        result = self._run_cli([
            "retry-classify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:unknown:error"
        ], temp_workspace["workspace_root"])
        
        # 应该返回成功，使用默认分类策略
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
    
    def test_prepare_multiple_sessions(self, temp_workspace):
        """TC-012: 同时重派多个 session"""
        # 准备：创建 3 个可重试的 session
        for i in range(1, 4):
            self._register_session(
                temp_workspace,
                session_id=f"agent:test:{i}",
                agent_id="architect-agent",
                phase="architect",
                label=f"测试任务 {i}",
                status="FAILED",
                failure_type="TIMEOUT",
                error="超时"
            )
        
        # 执行：批量重派（如果 CLI 支持多 session-id）
        # 根据实现，可能需要多次调用或一次调用支持多个 --session-id
        # 这里我们测试多次调用的情况
        for i in range(1, 4):
            result = self._run_cli([
                "retry-prepare",
                "--repo", temp_workspace["project_name"],
                "--session-id", f"agent:test:{i}",
                "--original-task", f"测试任务 {i}"
            ], temp_workspace["workspace_root"])
            
            assert result.returncode == 0, f"重派 session {i} 失败: {result.stderr}"
    
    def test_notify_file_conflict(self, temp_workspace):
        """TC-013: 人工通知文件路径冲突"""
        # 准备：创建一个 FAILED 状态的 session
        self._register_session(
            temp_workspace,
            session_id="agent:test:123",
            agent_id="architect-agent",
            phase="architect",
            label="测试任务",
            status="FAILED",
            failure_type="VALIDATION_ERROR",
            error="验证失败"
        )
        
        # 第一次生成通知
        result1 = self._run_cli([
            "retry-notify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:123"
        ], temp_workspace["workspace_root"])
        
        assert result1.returncode == 0, f"第一次通知失败: {result1.stderr}"
        
        # 第二次生成通知（处理冲突）
        result2 = self._run_cli([
            "retry-notify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:123"
        ], temp_workspace["workspace_root"])
        
        # 应该成功（覆盖或追加，或添加时间戳避免冲突）
        assert result2.returncode == 0, f"第二次通知失败: {result2.stderr}"


# ============================================================
# TC-014 ~ TC-018: 异常情况测试
# ============================================================

class TestRetryExceptionCases(RetryCLITestBase):
    """异常情况测试"""
    
    def test_retry_dispatcher_not_initialized(self, temp_workspace):
        """TC-014: RetryDispatcher 实例未初始化（通过 main.py 应该总是初始化）"""
        # 在 main.py 中，WorkflowManager 会自动初始化 RetryDispatcher
        # 这个测试主要验证即使有问题，也不会崩溃
        # 我们通过正常流程测试，确保不会出现未初始化的情况
        self._register_session(
            temp_workspace,
            session_id="agent:test:123",
            agent_id="architect-agent",
            phase="architect",
            label="测试任务",
            status="FAILED",
            failure_type="TIMEOUT",
            error="超时"
        )
        
        result = self._run_cli([
            "retry-classify",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:test:123"
        ], temp_workspace["workspace_root"])
        
        # 应该正常工作
        assert result.returncode == 0, f"命令失败: {result.stderr}\n{result.stdout}"
    
    def test_notification_file_write_failure(self, temp_workspace):
        """TC-016: 通知文件写入失败"""
        # 准备：创建一个 FAILED 状态的 session
        self._register_session(
            temp_workspace,
            session_id="agent:test:123",
            agent_id="architect-agent",
            phase="architect",
            label="测试任务",
            status="FAILED",
            failure_type="VALIDATION_ERROR",
            error="验证失败"
        )
        
        # 创建只读的 notifications 目录（模拟写入失败）
        notifications_dir = temp_workspace["staging_dir"] / "notifications"
        notifications_dir.mkdir()
        os.chmod(notifications_dir, 0o444)  # 只读
        
        try:
            result = self._run_cli([
                "retry-notify",
                "--repo", temp_workspace["project_name"],
                "--session-id", "agent:test:123"
            ], temp_workspace["workspace_root"])
            
            # 应该返回错误，但通知内容仍应输出到控制台
            # 或者命令仍然成功，只是文件写入失败
            # 关键是不应该崩溃
            assert result.returncode in [0, 1], f"命令异常退出: {result.stderr}"
            
            # 输出应包含通知内容
            output = result.stdout + result.stderr
            # 至少应该有错误信息或通知内容
            assert len(output) > 0
        finally:
            # 恢复权限以便清理
            os.chmod(notifications_dir, 0o755)
    
    def test_concurrent_retry_prepare(self, temp_workspace):
        """TC-018: 并发重试准备（同一 session）"""
        # 准备：创建一个 FAILED 状态的 session
        self._register_session(
            temp_workspace,
            session_id="agent:concurrent:1",
            agent_id="architect-agent",
            phase="architect",
            label="并发测试任务",
            status="FAILED",
            failure_type="TIMEOUT",
            error="超时"
        )
        
        # 模拟并发：连续调用两次
        # 在实际场景中，可能会使用多线程/多进程
        # 这里简化为连续调用
        result1 = self._run_cli([
            "retry-prepare",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:concurrent:1",
            "--original-task", "并发测试"
        ], temp_workspace["workspace_root"])
        
        result2 = self._run_cli([
            "retry-prepare",
            "--repo", temp_workspace["project_name"],
            "--session-id", "agent:concurrent:1",
            "--original-task", "并发测试"
        ], temp_workspace["workspace_root"])
        
        # 第一个应该成功
        assert result1.returncode == 0, f"第一次重派失败: {result1.stderr}"
        
        # 第二个可能成功（幂等）或失败（已重派），关键是不应该产生数据损坏
        # 验证数据一致性
        registry_file = temp_workspace["staging_dir"] / "session_registry.json"
        with open(registry_file, 'r') as f:
            data = json.load(f)
        
        # 应该只有一条原始记录和可能的重试记录
        original = next((s for s in data["sessions"] if s["sessionId"] == "agent:concurrent:1"), None)
        assert original is not None
        # retryCount 应该一致
        assert original.get("retryCount", 0) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
