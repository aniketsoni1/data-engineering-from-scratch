# Capstone — Customer 360 Data Mart

Three systems know the same humans by different names: CRM (email), the web
shop (account id), support tickets (email OR phone, typed by hand). Build the
identity resolution + conformed mart that gives every team one customer truth.

**Curriculum you'll compound:** phases 02 (modeling), 08 (upserts + UNKNOWN
member), 09 (SQL models), 15 (PII discipline), `patterns/deduplication`.

## Architecture

```mermaid
graph LR
    CRM[crm_contacts.csv] --> N1[normalize<br/>emails · phones]
    SHOP[shop_accounts.csv] --> N2[normalize]
    SUP[support_tickets.csv] --> N3[normalize]
    N1 --> IR[identity resolution<br/>union-find on shared identifiers]
    N2 --> IR
    N3 --> IR
    IR --> XREF[xref: source_id → customer_360_id]
    XREF --> DIM[dim_customer_360<br/>survivorship rules per attribute]
    DIM --> M1[mart: customer_summary]
    XREF --> M2[mart: activity_timeline]
```

## Milestones
1. **Walking skeleton:** two sources, exact-email matching, one xref table.
2. Normalization pass (`src/identity.py` starter is tested): lowercase emails,
   strip dots-in-gmail decision (document it!), E.164-ish phones.
3. Union-find clustering on shared identifiers (starter implements it) —
   transitive: A↔B via email, B↔C via phone ⇒ one customer.
4. Survivorship: per attribute, which source wins? (CRM for name, newest for
   address, most-complete for phone — write the table, test each rule.)
5. Marts + quality gates: xref completeness, no identifier in two clusters,
   PII inventory of the mart (phase 15's scanner).
6. The demo: one messy human across all three systems resolves to ONE row.

## GitHub Actions notes
- Nightly rebuild; the interesting artifact is `xref_diff.md` — which
  customers merged/split vs yesterday (merges are irreversible-ish: review!).

## Expected outputs
- `data/gold/dim_customer_360.parquet` — one row per resolved human.
- `data/gold/xref.parquet` — every source id → customer_360_id (audit trail).
- `reports/resolution_report.md` — cluster size histogram (a 40-identity
  cluster is a bug, not a power user), merge/split diff, unresolved queue.
- Quality gates: every source row lands in exactly one cluster.
