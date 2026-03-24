# Step 2: OutputProbe 产出完整性探针

## 项目背景

VRT Skills 工程基于 OpenClaw 平台实现多 Agent 协作研发（PM/BA/SA/Dev&QA）。本次增强构建不依赖 PM 自觉性的可靠协作机制。

**整体架构**：新增 3 个核心模块 + 1 个调度模块，通过 CLI 门禁将审核从"PM 自觉行为"变为"代码级硬约束"。6 个 Step 逐步实现。

**本 Step 是第 2 步，是 Step 3 ReviewEngine 的前置依赖。无其他依赖，可独立开发。**

## 本 Step 目标

创建 `OutputProbe` 类，对产出文件执行完整性检测。子 Agent 输出可能被截断（LLM token 超限、API 限流等），需要自动检测防止不完整内容流入下游。

## 工作目录

| 路径 | 说明 |
|------|------|
| `VRT_WORKSPACE_ROOT` | `/home/ubuntu/virtual-rnd-team` |
| 源码目录 | `skills/project-manager/src/core/` |
| 测试目录 | `skills/project-manager/tests/test_reliability/` |

## 完整接口定义

```python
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
    
    def __init__(self, logger=None): ...
    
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
        
        Returns: (is_complete, issues)
        """
    
    def probe_prd(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        PRD 专用探针。
        在通用探针基础上追加：
        1. REQ 锚点存在性：正则 [REQ_[A-Z0-9_]+_[0-9]{3,}] 匹配数 > 0
        2. 核心章节完整性：包含"背景"、"目标"、"功能"
        
        注意：通用探针失败时，领域探针仍返回通用问题（不短路）。
        """
    
    def probe_design(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        设计文档专用探针。
        在通用探针基础上追加：
        1. API/接口章节：含 "API" 或 "接口" 关键词
        
        注意：仅检查"两个都不含"的情况。任一关键词存在即通过。
        """
    
    def probe_review_report(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        评审报告专用探针。
        在通用探针基础上追加：
        1. SA 物理签章：包含 [SA_APPROVED] 或 [SA_REJECTED]
        
        注意：必须精确匹配大写，[sa_approved] 等变体不通过。
        """
    
    def probe_code(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        代码目录探针。
        在通用探针基础上追加：
        1. 敏感信息检测：password/secret/api_key/token 硬编码
        
        检测模式：re.search(r'(password|secret|api_key|token)\s*=\s*["\'][^"\']+["\']', content, re.I)
        """
```

## 检测逻辑详解

### 通用探针 `probe()` 完整逻辑

```python
def probe(self, file_path):
    issues = []
    path = Path(file_path)
    
    # 1. 文件存在
    if not path.exists():
        return False, ["文件不存在"]
    
    # 2. 读取内容
    try:
        content = path.read_text(encoding='utf-8')
    except Exception as e:
        return False, [f"读取失败: {e}"]
    
    # 3. 文件大小
    if len(content.strip()) < self.MIN_FILE_SIZE:
        issues.append(f"文件过短（<{self.MIN_FILE_SIZE}字节），可能截断")
    
    # 4. 代码块闭合
    if content.count('```') % 2 != 0:
        issues.append(f"代码块未闭合（发现 {content.count('```')} 个 ```）")
    
    # 5. 截断标记（仅末尾 100 字符）
    for marker in self.TRUNCATION_MARKERS:
        if marker in content.rstrip()[-100:]:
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
    
    return len(issues) == 0, issues
