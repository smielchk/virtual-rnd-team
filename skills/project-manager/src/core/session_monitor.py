#!/usr/bin/env python3
"""
SessionMonitor — 会话生命周期监控器

职责：
- Session 注册、轮询更新、STUCK 检测、状态持久化
- 按角色差异化超时阈值
- 重试控制（MAX_RETRIES = 1）

版本：v1.0
作者：VRT Team
日期：2026-03-18
"""
import json
import fcntl
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

from src.utils.utc_time import utc_now
from dataclasses import dataclass, field, asdict
from enum import Enum


class SessionStatus(str, Enum):
    """会话状态枚举"""
    SPAWNED = "SPAWNED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    STUCK = "STUCK"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    CANCELLED = "CANCELLED"


class FailureType(str, Enum):
    """失败类型枚举"""
    TIMEOUT = "TIMEOUT"
    TRUNCATED = "TRUNCATED"
    API_RATE_LIMIT = "API_RATE_LIMIT"
    UNKNOWN = "UNKNOWN"


class SessionEventType(str, Enum):
    """会话事件类型枚举"""
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    STUCK = "STUCK"


@dataclass
class SessionEvent:
    """状态变更事件"""
    event_type: SessionEventType
    session_id: str
    agent_id: str
    label: str
    reason: Optional[str] = None


# 按角色差异化超时阈值（秒）
STUCK_THRESHOLDS = {
    "analyst-agent": 10 * 60,      # BA: 10 分钟
    "architect-agent": 20 * 60,    # SA: 20 分钟
    "devops-agent": 40 * 60,       # Dev/QA: 40 分钟
    "_default": 30 * 60,           # 默认: 30 分钟
}

# 重试上限
MAX_RETRIES = 1

# task_summary 最大长度
MAX_TASK_SUMMARY_LENGTH = 200


