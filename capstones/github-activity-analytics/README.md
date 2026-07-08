# Capstone — GitHub Activity Analytics Pipeline

Turn the free GitHub REST API into a maintainer-health analytics product for
any set of open-source repos: contribution trends, review latency, bus factor.
The API is public, paginated, rate-limited, and occasionally flaky — i.e.,
perfect training.

**Curriculum you'll compound:** phases 04 (retries/pagination/checkpoints —
this API exercises ALL of it), 05-06 (idempotent medallion), 07 (windows for
streaks), 16 (metrics).

## Architecture

```mermaid
graph LR
    GH[GitHub REST API<br/>events · PRs · issues] --> ING[resilient client<br/>ETag cache · rate budget · checkpoints]
    ING --> B[bronze/ndjson envelopes<br/>per repo per day]
    B --> S[silver: typed events<br/>deduped by event id]
    S --> G1[gold/repo_weekly_activity]
    S --> G2[gold/review_latency]
    S --> G3[gold/bus_factor]
    G1 --> M[metrics.yml → scorecard site]
    G2 --> M
    G3 --> M
```

## Milestones
1. **Walking skeleton:** one repo's events → bronze → one weekly count. Commit
   fixture responses the same day (CI never calls GitHub).
2. Grown-up client: `Retry-After`/`X-RateLimit-*` honored, ETag conditional
   requests (free quota!), per-repo checkpoints.
3. Silver: event dedup, actor normalization (bots! `[bot]` suffix policy).
4. `src/bus_factor.py` (tested starter): smallest contributor set covering
   ≥ 50% of commits — the metric maintainers actually feel.
5. Review latency: PR opened → first non-author review (phase 07 windows).
6. Metrics + a static scorecard published via GitHub Pages workflow.

## GitHub Actions notes
- Unauthenticated = 60 req/h: fixtures for CI, `GITHUB_TOKEN` (built-in!) for
  the scheduled run — zero secrets to manage, document the privilege anyway.
- Nightly cron per repo-matrix; upload bronze + gold artifacts; Pages deploy
  for the scorecard.

## Expected outputs
- `data/gold/repo_weekly_activity.csv` — commits/PRs/issues/reviews per repo-week.
- `data/gold/bus_factor.csv` — per repo: the number + who's in the critical set.
- `reports/scorecard.html` — the maintainer-health dashboard.
- Fixture-driven tests green offline; scheduled live run green with the token.
