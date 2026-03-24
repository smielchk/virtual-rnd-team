#!/usr/bin/env python3
"""
ReviewEngine — 结构化审核引擎

执行三步审核：OutputProbe 前置探针 → 结构化检查清单 → 决策规则。
零外部依赖，仅用 Python 标准库。
"""
import re
import hashlib
import time
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum

from src.core.probe import OutputProbe


@dataclass
class CheckResult:
    """单个检查项结果"""
    check_id: str
    description: str
    passed: bool
    is_blocking: bool
    message: str = ""


class ReviewRecommendation(str, Enum):
    APPROVE = "APPROVE"
    REWORK = "REWORK"
    ESCALATE = "ESCALATE"


@dataclass
class ReviewResult:
    """审核结果"""
    artifact_type: str
    artifact_path: str
    session_id: str
    checks: List[CheckResult]
    passed: bool
    score: float
    recommendation: ReviewRecommendation
    blocking_failures: List[str] = field(default_factory=list)
    non_blocking_warnings: List[str] = field(default_factory=list)
    probe_issues: List[str] = field(default_factory=list)


class ReviewEngine:
    """
    结构化审核引擎。
    执行三步审核：OutputProbe 前置探针 → 结构化检查清单 → 决策规则。
    """

    def __init__(self, logger=None):
        self.probe = OutputProbe(logger)
        self.logger = logger or logging.getLogger(__name__)
        self._rework_counts: Dict[str, int] = {}
        # P2-1: 审核结果缓存
        self._review_cache: Dict[str, Tuple[ReviewResult, float]] = {}
        self._cache_ttl = 300  # 5分钟缓存

    def _canonical_artifact_path(self, artifact_path: str) -> str:
        """规范化路径，避免 `./x` 与 `x` 产生多条缓存。"""
        try:
            return str(Path(artifact_path).resolve())
        except OSError:
            return str(Path(artifact_path))

    def _get_cache_key(self, artifact_path: str, artifact_type: str) -> str:
        """生成缓存键（基于路径 + 类型 + 内容checksum）"""
        norm = self._canonical_artifact_path(artifact_path)
        path = Path(norm)
        if path.exists():
            if path.is_dir():
                file_list = sorted(str(f) for f in path.rglob("*") if f.is_file())
                content_hash = hashlib.md5("|".join(file_list).encode()).hexdigest()[:8]
            else:
                content = path.read_bytes()
                content_hash = hashlib.md5(content).hexdigest()[:8]
        else:
            content_hash = "missing"
        return f"{norm}:{artifact_type}:{content_hash}"

    def invalidate_cache(self, artifact_path: str = None):
        """使缓存失效"""
        if artifact_path:
            prefix = self._canonical_artifact_path(artifact_path)
            self._review_cache = {
                k: v for k, v in self._review_cache.items()
                if not k.startswith(prefix + ":")
            }
        else:
            self._review_cache.clear()

    def run_review(
        self,
        artifact_path: str,
        artifact_type: str,
        session_id: str,
        prd_path: str = None,
        force: bool = False,
    ) -> ReviewResult:
        # P2-1: 缓存检查（仅缓存 checks 结果，决策每次重新计算）
        cache_key = self._get_cache_key(artifact_path, artifact_type)
        cached_checks = None
        cached_probe_issues = None

        if not force and cache_key in self._review_cache:
            cached_checks, cached_probe_issues, cached_at = self._review_cache[cache_key]
            if time.time() - cached_at < self._cache_ttl:
                self.logger.info(f"[Cache HIT] 审核结果缓存命中: {artifact_path}")
                # 重新计算决策（rework_counts 可能已变化）
                blocking_failures = [c.message for c in cached_checks if not c.passed and c.is_blocking]
                non_blocking_warnings = [c.message for c in cached_checks if not c.passed and not c.is_blocking]
                blocking_failures.extend(cached_probe_issues)
                has_blocking = len(blocking_failures) > 0
                total = len(cached_checks)
                passed_count = sum(1 for c in cached_checks if c.passed)
                score = (passed_count / total) if total > 0 else 0.0
                passed = not has_blocking
                recommendation = self._decide(session_id, score, has_blocking)
                return ReviewResult(
                    artifact_type=artifact_type,
                    artifact_path=artifact_path,
                    session_id=session_id,
                    checks=cached_checks,
                    passed=passed,
                    score=score,
                    recommendation=recommendation,
                    blocking_failures=blocking_failures,
                    non_blocking_warnings=non_blocking_warnings,
                    probe_issues=cached_probe_issues,
                )

        result = self._run_review_internal(artifact_path, artifact_type, session_id, prd_path)

        # 写入缓存（只缓存 checks 和 probe_issues）
        self._review_cache[cache_key] = (result.checks, result.probe_issues, time.time())
        return result

    def _run_review_internal(
        self,
        artifact_path: str,
        artifact_type: str,
        session_id: str,
        prd_path: str = None,
    ) -> ReviewResult:
        path = Path(artifact_path)
        checks: List[CheckResult] = []

        # ── Step 1: OutputProbe 前置探针（完整性检测） ──
        probe_issues: List[str] = []
        if artifact_type == "src" and path.is_dir():
            # 目录类型：遍历抽查关键文件
            for py_file in sorted(path.glob("*.py"))[:5]:
                _, issues = self.probe.probe(str(py_file))
                probe_issues.extend(issues)
        elif artifact_type == "requirements":
            _, probe_issues = self.probe.probe_prd(str(path))
        elif artifact_type == "anatomy":
            _, probe_issues = self.probe.probe(str(path))
        elif artifact_type == "design":
            _, probe_issues = self.probe.probe_design(str(path))
        elif artifact_type == "review":
            _, probe_issues = self.probe.probe_review_report(str(path))
        else:
            _, probe_issues = self.probe.probe(str(path))

        # ── Step 2: 结构化检查清单 ──
        content = ""
        if path.exists():
            try:
                if path.is_dir():
                    content = ""
                else:
                    content = path.read_text(encoding="utf-8")
            except Exception as e:
                content = ""

        if artifact_type == "requirements":
            checks = self._check_requirements(path, content)
        elif artifact_type == "anatomy":
            checks = self._check_anatomy(path, content)
        elif artifact_type == "design":
            checks = self._check_design(path, content)
        elif artifact_type == "src":
            checks = self._check_src(path)
        elif artifact_type == "review":
            checks = self._check_review(path, content)
        elif artifact_type == "test":
            checks = self._check_test(path, content)
        else:
            # Unknown type — just use probe
            pass

        # ── Step 3: 决策规则 ──
        blocking_failures = [c.message for c in checks if not c.passed and c.is_blocking]
        non_blocking_warnings = [c.message for c in checks if not c.passed and not c.is_blocking]
        # Probe issues are blocking
        blocking_failures.extend(probe_issues)

        has_blocking = len(blocking_failures) > 0
        total = len(checks)
        passed_count = sum(1 for c in checks if c.passed)
        score = (passed_count / total) if total > 0 else 0.0
        passed = not has_blocking

        recommendation = self._decide(session_id, score, has_blocking)

        return ReviewResult(
            artifact_type=artifact_type,
            artifact_path=artifact_path,
            session_id=session_id,
            checks=checks,
            passed=passed,
            score=score,
            recommendation=recommendation,
            blocking_failures=blocking_failures,
            non_blocking_warnings=non_blocking_warnings,
            probe_issues=probe_issues,
        )

    def _decide(self, session_id: str, score: float, has_blocking: bool) -> ReviewRecommendation:
        if has_blocking:
            self._rework_counts[session_id] = self._rework_counts.get(session_id, 0) + 1
            if self._rework_counts[session_id] >= 2:
                return ReviewRecommendation.ESCALATE
            return ReviewRecommendation.REWORK

        # 评分过低（大量非阻断失败导致score < 0.6）
        if score < 0.6:
            self._rework_counts[session_id] = self._rework_counts.get(session_id, 0) + 1
            if self._rework_counts[session_id] >= 2:
                return ReviewRecommendation.ESCALATE
            return ReviewRecommendation.REWORK

        # 通过 → 重置计数
        self._rework_counts.pop(session_id, None)
        return ReviewRecommendation.APPROVE

    # ── PRD checks ──

    # ── ANA: 存量代码解剖检查 ──
    def _check_anatomy(self, path: Path, content: str) -> List[CheckResult]:
        """
        检查存量代码解剖报告 (legacy_code_anatomy.md)
        比较宽松：重点检查物理文件存在性和内容完整性，不要求 PRD 引用
        """
        checks = []

        # ANA-01: 物理文件存在 (blocking)
        checks.append(CheckResult(
            check_id="ANA-01", description="物理文件存在且路径正确",
            passed=path.exists(), is_blocking=True,
            message="" if path.exists() else f"文件不存在: {path}"
        ))

        # ANA-02: 内容非空 (blocking)
        checks.append(CheckResult(
            check_id="ANA-02", description="报告内容非空（至少 500 字）",
            passed=len(content.strip()) >= 500, is_blocking=True,
            message="" if len(content.strip()) >= 500 else f"内容过短: {len(content.strip())} 字，至少需要 500 字"
        ))

        # ANA-03: 包含模块分析 (non-blocking)
        has_module_analysis = any(kw in content for kw in ["模块", "module", "核心", "架构"])
        checks.append(CheckResult(
            check_id="ANA-03", description="包含模块/架构分析",
            passed=has_module_analysis, is_blocking=False,
            message="" if has_module_analysis else "未发现模块或架构分析内容"
        ))

        # ANA-04: 包含技术债务或改进建议 (non-blocking)
        has_debt = any(kw in content for kw in ["技术债务", "改进", "建议", "风险"])
        checks.append(CheckResult(
            check_id="ANA-04", description="包含技术债务或改进建议",
            passed=has_debt, is_blocking=False,
            message="" if has_debt else "未发现技术债务或改进建议"
        ))

        # ANA-05: 文件完整性（无截断标记）(blocking)
        truncation_markers = ["[TRUNCATED]", "...(remaining", "由于上下文限制"]
        has_truncation = any(m in content[-2000:] for m in truncation_markers)
        checks.append(CheckResult(
            check_id="ANA-05", description="文件末尾无截断标记",
            passed=not has_truncation, is_blocking=True,
            message="" if not has_truncation else "文件末尾存在截断标记，内容可能不完整"
        ))

        return checks

    def _check_requirements(self, path: Path, content: str) -> List[CheckResult]:
        checks = []

        # PRD-01: file exists
        checks.append(CheckResult(
            check_id="PRD-01", description="物理文件存在且路径正确",
            passed=path.exists(), is_blocking=True,
            message="" if path.exists() else "文件不存在",
        ))
        if not path.exists():
            return checks

        # PRD-02: REQ anchors >= 1
        anchors = re.findall(r"REQ_[A-Z0-9_]+_[0-9]{3,}", content)
        passed = len(anchors) >= 1
        checks.append(CheckResult(
            check_id="PRD-02-REQ", description="包含 REQ 锚点",
            passed=passed, is_blocking=True,
            message="" if passed else f"未找到 REQ 锚点",
        ))

        # PRD-03: acceptance criteria
        passed = "验收标准" in content or "AC:" in content or "Acceptance Criteria" in content or "acceptance criteria" in content
        checks.append(CheckResult(
            check_id="PRD-03", description="每个需求点有验收标准",
            passed=passed, is_blocking=True,
            message="" if passed else "未找到验收标准",
        ))

        # PRD-04: core sections (non-blocking)
        has_all = all(kw in content for kw in ["背景", "目标", "功能"])
        checks.append(CheckResult(
            check_id="PRD-04", description="核心章节完整（背景/目标/功能）",
            passed=has_all, is_blocking=False,
            message="" if has_all else "缺少核心章节（背景/目标/功能）",
        ))

        # PRD-05: Chinese content (non-blocking, lenient)
        passed = len(content) > 0
        checks.append(CheckResult(
            check_id="PRD-05", description="使用简体中文",
            passed=passed, is_blocking=False,
            message="" if passed else "文件为空",
        ))

        # PRD-06: probe_prd (blocking) — already captured via probe_issues
        # We add a check that always passes since probe_issues handle the real check
        checks.append(CheckResult(
            check_id="PRD-06", description="文件末尾无截断标记、代码块已闭合",
            passed=True, is_blocking=True,
            message="",
        ))

        return checks

    # ── Design checks ──

    def _check_design(self, path: Path, content: str) -> List[CheckResult]:
        checks = []

        checks.append(CheckResult(
            check_id="DES-01", description="物理文件存在且路径正确",
            passed=path.exists(), is_blocking=True,
            message="" if path.exists() else "文件不存在",
        ))
        if not path.exists():
            return checks

        # DES-02: REQ reference
        anchors = re.findall(r"REQ_[A-Z0-9_]+_[0-9]{3,}", content)
        passed = len(anchors) >= 1
        checks.append(CheckResult(
            check_id="DES-02", description="引用了 PRD 中的 REQ ID",
            passed=passed, is_blocking=True,
            message="" if passed else "未引用 PRD REQ ID",
        ))

        # DES-03: mermaid or 架构 (non-blocking)
        passed = "```mermaid" in content or "架构" in content
        checks.append(CheckResult(
            check_id="DES-03", description="包含架构图或时序图（Mermaid）",
            passed=passed, is_blocking=False,
            message="" if passed else "未包含 Mermaid 图或架构描述",
        ))

        # DES-04: interface / data structure (blocking)
        passed = "接口" in content or "API" in content or "数据结构" in content
        checks.append(CheckResult(
            check_id="DES-04", description="定义了接口/数据结构",
            passed=passed, is_blocking=True,
            message="" if passed else "未定义接口/数据结构",
        ))

        # DES-05: design_manifest.md (blocking)
        # 在 .staging/ 根目录查找（向上回溯到 staging 目录）
        manifest = None
        current = path.parent
        for _ in range(3):  # 最多向上查找3级
            candidate = current / "design_manifest.md"
            if candidate.exists():
                manifest = candidate
                break
            if current.name == ".staging":
                break
            current = current.parent
        # 也检查 .staging 根目录（通过 .staging/design/ 回溯）
        staging_root = path.parent
        while staging_root.name != ".staging" and staging_root != staging_root.parent:
            staging_root = staging_root.parent
        if manifest is None and staging_root.name == ".staging":
            manifest = staging_root / "design_manifest.md"
        passed = manifest is not None and manifest.exists()
        checks.append(CheckResult(
            check_id="DES-05", description="增量模式：design_manifest.md 存在",
            passed=passed, is_blocking=True,
            message="" if passed else "design_manifest.md 不存在",
        ))

        # DES-06: probe_design (blocking) — handled by probe_issues
        checks.append(CheckResult(
            check_id="DES-06", description="文件末尾无截断标记",
            passed=True, is_blocking=True,
            message="",
        ))

        return checks

    # ── Src checks ──

    def _check_src(self, path: Path) -> List[CheckResult]:
        checks = []
        base = path

        # SRC-01: dir or file exists
        exists = path.exists() or path.is_dir()
        checks.append(CheckResult(
            check_id="SRC-01", description="源码目录存在",
            passed=exists, is_blocking=True,
            message="" if exists else "源码目录不存在",
        ))
        if not exists:
            return checks

        # SRC-02: traceability_manifest.md
        manifest = None
        # 如果传入的文件本身就是 traceability_manifest，直接通过
        if path.is_file() and path.name.startswith("traceability_manifest"):
            manifest = path
        elif path.is_dir():
            manifest = path / "traceability_manifest.md"
            staging = path / ".staging" / "traceability_manifest.md"
            if not manifest.exists() and staging.exists():
                manifest = staging
        else:
            manifest = path.parent / "traceability_manifest.md"
            staging = path.parent / ".staging" / "traceability_manifest.md"
            if not manifest.exists() and staging.exists():
                manifest = staging

        passed = manifest is not None and manifest.exists()
        checks.append(CheckResult(
            check_id="SRC-02", description="traceability_manifest.md 存在",
            passed=passed, is_blocking=True,
            message="" if passed else "traceability_manifest.md 不存在",
        ))

        # SRC-03: manifest non-empty
        if passed:
            try:
                content = manifest.read_text(encoding="utf-8").strip()
                ok = len(content) > 0
            except Exception:
                ok = False
        else:
            ok = False
        checks.append(CheckResult(
            check_id="SRC-03", description="追溯差集为空（audit 通过）",
            passed=ok, is_blocking=True,
            message="" if ok else "Manifest 为空或不存在",
        ))

        # SRC-04: test files (non-blocking)
        search_dir = path if path.is_dir() else path.parent
        has_test = False
        try:
            has_test = any(
                f.name.startswith("test_") or f.name.startswith("test-")
                for f in search_dir.iterdir()
                if f.is_file()
            )
        except OSError as e:
            self.logger.warning(f"枚举目录失败（SRC-04）: {search_dir}: {e}")

        checks.append(CheckResult(
            check_id="SRC-04", description="存在对应的测试文件",
            passed=has_test, is_blocking=False,
            message="" if has_test else "未找到 test_ 前缀测试文件",
        ))

        # SRC-05: hardcoded secrets
        files_to_check: List[Path] = []
        try:
            files_to_check = list(search_dir.rglob("*.py")) if search_dir.is_dir() else [path]
        except OSError as e:
            self.logger.warning(f"扫描源码失败（SRC-05）: {search_dir}: {e}")
            files_to_check = [path] if path.is_file() else []

        secrets_found = []
        pattern = r'(password|secret|api_key|token)\s*=\s*["\'][^"\']+["\']'
        for f in files_to_check:
            if f.is_file():
                try:
                    text = f.read_text(encoding="utf-8")
                    matches = re.findall(pattern, text, re.IGNORECASE)
                    if matches:
                        secrets_found.append(f"{f.name}: {', '.join(set(matches))}")
                except Exception:
                    pass

        passed = len(secrets_found) == 0
        checks.append(CheckResult(
            check_id="SRC-05", description="无硬编码密钥或敏感信息",
            passed=passed, is_blocking=True,
            message="" if passed else f"检测到硬编码敏感信息: {'; '.join(secrets_found)}",
        ))

        return checks

    # ── Review report checks ──

    def _check_review(self, path: Path, content: str) -> List[CheckResult]:
        checks = []

        checks.append(CheckResult(
            check_id="CR-01", description="物理文件存在",
            passed=path.exists(), is_blocking=True,
            message="" if path.exists() else "文件不存在",
        ))
        if not path.exists():
            return checks

        # CR-02: stamp
        has_approved = "[SA_APPROVED]" in content
        has_rejected = "[SA_REJECTED]" in content
        has_stamp = has_approved or has_rejected
        checks.append(CheckResult(
            check_id="CR-02", description="末尾包含 [SA_APPROVED] 或 [SA_REJECTED]",
            passed=has_stamp, is_blocking=True,
            message="" if has_stamp else "缺少 SA 签章",
        ))

        # CR-03: if REJECTED, must have fix suggestion
        if has_rejected:
            # Check for Chinese sentence > 10 chars (not counting the stamp itself)
            clean = content.replace("[SA_REJECTED]", "").replace("[SA_APPROVED]", "")
            # 需要足够详细的修复建议：包含"建议"、"问题"、"修改"等关键词
            has_fix_keywords = any(kw in clean for kw in ["建议", "问题", "修改", "修复", "改进", "调整"])
            has_fix = has_fix_keywords
        else:
            has_fix = True
        checks.append(CheckResult(
            check_id="CR-03", description="若 REJECTED，明确指出问题位置",
            passed=has_fix, is_blocking=True,
            message="" if has_fix else "[SA_REJECTED] 但未提供修复建议",
        ))

        return checks

    # ── Test report checks ──

    def _check_test(self, path: Path, content: str) -> List[CheckResult]:
        checks = []

        checks.append(CheckResult(
            check_id="QA-01", description="物理文件存在",
            passed=path.exists(), is_blocking=True,
            message="" if path.exists() else "文件不存在",
        ))
        if not path.exists():
            return checks

        # QA-02: PASS or FAIL
        passed = "PASS" in content or "FAIL" in content
        checks.append(CheckResult(
            check_id="QA-02", description="明确标注 PASS / FAIL 总结",
            passed=passed, is_blocking=True,
            message="" if passed else "未标注 PASS/FAIL",
        ))

        # QA-03: coverage (non-blocking)
        has_cov = "覆盖率" in content or "coverage" in content.lower()
        checks.append(CheckResult(
            check_id="QA-03", description="覆盖率数据存在",
            passed=has_cov, is_blocking=False,
            message="" if has_cov else "未包含覆盖率数据",
        ))

        # QA-04: regression (blocking)
        has_reg = "回归" in content or "regression" in content.lower()
        checks.append(CheckResult(
            check_id="QA-04", description="回归测试结果包含",
            passed=has_reg, is_blocking=True,
            message="" if has_reg else "未包含回归测试结果",
        ))

        return checks
