#!/usr/bin/env python3
"""
OutputProbe — 产出完整性探针

职责：
- 检测文件是否完整（非截断）、结构是否正确
- 领域专用探针（PRD、设计文档、评审报告、代码）

版本：v1.0
作者：VRT Team
日期：2026-03-19
"""
import re
import logging
from pathlib import Path
from typing import Tuple, List, Optional


class OutputProbe:
    """
    产出完整性探针。
    检测文件是否完整（非截断）、结构是否正确。
    """
    
    TRUNCATION_MARKERS = [
        "[TRUNCATED]",
        "... [输出被截断]",
        "... [截断]",
        "Output truncated",
        "响应被截断",
    ]
    MIN_FILE_SIZE = 200  # 字节，低于此值可能截断
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        初始化 OutputProbe
        
        Args:
            logger: 日志记录器（可选）
        """
        self.logger = logger or logging.getLogger(__name__)
    
    def probe(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        通用完整性检测。
        
        检测项：
        1. 文件存在
        2. 文件大小（< MIN_FILE_SIZE 视为可疑）
        3. 代码块闭合（``` 数量为偶数）
        4. 截断标记（仅检查末尾 100 字符）
        5. 未闭合列表项（末尾行为 - 或 * 无内容）
        6. 未闭合表格（末尾含 | 但不以 | 结尾）
        
        Args:
            file_path: 文件路径
        
        Returns:
            (is_complete, issues): 完整性标志和问题列表
        """
        is_complete, issues, _ = self._probe_with_content(file_path)
        return is_complete, issues
    
    def _probe_with_content(self, file_path: str) -> Tuple[bool, List[str], Optional[str]]:
        """
        内部方法：通用完整性检测 + 返回文件内容。
        
        领域探针调用此方法避免重复读取文件。
        
        Args:
            file_path: 文件路径
        
        Returns:
            (is_complete, issues, content): 完整性标志、问题列表、文件内容（失败时为None）
        """
        issues = []
        path = Path(file_path)
        
        # 1. 文件存在
        if not path.exists():
            return False, ["文件不存在"], None
        
        # 2. 读取内容
        try:
            content = path.read_text(encoding='utf-8')
        except UnicodeDecodeError as e:
            return False, [f"编码错误（需 UTF-8）: {e}"], None
        except (OSError, PermissionError) as e:
            return False, [f"读取失败（权限或系统错误）: {e}"], None
        
        # 3. 文件大小
        if len(content.strip()) < self.MIN_FILE_SIZE:
            issues.append(f"文件过短（<{self.MIN_FILE_SIZE}字节），可能截断")
        
        # 4. 代码块闭合
        code_block_count = content.count('```')
        if code_block_count % 2 != 0:
            issues.append(f"代码块未闭合（发现 {code_block_count} 个 ```）")
        
        # 5. 截断标记（仅末尾 100 字符）
        last_100_chars = content.rstrip()[-100:]
        for marker in self.TRUNCATION_MARKERS:
            if marker in last_100_chars:
                issues.append(f"发现截断标记: {marker}")
        
        # 6. 未闭合列表项
        lines = content.strip().split('\n')
        if lines:
            last_line = lines[-1].strip()
            if last_line in ['-', '*', '+'] or re.match(r'^\d+\.$', last_line):
                issues.append("列表项未完成")
        
        # 7. 未闭合表格
        if lines and '|' in lines[-1] and not lines[-1].strip().endswith('|'):
            issues.append("表格可能未闭合")
        
        return len(issues) == 0, issues, content
    
    def probe_prd(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        PRD 专用探针。
        在通用探针基础上追加：
        1. REQ 锚点存在性：正则 [REQ_[A-Z0-9_]+_[0-9]{3,}] 匹配数 > 0
        2. 核心章节完整性：包含"背景"、"目标"、"功能"
        
        注意：通用探针失败时，领域探针仍返回通用问题（不短路）。
        
        Args:
            file_path: 文件路径
        
        Returns:
            (is_complete, issues): 完整性标志和问题列表
        """
        # 通用检测（避免重复读取）
        is_complete, issues, content = self._probe_with_content(file_path)
        
        # 文件不存在或读取失败时直接返回
        if content is None:
            return is_complete, issues
        
        # 领域检测（不短路，继续检测）
        
        # 1. REQ 锚点
        req_pattern = r'REQ_[A-Z0-9_]+_[0-9]{3,}'
        if not re.search(req_pattern, content):
            issues.append("缺少需求锚点（REQ_[A-Z0-9_]+_[0-9]{3,}）")
        
        # 2. 核心章节
        core_sections = ["背景", "目标", "功能"]
        for section in core_sections:
            if section not in content:
                issues.append(f"缺少核心章节: {section}")
        
        return len(issues) == 0, issues
    
    def probe_design(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        设计文档专用探针。
        在通用探针基础上追加：
        1. API/接口章节：含 "API" 或 "接口" 关键词
        
        注意：仅检查"两个都不含"的情况。任一关键词存在即通过。
        
        Args:
            file_path: 文件路径
        
        Returns:
            (is_complete, issues): 完整性标志和问题列表
        """
        # 通用检测（避免重复读取）
        is_complete, issues, content = self._probe_with_content(file_path)
        
        # 文件不存在或读取失败时直接返回
        if content is None:
            return is_complete, issues
        
        # 领域检测（不短路，继续检测）
        
        # 1. API/接口关键词
        has_api = "API" in content
        has_interface = "接口" in content
        
        if not has_api and not has_interface:
            issues.append("缺少 API/接口 关键词")
        
        return len(issues) == 0, issues
    
    def probe_review_report(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        评审报告专用探针。
        在通用探针基础上追加：
        1. SA 物理签章：包含 [SA_APPROVED] 或 [SA_REJECTED]
        
        注意：必须精确匹配大写，[sa_approved] 等变体不通过。
        
        Args:
            file_path: 文件路径
        
        Returns:
            (is_complete, issues): 完整性标志和问题列表
        """
        # 通用检测（避免重复读取）
        is_complete, issues, content = self._probe_with_content(file_path)
        
        # 文件不存在或读取失败时直接返回
        if content is None:
            return is_complete, issues
        
        # 领域检测（不短路，继续检测）
        
        # 1. SA 签章（精确匹配大写）
        has_approved = "[SA_APPROVED]" in content
        has_rejected = "[SA_REJECTED]" in content
        
        if not has_approved and not has_rejected:
            issues.append("缺少 SA 签章（[SA_APPROVED] 或 [SA_REJECTED]）")
        
        return len(issues) == 0, issues
    
    def probe_code(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        代码目录探针。
        在通用探针基础上追加：
        1. 敏感信息检测：password/secret/api_key/token 硬编码
        
        检测模式：re.search(r'(password|secret|api_key|token)\\s*=\\s*["\'][^"\']+["\']', content, re.I)
        
        Args:
            file_path: 文件路径
        
        Returns:
            (is_complete, issues): 完整性标志和问题列表
        """
        # 通用检测（避免重复读取）
        is_complete, issues, content = self._probe_with_content(file_path)
        
        # 文件不存在或读取失败时直接返回
        if content is None:
            return is_complete, issues
        
        # 领域检测（不短路，继续检测）
        
        # 1. 敏感信息检测
        sensitive_pattern = r'(password|secret|api_key|token)\s*=\s*["\'][^"\']+["\']'
        if re.search(sensitive_pattern, content, re.I):
            issues.append("发现敏感信息硬编码（password/secret/api_key/token）")
        
        return len(issues) == 0, issues
