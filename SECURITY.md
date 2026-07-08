# Security Policy

This repository is an educational curriculum. It ships no deployed services, but its
workflows and scripts run in CI, so we still take supply-chain hygiene seriously.

## Reporting a vulnerability

If you find a security issue (secret accidentally committed, dangerous workflow
permission, dependency vulnerability), please open a
[private security advisory](https://github.com/aniketsoni1/data-engineering-from-scratch/security/advisories/new)
rather than a public issue. You will get a response within 7 days.

## What we enforce

- Workflows run with least-privilege `permissions:` blocks.
- No secrets are required by any lesson, script, or workflow.
- `security.yml` runs `pip-audit` and a secret scan on every push.
- Dependencies are floor-pinned in `requirements.txt` and audited in CI.
