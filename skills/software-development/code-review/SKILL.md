---
name: code-review
description: Review code changes for bugs and security issues
trigger: user asks to review code, check for bugs, or security audit
---

# Code Review

1. Read the diff or changed files.
2. Check for: logic bugs, security issues, missing error handling.
3. Report findings with file/line references.

Verification: run `python -m py_compile <file>` after edits.