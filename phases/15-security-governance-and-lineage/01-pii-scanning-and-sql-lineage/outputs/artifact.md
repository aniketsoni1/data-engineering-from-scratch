# Artifact — PII Response Runbook

## Standing inventory (run continuously, not annually)
- [ ] Scanner wired into bronze ingestion: every new column scanned on arrival
- [ ] Findings triaged weekly: confirm / dismiss with a reason (both are recorded)
- [ ] Confirmed PII columns tagged in the catalog: {kind, lawful_basis, retention}
- [ ] Free-text columns sampled quarterly by a human (regexes can't read prose)
- [ ] Lineage regenerated from SQL on every merge (it's two regexes — no excuses)

## Deletion request checklist (clock starts at receipt)
1. **Locate** (day 0-2): scanner inventory + lineage closure from every table
   holding the subject's identifiers → the blast-radius list
2. **Verify** (day 2-5): for each table: direct PII, derived aggregate, or backup?
   Aggregates without identifiers usually survive; document the reasoning per table
3. **Delete** (day 5-20): delete at sources → rebuild downstream from clean sources
   (medallion rebuildability = compliance feature); expire backups per retention policy
4. **Prove** (day 20-25): re-run the scanner + a targeted search for the identifiers;
   archive the empty result WITH the lineage graph as evidence
5. **Respond** (before day 30): confirmation to the subject; internal ticket closed
   with artifacts attached

## Scanner precision rules (why yours over-fires)
- Card numbers: regex AND Luhn. 16 digits ≠ a card.
- Match-rate threshold ≥ 0.8 of non-empty values; report the rate, not just the hit
- Name hints raise confidence; they never create card/IP findings alone
- person_name findings are always "medium" — humans confirm names
- Track dismissals: a column dismissed twice with reasons stops appearing

## Lineage taint queries (the two you'll run forever)
```text
blast_radius(source)   = transitive closure of "reads from" starting at source
pii_reachable(table)   = does any path connect a confirmed-PII source to table?
```
Paste the Mermaid graph in every compliance ticket. Pictures end arguments.
