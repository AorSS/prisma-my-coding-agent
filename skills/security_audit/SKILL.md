---
name: security_audit
description: Security audit checklist (secrets, traversal, injection)
enabled: true
allowed_roles:
  - architect
  - qa_reviewer
tags:
  - security
  - review
---

# Skill: Security Audit Checklist

1. **Secrets & Credentials**: Verify that no API keys, passwords, or tokens are hardcoded in source files or leaked in logs.
2. **Path Traversal**: Verify that every external path input uses `.resolve()` and enforces strict directory boundary containment.
3. **Command & SQL Injection**: Never concatenate untrusted user input directly into shell commands or SQL queries; always use parameterization or strict whitelists.
4. **Error Exposure**: Ensure error responses never leak raw stack traces, internal filesystem paths, or secrets to external callers.