class SessionMonitor:
    """
    会话生命周期监控器
    
    负责：
    - session 注册与管理
    - 状态变更与查询
    - STUCK 检测（按角色差异化阈值）
    - 重试控制
    """
    
    def __init__(self, project_root: str, logger: Optional[logging.Logger] = None):
        """
        初始化 SessionMonitor
        
        Args:
            project_root: 项目根目录路径（.staging 的父目录）
            logger: 日志记录器（可选）
        """
        self.project_root = Path(project_root)
        self.project_staging_dir = self.project_root / ".staging"
        self.project_staging_dir.mkdir(parents=True, exist_ok=True)
        
        self.registry_file = self.project_staging_dir / "session_registry.json"
        self.logger = logger or logging.getLogger(__name__)
        
        # 初始化 registry 文件（如果不存在）
        self._ensure_registry()
    
    def _empty_registry_dict(self) -> Dict[str, Any]:
        """内存中的空 registry 结构（与磁盘骨架一致）。"""
        return {
            "schema_version": "1.0",
            "project_id": self.project_staging_dir.parent.name,
            "updated_at": self._get_utc_timestamp(),
            "sessions": [],
            "statistics": {
                "total": 0,
                "running": 0,
                "completed": 0,
                "stuck": 0,
                "failed": 0,
            },
        }

    def _ensure_registry(self):
        """确保 registry 文件存在，不存在则创建骨架"""
        if not self.registry_file.exists():
            skeleton = self._empty_registry_dict()
            self._write_registry(skeleton)
            self.logger.info(f"创建 session_registry.json 骨架")
    
    def _get_utc_timestamp(self) -> str:
        """获取 ISO8601 UTC 时间戳（以 Z 结尾）"""
        return utc_now().isoformat() + "Z"
    
    def _read_registry(self) -> Dict:
        """读取 registry 文件（带文件锁）。JSON 损坏时返回空骨架并打 ERROR 日志。"""
        with open(self.registry_file, 'r', encoding='utf-8') as f:
            fcntl.flock(f, fcntl.LOCK_SH)  # 共享锁
            try:
                try:
                    data = json.load(f)
                except json.JSONDecodeError as e:
                    self.logger.error(
                        "session_registry.json 无法解析，将使用空会话列表；"
                        "请检查或从备份恢复该文件。错误: %s",
                        e,
                    )
                    data = self._empty_registry_dict()
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)  # 释放锁
        return data
    
    def _write_registry(self, data: Dict):
        """写入 registry 文件（带文件锁）"""
        data["updated_at"] = self._get_utc_timestamp()
        with open(self.registry_file, 'w', encoding='utf-8') as f:
            fcntl.flock(f, fcntl.LOCK_EX)  # 排他锁
            try:
                json.dump(data, f, indent=2, ensure_ascii=False)
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)  # 释放锁
    
    def _update_statistics(self, data: Dict) -> Dict:
        """重新计算 statistics"""
        stats = {
            "total": 0,
            "running": 0,
            "completed": 0,
            "stuck": 0,
            "failed": 0
        }
        
        for session in data.get("sessions", []):
            stats["total"] += 1
            status = session.get("status", "")
            if status in [SessionStatus.SPAWNED.value, SessionStatus.RUNNING.value]:
                stats["running"] += 1
            elif status == SessionStatus.COMPLETED.value:
                stats["completed"] += 1
            elif status == SessionStatus.STUCK.value:
                stats["stuck"] += 1
            elif status == SessionStatus.FAILED.value:
                stats["failed"] += 1
        
        data["statistics"] = stats
        return data
    
    # ── 写入 ──
    
    def register_session(
        self,
        session_id: str,
        agent_id: str,
        phase: str,
        label: str,
        task_summary: str = "",
        expected_artifacts: Optional[List[str]] = None,
        parent_id: Optional[str] = None
    ) -> Dict:
        """
        注册新 session（sessions_spawn 成功后调用）
        
        Args:
            session_id: OpenClaw session ID
            agent_id: Agent ID（analyst-agent, architect-agent, devops-agent）
            phase: 阶段（requirement, design, dev, test）
            label: 任务标签（便于人类识别）
            task_summary: 任务摘要（截断为前200字）
            expected_artifacts: 预期产出物路径列表
            parent_id: 父 session ID（用于重试链追踪）
        
        Returns:
            注册的 session 记录
        """
        # 截断 task_summary
        truncated_summary = task_summary[:MAX_TASK_SUMMARY_LENGTH] if task_summary else ""
        
        # 构建新 session 记录
        now = self._get_utc_timestamp()
        new_session = {
            "sessionId": session_id,
            "agentId": agent_id,
            "phase": phase,
            "label": label,
            "taskSummary": truncated_summary,
            "spawnedAt": now,
            "lastActivityAt": now,
            "completedAt": None,
            "status": SessionStatus.SPAWNED.value,
            "failureType": None,
            "retryCount": 0,
            "retryHistory": [],
            "expectedArtifacts": expected_artifacts or [],
            "actualArtifacts": [],
            "parentId": parent_id,
            "lastError": None
        }
        
        # 读取、添加、写入
        data = self._read_registry()
        data["sessions"].append(new_session)
        data = self._update_statistics(data)
        self._write_registry(data)
        
        self.logger.info(f"注册 session: {session_id} ({agent_id}) - {label}")
        return new_session
    
    # ── 轮询 ──
    
    def poll_and_update(self, sessions_list_result: List[Dict]) -> List[Dict]:
        """
        轮询后更新状态，返回状态变更事件列表
        
        Args:
            sessions_list_result: 从平台 sessions_list 获取的结果
        
        Returns:
            状态变更事件列表，每个事件包含：
            - event_type: COMPLETED | FAILED
            - session_id: string
            - agent_id: string
            - label: string
            - timestamp: ISO8601
            - reason: string | null
        """
        self.logger.debug(f"poll_and_update called with {len(sessions_list_result)} sessions")
        
        if not sessions_list_result:
            return []
        
        events = []
        data = self._read_registry()
        now = self._get_utc_timestamp()
        
        # 建立 sessionKey -> session 映射
        session_map = {s["sessionId"]: (i, s) for i, s in enumerate(data["sessions"])}
        
        for platform_session in sessions_list_result:
            session_key = platform_session.get("sessionKey")
            platform_status = platform_session.get("status", "").lower()
            
            if not session_key or session_key not in session_map:
                # 未匹配的 session 忽略
                continue
            
            idx, registry_session = session_map[session_key]
            old_status = registry_session.get("status")
            
            # 更新 lastActivityAt（无论状态是否变化）
            registry_session["lastActivityAt"] = now
            
            # 检测状态变化
            new_status = None
            event_type = None
            reason = None
            
            if platform_status == "completed":
                new_status = SessionStatus.COMPLETED.value
                event_type = SessionEventType.COMPLETED.value
            elif platform_status == "failed":
                new_status = SessionStatus.FAILED.value
                event_type = SessionEventType.FAILED.value
                reason = platform_session.get("error") or "Platform reported failure"
            elif platform_status == "running":
                new_status = SessionStatus.RUNNING.value
            
            # 只在状态确实变化时生成事件和更新
            if new_status and new_status != old_status:
                registry_session["status"] = new_status
                
                if event_type == SessionEventType.COMPLETED.value:
                    registry_session["completedAt"] = now
                elif event_type == SessionEventType.FAILED.value:
                    registry_session["lastError"] = reason
                    if not registry_session.get("failureType"):
                        registry_session["failureType"] = FailureType.UNKNOWN.value
                
                # 生成事件
                event = {
                    "event_type": event_type,
                    "session_id": session_key,
                    "agent_id": registry_session.get("agentId"),
                    "label": registry_session.get("label"),
                    "timestamp": now,
                    "reason": reason
                }
                events.append(event)
            
            # 更新 registry 中的 session
            data["sessions"][idx] = registry_session
        
        # 更新 statistics 和写入
        if events:
            data = self._update_statistics(data)
        self._write_registry(data)
        
        return events
    
    # ── 检测 ──
    
    def detect_stuck_sessions(self, override_default_threshold_sec: Optional[int] = None) -> List[Dict]:
        """
        检测并标记 STUCK 的 session（按角色差异化阈值）

        Args:
            override_default_threshold_sec: 若设置，仅覆盖「走默认阈值」的 session（与 CLI --timeout 一致），
                **不修改**模块全局 ``STUCK_THRESHOLDS``。

        Returns:
            被标记为 STUCK 的 session 列表
        """
        self.logger.debug("detect_stuck_sessions called")
        
        data = self._read_registry()
        now = utc_now()
        stuck_sessions = []
        
        for idx, session in enumerate(data["sessions"]):
            status = session.get("status")
            
            # 只检测 SPAWNED 和 RUNNING 状态
            if status not in [SessionStatus.SPAWNED.value, SessionStatus.RUNNING.value]:
                continue
            
            # 获取角色对应的阈值
            agent_id = session.get("agentId", "")
            threshold = self._get_stuck_threshold(agent_id, override_default_threshold_sec)
            
            # 计算 idle 时间
            last_activity_str = session.get("lastActivityAt")
            if not last_activity_str:
                continue
            
            try:
                # Python 3.10 不支持 Z 后缀，需要替换
                last_activity = datetime.fromisoformat(last_activity_str.replace("Z", "+00:00"))
                if last_activity.tzinfo:
                    last_activity = last_activity.replace(tzinfo=None)
            except (ValueError, AttributeError):
                self.logger.warning(f"无法解析时间戳: {last_activity_str}")
                continue
            
            idle_seconds = (now - last_activity).total_seconds()
            
            # 检测是否超时
            if idle_seconds > threshold:
                idle_minutes = int(idle_seconds / 60)
                threshold_minutes = int(threshold / 60)
                
                # 标记为 STUCK
                session["status"] = SessionStatus.STUCK.value
                session["failureType"] = FailureType.TIMEOUT.value
                session["lastError"] = f"STUCK: idle for {idle_minutes}min (threshold: {threshold_minutes}min)"
                
                data["sessions"][idx] = session
                stuck_sessions.append(session)
                
                self.logger.info(f"Session {session['sessionId']} 标记为 STUCK (idle {idle_minutes}min)")
        
        # 更新 statistics 和写入
        if stuck_sessions:
            data = self._update_statistics(data)
            self._write_registry(data)
        
        return stuck_sessions
    
    def _get_stuck_threshold(
        self, agent_id: str, override_default_threshold_sec: Optional[int] = None
    ) -> int:
        """获取角色的超时阈值（仅对「无匹配角色」时使用 override_default_threshold_sec）。"""
        # 尝试匹配完整 agent_id
        if agent_id in STUCK_THRESHOLDS:
            return STUCK_THRESHOLDS[agent_id]
        
        # 尝试部分匹配（例如 analyst-agent 匹配 analyst）
        for key, threshold in STUCK_THRESHOLDS.items():
            if key != "_default" and key in agent_id:
                return threshold
        
        # 使用 CLI 覆盖或模块默认（不修改全局 STUCK_THRESHOLDS）
        if override_default_threshold_sec is not None:
            return int(override_default_threshold_sec)
        return STUCK_THRESHOLDS["_default"]
    
    # ── 状态变更 ──
    
    def mark_completed(
        self,
        session_id: str,
        artifacts: Optional[List[str]] = None
    ) -> Optional[Dict]:
        """
        标记 session 为已完成
        
        Args:
            session_id: session ID
            artifacts: 实际产出物路径列表
        
        Returns:
            更新后的 session 记录，如果 session 不存在则返回 None
        """
        data = self._read_registry()
        
        # 查找该 session（从后往前找最新的）
        target_session = None
        target_index = -1
        for i in range(len(data["sessions"]) - 1, -1, -1):
            if data["sessions"][i]["sessionId"] == session_id:
                target_session = data["sessions"][i]
                target_index = i
                break
        
        if target_session is None:
            self.logger.warning(f"mark_completed: session {session_id} 不存在")
            return None
        
        # 幂等性：如果已经完成，直接返回
        if target_session["status"] == SessionStatus.COMPLETED.value:
            self.logger.debug(f"mark_completed: session {session_id} 已完成（幂等）")
            return target_session
        
        # 更新状态
        target_session["status"] = SessionStatus.COMPLETED.value
        target_session["completedAt"] = self._get_utc_timestamp()
        if artifacts:
            target_session["actualArtifacts"] = artifacts
        
        data["sessions"][target_index] = target_session
        data = self._update_statistics(data)
        self._write_registry(data)
        
        self.logger.info(f"标记完成: {session_id}")
        return target_session
    
    def mark_failed(
        self,
        session_id: str,
        failure_type: FailureType,
        reason: str
    ) -> Optional[Dict]:
        """
        标记 session 为失败
        
        Args:
            session_id: session ID
            failure_type: 失败类型
            reason: 失败原因
        
        Returns:
            更新后的 session 记录，如果 session 不存在则返回 None
        """
        data = self._read_registry()
        
        # 查找该 session（从后往前找最新的）
        target_session = None
        target_index = -1
        for i in range(len(data["sessions"]) - 1, -1, -1):
            if data["sessions"][i]["sessionId"] == session_id:
                target_session = data["sessions"][i]
                target_index = i
                break
        
        if target_session is None:
            self.logger.warning(f"mark_failed: session {session_id} 不存在")
            return None
        
        # 如果已经完成，不允许标记为失败
        if target_session["status"] == SessionStatus.COMPLETED.value:
            self.logger.warning(f"mark_failed: session {session_id} 已完成，无法标记为失败")
            return target_session
        
        # 更新状态
        target_session["status"] = SessionStatus.FAILED.value
        target_session["failureType"] = failure_type.value
        target_session["lastError"] = reason
        
        data["sessions"][target_index] = target_session
        data = self._update_statistics(data)
        self._write_registry(data)
        
        self.logger.info(f"标记失败: {session_id} - {failure_type.value} - {reason}")
        return target_session
    
    # ── 查询 ──
    
    def get_session(self, session_id: str) -> Optional[Dict]:
        """
        查询指定 session
        
        Args:
            session_id: session ID
        
        Returns:
            session 记录，如果不存在则返回 None
        """
        data = self._read_registry()
        
        # 从后往前找最新的
        for i in range(len(data["sessions"]) - 1, -1, -1):
            if data["sessions"][i]["sessionId"] == session_id:
                return data["sessions"][i]
        
        return None
    
    def get_running_sessions(self) -> List[Dict]:
        """
        获取所有运行中的 session
        
        Returns:
            运行中的 session 列表
        """
        data = self._read_registry()
        
        running = []
        for session in data["sessions"]:
            if session.get("status") in [SessionStatus.SPAWNED.value, SessionStatus.RUNNING.value]:
                running.append(session)
        
        return running
    
    def get_summary(self) -> Dict:
        """
        获取项目健康状态摘要（自动触发 STUCK 检测）。
        
        Returns:
            包含 statistics、stuck_sessions、failed_sessions 的摘要
        """
        # P2-2: 自动触发 STUCK 检测
        self.detect_stuck_sessions()
        
        data = self._read_registry()
        
        # 提取 stuck 和 failed 列表
        stuck_sessions = [
            s for s in data["sessions"]
            if s.get("status") == SessionStatus.STUCK.value
        ]
        
        failed_sessions = [
            s for s in data["sessions"]
            if s.get("status") == SessionStatus.FAILED.value
        ]
        
        return {
            "statistics": data.get("statistics", {}),
            "stuck_sessions": stuck_sessions,
            "failed_sessions": failed_sessions
        }
    
    # ── 重试 ──
    
    def can_retry(self, session_id: str) -> bool:
        """
        判断 session 是否可以重试
        
        Args:
            session_id: session ID
        
        Returns:
            True 如果可以重试，False 否则
        """
        session = self.get_session(session_id)
        
        if session is None:
            # 不存在的 session 不可重试
            return False
        
        retry_count = session.get("retryCount", 0)
        return retry_count < MAX_RETRIES
    
    def record_retry(
        self,
        old_session_id: str,
        new_session_id: str,
        reason: str
    ) -> None:
        """
        记录重试关系
        
        Args:
            old_session_id: 旧 session ID
            new_session_id: 新 session ID
            reason: 重试原因
        """
        data = self._read_registry()
        
        # 查找旧 session（从后往前找最新的）
        target_index = -1
        for i in range(len(data["sessions"]) - 1, -1, -1):
            if data["sessions"][i]["sessionId"] == old_session_id:
                target_index = i
                break
        
        if target_index == -1:
            self.logger.warning(f"record_retry: session {old_session_id} 不存在")
            return
        
        old_session = data["sessions"][target_index]
        
        # 增加 retryCount（不超过 MAX_RETRIES；损坏的大值先钳制）
        try:
            rc = int(old_session.get("retryCount", 0))
        except (TypeError, ValueError):
            rc = 0
        rc = min(rc, MAX_RETRIES)
        if rc < MAX_RETRIES:
            old_session["retryCount"] = rc + 1
        else:
            old_session["retryCount"] = rc
        
        # 更新状态为 RETRYING
        old_session["status"] = SessionStatus.RETRYING.value
        
        if not isinstance(old_session.get("retryHistory"), list):
            old_session["retryHistory"] = []
        
        # 添加到 retryHistory
        retry_entry = {
            "attempt": old_session["retryCount"],
            "reason": reason,
            "retriedAt": self._get_utc_timestamp(),
            "newSessionId": new_session_id
        }
        old_session["retryHistory"].append(retry_entry)
        
        data["sessions"][target_index] = old_session
        data = self._update_statistics(data)
        self._write_registry(data)
        
        self.logger.info(f"记录重试: {old_session_id} -> {new_session_id} ({reason})")
    
    # ── 辅助方法 ──
    
    def _update_session_field(
        self,
        session_id: str,
        field_name: str,
        field_value: Any
    ) -> None:
        """
        更新 session 的指定字段（仅供测试使用）
        
        Args:
            session_id: session ID
            field_name: 字段名
            field_value: 字段值
        """
        data = self._read_registry()
        
        # 查找该 session（从后往前找最新的）
        for i in range(len(data["sessions"]) - 1, -1, -1):
            if data["sessions"][i]["sessionId"] == session_id:
                data["sessions"][i][field_name] = field_value
                break
        
        self._write_registry(data)
