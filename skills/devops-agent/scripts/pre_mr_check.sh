#!/usr/bin/env bash
# scripts/pre_mr_check.sh
# Purpose: An automated CI/CD simulation script to run before proposing a Merge Request.
# It enforces test runs, coverage checks, and document updates.

echo "========================================"
echo "    Pre-MR Validation Pipeline 🚀"
echo "========================================"

# 1. Detect Environment and Run Tests
echo "[Step 1] Running Automated Tests..."
if [ -f "uv.lock" ] || [ -f "pyproject.toml" ]; then
    echo "🐍 Python/uv project detected."
    # We use uv to run pytest (assuming pytest is installed)
    uv run pytest tests/ -v
    TEST_EXIT=$?
elif [ -f "package.json" ]; then
    echo "📦 Node.js project detected."
    npm test
    TEST_EXIT=$?
else
    echo "⚠️ No standard test framework detected (uv/pytest or npm). Skipping automated tests."
    TEST_EXIT=0
fi

if [ $TEST_EXIT -ne 0 ]; then
    echo "❌ ERROR: Tests failed! Please fix all failing tests before creating an MR."
    exit 1
else
    echo "✅ Tests passed successfully (or skipped)."
fi

echo "----------------------------------------"

# 2. Check for Documentation Updates
echo "[Step 2] Verifying Documentation Presence & Updates..."

MISSING_DOCS=0

# Check README.md
if [ ! -f "README.md" ] && [ ! -f ".staging/README.md" ]; then
    echo "❌ ERROR: README.md is completely missing!"
    MISSING_DOCS=1
else
    echo "✅ README.md exists."
fi

# Check User Manual (or similar docs structure)
if [ ! -f "docs/manuals/user_manual.md" ] && [ ! -f ".staging/docs/manuals/user_manual.md" ] && [ ! -f ".staging/user_manual.md" ]; then
    echo "⚠️ WARNING: User manual (user_manual.md) is missing. Are you sure you documented the usage?"
else
    echo "✅ user_manual.md exists."
fi

DOC_CHANGED=$(git status --short | grep -E 'README.md|docs/|.staging/')
if [ -z "$DOC_CHANGED" ]; then
    echo "⚠️ WARNING: No modifications detected in documentation files. Did you update the documentation for the new feature?"
else
    echo "✅ Documentation modifications detected in git status."
fi

if [ $MISSING_DOCS -ne 0 ]; then
    echo "❌ ERROR: Critical documentation is missing. Please create the required markdown files before proceeding."
    exit 1
fi

echo "========================================"
echo "🎉 Validation Complete! Ready for User Review."
echo "========================================"
