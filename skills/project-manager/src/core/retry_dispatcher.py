#!/usr/bin/env python3
"""
RetryDispatcher — 失败重派调度器

职责：
- 失败分类（TRUNCATED、API_RATE_LIMIT、TIMEOUT、UNKNOWN）
- 重试决策（基于 MAX_RETRIES）
- 增强指令构建
- 人工介入通知

版本：v1.0
作者：VRT Team
日期：2026-03-19
"""
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from datetime import datetime

from .session_monitor import (
    SessionMonitor,
    SessionStatus,
    FailureType,
    MAX_RETRIES
)


@dataclass
class RetryDecision:
    """重派决策"""
    should_retry: bool
    backoff_seconds: int
    enhanced_task: str        # 增强后的任务指令（包含失败原因、特别提示）
    reason: str               # 决策原因说明


# 重派发指令模板
RETRY_TASK_TEMPLATE = """【重试任务 - 第 {attempt} 次尝试】

上次执行因 [{failure_type}] 未完成。

【失败原因】
- {specific_reason}

【上次已完成的产出】
{completed_artifacts}

{extra_hint}

【本次指令】
请从断点继续或重新开始，避免重复已完成部分。

【原始任务】
{original_task}
"""

# 人工介入通知模板
HUMAN_NOTIFICATION_TEMPLATE = """🚨 【流程挂起】子任务重试超限

项目：{project_name}
阶段：{phase}
子 Agent：{agent_id}
任务标签：{label}

失败历史：
{failure_history}

请人类专家介入处理：
1. 手动检查子 Agent 执行日志
2. 调整任务指令后重新派发
3. 或取消当前任务，跳过该阶段
"""

# 截断检测关键词
TRUNCATION_MARKERS = ["[TRUNCATED]", "... [输出被截断]", "... [截断]",
                      "Output truncated", "响应被截断"]

# API 限流检测关键词
RATE_LIMIT_PATTERNS = ["rate limit", "429", "too many requests"]

# 文件内容最小长度（字节）
MIN_CONTENT_LENGTH = 200

# 指数退避秒数上限（避免 retry_count 极大时数值爆炸）
MAX_BACKOFF_SECONDS = 300


