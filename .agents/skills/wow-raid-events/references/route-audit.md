# Audit a route against a combat log

Use [audit_route.py](../scripts/audit_route.py) after [reconstruction](combat-log-reconstruction.md) or [automatic extraction](observed-windows.md). Keep the original scenario unchanged. Capture one English SimC CLI trace with the same time origin and end as the key. Use fixed bounds for a timing control. A jittered trace describes one realization. Run from the repository root with a compatible player profile.

```text
simc.exe player.simc route.simc iterations=1 threads=1 seed=71319 log=1 > trace.txt
python .agents/skills/wow-raid-events/scripts/audit_route.py combat.txt trace.txt timeline.json --key 3 > audit.json
```

Use UTF-8 for all files including redirected output. Omit `--key` for one start. Count every CHALLENGE_MODE_START from 1, including failed attempts. Use one file per run. Retain the input hashes, SimC build, player, command and trace locally. Output contains full target, attacker and shield owner GUIDs. Share only reviewed aggregates.

## Input contract

- Advanced CLEU v22, M/D/YYYY HH:MM:SS.mmm with an optional constant trailing digit recorded separately. Confirm the suffix convention for the source before use. Time zero is the selected start. The successful matching end determines wall duration, independent of timer penalties. Check roster size, clock changes, missing lines and logging gaps separately.
- Use the exact generator ledger or supply a simple .simc file with a `# GUID <spawn-guid>; evidence` line immediately before each named count=1 adds event. The tested engine appends 1 to each such actor name. Every simulated actor must map uniquely. Aggregated packs, recurring names, additional enemy summons and unmatched scenario/trace sets require manual reconciliation. Never align by NPC name or order. The tool reads the actual trace for timing.
- The observed window spans first to last qualifying damage or absorption event, including intervening silences. It uses group affiliation bits 0x7, hostile destination bit 0x40, Creature/Vehicle GUIDs and SWING_DAMAGE, SWING_DAMAGE_LANDED, SPELL_DAMAGE, SPELL_PERIODIC_DAMAGE, RANGE_DAMAGE or SPELL_ABSORBED. Both swing records can affect extrema. This is a group proxy, including affiliated summons. Review individual player access separately.
- Check `last_nonhostile_ms`. Rerun with `--include-late` to extend previously hostile targets to later group damage records before key end. Periodic damage can persist through a flag change. Neither variant proves attackability or death. Single-time observations remain points with zero integrated duration.
- The trace must contain one DPS Ranking section and end on the same millisecond. Pair each enemy summon with its first dismissal. Ignore duplicate dismissals at that time and cleanup at key end. Check [anchor and runtime behavior](validation.md) separately.

See [fixed-route checks](route-validation.md) for v22 quote handling, the narrow exception for matched post-death swing snapshots, fragment screening, static bosses and runtime reconciliation.

## Shield evidence

The default includes shield hits even when no damage reaches HP. Repeat with `--damage-only` for the previous window rule. This sets `key.absorbs` to null. A mirrored MISSED with reason ABSORB, an absorbed field on DAMAGE and a shield snapshot never add to the absorbed total. Missing SPELL_ABSORBED records can therefore leave gaps. HP damage stays separate in `contact`.

Read `key.absorbs.by_target` and `group_total` for eligible absorbed amounts. `absorb_only` lists GUIDs without a qualifying ordinary damage record. Zero-amount swing damage records can still exist on shielded targets. Each cycle groups a destination, shield caster and shield spell ID. Its group records are [milliseconds, attacker GUID, attack spell ID or swing, absorbed amount]. Preserve equal records and separate pets unless ownership is established. The v22 layouts tested have 19 fields for swings and 22 for spells, counting the event name. The third field from the end gives the absorbed amount.

Compare the initial BUFF amount with the remainder at removal. A balanced cycle has `delta = initial - remaining - total = 0`, using all sources for that shield, including external attackers. A nonzero remainder can be valid. Missing snapshots are incomplete. Equal application snapshots before damage count once. Refreshes, dose changes or conflicting applications mark the cycle ambiguous. Review mismatches and ambiguous cycles against raw events before assigning shield budgets. An aura alone never opens an attack window. Do not convert a whole shield into HP or assume every target was in melee range.

## Read the report

All intervals are half-open. Arrays of paired metrics use [log, SimC]. Deltas use SimC minus log. Start with `log_only`, `sim_only` and `point_only`. Inspect `by_guid_ms` as [log start, log end, sim start, sim end, start delta, end delta]. Equal counts can hide different identities.

Compare `all` with `common` (shared GUIDs). Each `segments_ms` row gives [start, end, log count, sim count]. Integrate count over time for target-seconds and absolute count difference for absolute target-seconds. `different_seconds` counts unequal time once regardless of magnitude. `equal_count_pct` includes shared downtime. Zero-target time is the complement of covered windows in the key.

Compare `equal_set_pct` with `equal_count_pct`. The sweep checks full active GUID sets on every interval between changes at millisecond resolution. `different_set_seconds` includes `equal_count_wrong_set_seconds`. Each `set_mismatches_ms` row contains [start, end, missing GUIDs, extra GUIDs]. `symmetric_difference_target_seconds` integrates missing plus extra counts. Swapping one target for another for one second costs two target-seconds even when counts agree. Points stay outside the integral.

Inspect `positive_anchor_hits` for [summoner name, time in ms, amount] from positive English `hits Enemy` damage lines against the summoning enemy. A hit can precede invulnerability at zero. An empty list covers only recognized direct hit lines. Check ticks, other actors, state changes and report attribution separately.

`pull_proxies` groups touching or overlapping positive observed windows across the key. Compare each group's span with the simulated span of its matched members. Missing groups have null deltas. A ledger also provides `ledger_pulls` by declared label on shared GUIDs, preserving chain pulls. Review membership and target-seconds even when span deltas are zero. Neither grouping proves combat transitions. Do not repair the original route automatically.

## Assess missing targets

Add `--player self` or an exact player GUID and repeat `--priority-guid` for independently selected priority spawn GUIDs. Missing priority input leaves priority fields null. Unknown selections fail. `missing_impact.targets` ranks log-only GUIDs by observed duration, including points. For each, compare absorbed amount and overlap with other observed targets, retained targets and other priority targets. Each overlap uses a union of log windows to avoid double counting. Across different missing GUIDs the sum measures target-time. A priority flag covers the full selected window. Check phase-specific priority separately.

Player evidence requires the selected source GUID. Pets are excluded. `same_ms_multi_target` rows give [ms, spell ID, event types on missing target, other GUIDs] for a common timestamp and spell, excluding swings. `also_on_retained` and `also_on_priority` summarize those coincidences. Inspect periodic ticks, absorbed records and simultaneous actions before inferring shared AoE or a common cast. Distinct timestamps are neither hit counts nor cast counts. No record proves continuous access. Estimating DPS or priority displacement requires a controlled simulation.
