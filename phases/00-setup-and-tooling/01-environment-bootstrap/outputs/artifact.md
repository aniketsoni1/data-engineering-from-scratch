# Artifact — Workstation & CI Bootstrap Checklist

A reusable checklist to take any machine (laptop or CI runner) from zero to trusted.
Copy into new projects; wire step 7 into CI so drift can never return.

## 1. Interpreter
- [ ] Install a supported Python (this repo: **3.11+**); prefer `pyenv`/`uv` over the system Python
- [ ] `python --version` matches the project's documented floor

## 2. Isolation
- [ ] One virtualenv per project: `python -m venv .venv && source .venv/bin/activate`
- [ ] Never `pip install` into the global interpreter

## 3. Dependencies
- [ ] `pip install -r requirements.txt` completes without resolver warnings
- [ ] Floors (`>=`) for libraries/curricula; exact pins (`==`) for deployed pipelines

## 4. Editor & formatting
- [ ] `.editorconfig` respected (spaces, LF, final newline)
- [ ] `ruff check .` and `ruff format --check .` are clean

## 5. Git hygiene
- [ ] `pre-commit install` so lint runs before every commit
- [ ] `.gitignore` covers venvs, caches, data outputs, `.env`

## 6. Secrets
- [ ] No credentials in the repo — verify with the security workflow's grep patterns
- [ ] `.env` files are local-only and gitignored

## 7. Prove behaviour (the doctor pattern)
- [ ] A `doctor` script exists: interpreter gate → dependency versions → smoke ETL
- [ ] Smoke ETL output compared against a **committed expected file**, not eyeballed
- [ ] Doctor runs in CI on every push; exit code gates the build
- [ ] Doctor output is the first thing pasted into any "environment is broken" ticket

## Doctor pattern (drop-in skeleton)

```python
results = [check_python(), *(check_package(m, v) for m, v in FLOORS.items())]
results.append(compare(smoke_etl(SAMPLE), load_expected(CONTRACT)))
sys.exit(0 if all(r.passed for r in results) else 1)
```