class RetryDispatcher:
    """
    失败重派调度器。
    负责失败分类、重试决策、增强指令构建、人工通知。
    """
    
    MAX_RETRIES = MAX_RETRIES  # 与 SessionMonitor.MAX_RETRIES 保持一致

    @staticmethod
    def backoff_seconds_for_retry(retry_count: int) -> int:
        """
        指数退避秒数：min(10 * 2^retry_count, MAX_BACKOFF_SECONDS)（与 REQ-002、CLI retry-decide 一致）。
        retry_count 为当前已重试次数（0 表示首次重派前等待 10s）。
        """
        rc = max(0, int(retry_count))
        return min(10 * (2 ** rc), MAX_BACKOFF_SECONDS)
    
    def __init__(self, session_monitor: SessionMonitor, logger: Optional[logging.Logger] = None):
        """
        初始化 RetryDispatcher
        
        Args:
            session_monitor: SessionMonitor 实例
            logger: 日志记录器（可选）
        """
        self.session_monitor = session_monitor
        self.logger = logger or logging.getLogger(__name__)
    
    def classify_failure(self, output: str = None, session_id: str = None) -> str:
        """
        分类失败原因 → 返回 FailureType value (str)
        
        优先级：
        1. 已有 failureType（从 session 记录读取）→ 直接返回
        2. API 限流 → API_RATE_LIMIT
        3. 截断 → TRUNCATED
        4. 默认 → TIMEOUT
        
        截断判定：
        - 末尾 100 字符含截断标记
        - 代码块未闭合（``` 数量奇数）
        - 文件内容过短（< 200 字节）
        
        Args:
            output: 输出内容（可选）
            session_id: session ID（可选，用于读取已有 failureType）
        
        Returns:
            FailureType 的值（字符串）
        """
        # 1. 优先使用已有的 failureType
        if session_id:
            session = self.session_monitor.get_session(session_id)
            if session and session.get("failureType"):
                return session["failureType"]
        
        # 2. 检测 API 限流
        if output:
            output_lower = output.lower()
            for pattern in RATE_LIMIT_PATTERNS:
                if pattern.lower() in output_lower:
                    self.logger.debug(f"检测到 API 限流: {pattern}")
                    return FailureType.API_RATE_LIMIT.value
            
            # 3. 检测截断
            # 3.1 末尾 100 字符含截断标记
            last_100 = output[-100:] if len(output) > 100 else output
            for marker in TRUNCATION_MARKERS:
                if marker in last_100:
                    self.logger.debug(f"检测到截断标记: {marker}")
                    return FailureType.TRUNCATED.value
            
            # 3.2 代码块未闭合（``` 数量奇数）
            code_block_count = output.count("```")
            if code_block_count > 0 and code_block_count % 2 == 1:
                self.logger.debug("检测到代码块未闭合")
                return FailureType.TRUNCATED.value
            
            # 3.3 文件内容过短
            if len(output) < MIN_CONTENT_LENGTH:
                self.logger.debug(f"内容过短: {len(output)} 字节")
                return FailureType.TRUNCATED.value
        
        # 4. 默认返回 TIMEOUT
        return FailureType.TIMEOUT.value
    
    def should_retry(self, session_id: str) -> Tuple[bool, str]:
        """
        判断是否应该重试。
        
        Args:
            session_id: session ID
        
        Returns:
            (should_retry, reason)
            - retryCount < MAX_RETRIES → (True, "尚有重试机会")
            - retryCount >= MAX_RETRIES → (False, "已达到最大重试次数")
            - session 不存在 → (False, "Session 不存在")
        """
        session = self.session_monitor.get_session(session_id)
        
        if session is None:
            return (False, "Session 不存在")
        
        retry_count = session.get("retryCount", 0)
        
        if retry_count < self.MAX_RETRIES:
            return (True, "尚有重试机会")
        else:
            return (False, "已达到最大重试次数")
    
    def prepare_retry(self, session_id: str, original_task: str,
                      output: str = None) -> RetryDecision:
        """
        准备重派决策。
        
        流程：
        1. 检查 should_retry()
        2. classify_failure() 分类
        3. 构建 enhanced_task（失败原因 + 特别提示 + 原始任务）
        4. 确定退避时间
        
        Args:
            session_id: session ID
            original_task: 原始任务指令
            output: 输出内容（可选）
        
        Returns:
            RetryDecision 对象
        """
        # 1. 检查是否应该重试
        can_retry, reason = self.should_retry(session_id)
        
        if not can_retry:
            return RetryDecision(
                should_retry=False,
                backoff_seconds=0,
                enhanced_task="",
                reason=reason
            )
        
        # 2. 分类失败原因
        failure_type = self.classify_failure(output=output, session_id=session_id)
        
        # 3. 获取 session 信息
        session = self.session_monitor.get_session(session_id)
        retry_count = session.get("retryCount", 0) if session else 0
        attempt = retry_count + 1  # 下一次尝试的序号
        
        # 4. 构建特定原因说明
        specific_reason = self._get_specific_reason(failure_type)
        
        # 5. 获取已完成产出物
        completed_artifacts = self._get_completed_artifacts(session)
        
        # 6. 获取额外提示
        extra_hint = self._get_extra_hint(failure_type)
        
        # 7. 构建增强任务
        enhanced_task = RETRY_TASK_TEMPLATE.format(
            attempt=attempt,
            failure_type=failure_type,
            specific_reason=specific_reason,
            completed_artifacts=completed_artifacts,
            extra_hint=extra_hint,
            original_task=original_task
        )
        
        # 8. 确定退避时间（指数退避，与 prepare_retry 决策一致）
        backoff_seconds = self.backoff_seconds_for_retry(retry_count)
        
        self.logger.info(f"准备重试: session={session_id}, attempt={attempt}, type={failure_type}")
        
        return RetryDecision(
            should_retry=True,
            backoff_seconds=backoff_seconds,
            enhanced_task=enhanced_task,
            reason=f"失败类型: {failure_type}, 将进行第 {attempt} 次尝试"
        )
    
    def build_human_notification(self, session_id: str, project_name: str) -> str:
        """
        构建人工介入通知（重试超限时使用）。
        包含完整失败历史和可选操作。
        
        Args:
            session_id: session ID
            project_name: 项目名称
        
        Returns:
            通知文本
        """
        session = self.session_monitor.get_session(session_id)
        
        if not session:
            return f"Session {session_id} 不存在"
        
        # 提取基本信息
        phase = session.get("phase", "unknown")
        agent_id = session.get("agentId", "unknown")
        label = session.get("label", "unknown")
        
        # 构建失败历史
        failure_history = self._build_failure_history(session)
        
        # 构建通知
        notification = HUMAN_NOTIFICATION_TEMPLATE.format(
            project_name=project_name,
            phase=phase,
            agent_id=agent_id,
            label=label,
            failure_history=failure_history
        )
        
        return notification
    
    # ── 辅助方法 ──
    
    def _get_specific_reason(self, failure_type: str) -> str:
        """获取特定失败原因说明"""
        reasons = {
            FailureType.TIMEOUT.value: "执行超时，可能是任务耗时过长或系统响应慢",
            FailureType.TRUNCATED.value: "输出被截断，可能是内容过长或传输中断",
            FailureType.API_RATE_LIMIT.value: "API 请求被限流，请稍后重试",
            FailureType.UNKNOWN.value: "未知原因导致失败"
        }
        return reasons.get(failure_type, "未知失败原因")
    
    def _get_completed_artifacts(self, session: Optional[Dict]) -> str:
        """获取已完成产出物描述"""
        if not session:
            return "无"
        
        artifacts = session.get("actualArtifacts", [])
        if artifacts:
            return "\n".join(f"- {a}" for a in artifacts)
        else:
            return "无"
    
    def _get_extra_hint(self, failure_type: str) -> str:
        """获取额外提示"""
        hints = {
            FailureType.TRUNCATED.value: "⚠️ 特别提示：上次输出被截断，请确保输出完整，不要在中途截断。如果内容过长，请分步骤产出。",
            FailureType.API_RATE_LIMIT.value: "⚠️ 特别提示：上次因 API 限流失败，系统已自动等待退避时间。",
            FailureType.TIMEOUT.value: "⚠️ 特别提示：上次执行超时，请优先完成核心任务，减少非必要操作。",
            FailureType.UNKNOWN.value: ""
        }
        return hints.get(failure_type, "")
    
    def _build_failure_history(self, session: Dict) -> str:
        """构建失败历史"""
        lines = []
        
        # 当前失败
        failure_type = session.get("failureType", "UNKNOWN")
        spawned_at = session.get("spawnedAt", "unknown")
        lines.append(f"- 第 1 次尝试：{spawned_at} - {failure_type}（{self._get_specific_reason(failure_type).split('，')[0]}）")
        
        # 重试历史
        retry_history = session.get("retryHistory", [])
        for entry in retry_history:
            attempt = entry.get("attempt", 0)
            if not isinstance(attempt, int):
                attempt = 0
            retried_at = entry.get("retriedAt", "unknown")
            reason = entry.get("reason", "UNKNOWN")
            lines.append(f"- 第 {attempt + 1} 次尝试：{retried_at} - {reason}")
        
        return "\n".join(lines)