```

### 敏感信息检测模式

```python
SENSITIVE_PATTERNS = [
    r'password\s*=\s*["\'][^"\']+["\']',
    r'secret\s*=\s*["\'][^"\']+["\']',
    r'api_key\s*=\s*["\'][^"\']+["\']',
    r'token\s*=\s*["\'][^"\']+["\']',
]
```

## 关键约束

1. **零外部依赖**：仅用 Python 标准库（pathlib, re, logging, typing）
2. **不短路**：通用探针失败时，领域探针仍执行并返回所有问题
3. **截断标记仅检查末尾 100 字符**：文件中间的截断标记不检测（避免误报）
4. **签章精确匹配**：`[SA_APPROVED]` 区分大小写
5. **中文关键词**：核心章节检查用中文字符串（"背景"、"目标"、"功能"）

## 测试用例（27 条，必须全部通过）

### TC-006: 通用探针（10 条）

| # | 用例 | 输入 | 预期 |
|---|------|------|------|
| 006-1 | 文件不存在 | 不存在的路径 | (False, ["文件不存在"]) |
| 006-2 | 文件过短 | 100 字节 | (False, [含"过短"]) |
| 006-3 | 正常文件 | 500 字节 | (True, []) |
| 006-4 | 未闭合代码块 | 3 个 ``` | (False, [含"未闭合"]) |
| 006-5 | 闭合代码块 | 4 个 ``` | 不因此失败 |
| 006-6 | 末尾截断标记 | 末尾 "[TRUNCATED]" | (False, [含"截断标记"]) |
| 006-7 | 中间截断标记 | 中间有但末尾没有 | 不检测 |
| 006-8 | "输出被截断" | 末尾 "... [输出被截断]" | (False, [含"截断标记"]) |
| 006-9 | 未闭合列表 | 末尾 "-" | (False, [含"未完成"]) |
| 006-10 | 编码异常 | 非 UTF-8 | (False, [含"读取失败"]) |

### TC-007: PRD 专用（7 条）

| # | 用例 | 预期 |
|---|------|------|
| 007-1 | 完整 PRD | (True, []) |
| 007-2 | 无 REQ 锚点 | (False, [含"需求锚点"]) |
| 007-3 | 缺"背景" | (False, [含"缺少核心章节: 背景"]) |
| 007-4 | 缺"目标" | (False, [含"缺少核心章节: 目标"]) |
| 007-5 | 缺"功能" | (False, [含"缺少核心章节: 功能"]) |
| 007-6 | 通用失败 + PRD 失败 | 两类问题都返回 |
| 007-7 | 通用通过 + PRD 通过 | (True, []) |

### TC-008: 设计文档专用（5 条）

| # | 用例 | 预期 |
|---|------|------|
| 008-1 | 含 API | (True, []) |
| 008-2 | 无 API 也无接口 | (False, [含"API/接口"]) |
| 008-3 | 有"接口"无"API" | (True, []) |
| 008-4 | Mermaid 闭合 | (True, []) |
| 008-5 | Mermaid 未闭合 | (False, [含"未闭合"]) |

### TC-009: 评审报告专用（5 条）

| # | 用例 | 预期 |
|---|------|------|
| 009-1 | 含 [SA_APPROVED] | (True, []) |
| 009-2 | 含 [SA_REJECTED] | (True, []) |
| 009-3 | 无签章 | (False, [含"签章"]) |
| 009-4 | 小写变体 [sa_approved] | (False, [含"签章"]) |
| 009-5 | 截断 + 无签章 | 两类问题都返回 |

## TDD 流程

1. **先写测试** → `tests/test_reliability/test_probe.py`
2. 审视测试用例，补充边界情况
3. **再写实现** → `src/core/probe.py`
4. 运行测试：
```bash
cd /home/ubuntu/virtual-rnd-team/skills/project-manager
python -m pytest tests/test_reliability/test_probe.py -v
```

## 产出物

| 文件 | 路径 |
|------|------|
| 源码 | `skills/project-manager/src/core/probe.py` |
| 测试 | `skills/project-manager/tests/test_reliability/test_probe.py` |

## 上下文参考

- 完整架构设计：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/02_architecture.md`（§3.2 OutputProbe）
- 完整 PRD：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/01_PRD.md`（§5 产出完整性探针需求）
- 全部测试用例：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/04_test_cases.md`（TC-006~009）
- 后续依赖：Step 3 ReviewEngine 将使用本模块
