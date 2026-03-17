import ast
import json
import sys
import os

class SymbolExtractor(ast.NodeVisitor):
    def __init__(self):
        self.symbols = {}

    def visit_FunctionDef(self, node):
        # 记录函数签名：名、参数、文档字符串
        arg_names = [arg.arg for arg in node.args.args]
        docstring = ast.get_docstring(node)
        self.symbols[node.name] = {
            "type": "function",
            "args": arg_names,
            "doc": docstring,
            "lineno": node.lineno
        }
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        self.symbols[node.name] = {
            "type": "class",
            "doc": ast.get_docstring(node),
            "lineno": node.lineno
        }
        self.generic_visit(node)

def get_file_symbols(path):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read())
        extractor = SymbolExtractor()
        extractor.visit(tree)
        return extractor.symbols
    except Exception as e:
        print(f"Error parsing {path}: {e}")
        return {}

def audit_scope(baseline_path, staging_path, scope_rules):
    """
    baseline_path: 原始文件路径
    staging_path: 暂存区文件路径
    scope_rules: 该文件的意图规则 (e.g., {"intent": "MOD_LOGIC", "allowed_changes": ["func_a"]})
    """
    baseline_symbols = get_file_symbols(baseline_path)
    staging_symbols = get_file_symbols(staging_path)
    
    intent = scope_rules.get("intent", "STRICT_PRESERVE")
    allowed = scope_rules.get("allowed_changes", [])
    errors = []

    # 1. 检查非预期删除 (The "Don't Delete My Code" Check)
    for sym_name, sym_info in baseline_symbols.items():
        if sym_name not in staging_symbols:
            if intent != "DELETE" and sym_name not in allowed:
                errors.append(f"[CRITICAL] Detected unauthorized deletion of symbol: '{sym_name}' in {os.path.basename(baseline_path)}")

    # 2. 检查非预期修改 (The "Don't Touch Other Functions" Check)
    for sym_name, sym_info in baseline_symbols.items():
        if sym_name in staging_symbols:
            # 如果不是允许修改的符号，对比签名
            if sym_name not in allowed:
                old_args = sym_info.get("args")
                new_args = staging_symbols[sym_name].get("args")
                if old_args != new_args:
                    errors.append(f"[VIOLATION] Unauthorized signature change for '{sym_name}': Expected {old_args}, got {new_args}")

    # 3. 检查新增逻辑 (The "Scope Adherence" Check)
    if intent == "STRICT_PRESERVE":
        for sym_name in staging_symbols:
            if sym_name not in baseline_symbols:
                errors.append(f"[VIOLATION] Unauthorized addition of symbol '{sym_name}' in STRICT_PRESERVE file.")

    return errors

if __name__ == "__main__":
    # 简单 CLI 测试逻辑
    if len(sys.argv) < 4:
        print("Usage: python vrt_gatekeeper.py <baseline> <staging> <scope_json>")
        sys.exit(1)
    
    baseline = sys.argv[1]
    staging = sys.argv[2]
    scope = json.loads(sys.argv[3])
    
    violations = audit_scope(baseline, staging, scope)
    if violations:
        for v in violations:
            print(v)
        sys.exit(1)
    else:
        print("Integrity Audit Passed.")
        sys.exit(0)
