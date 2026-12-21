# Audit a route against a combat log

Use [audit_route.py](../scripts/audit_route.py) after [reconstruction](combat-log-reconstruction.md). Keep the original scenario unchanged. Capture one English SimC CLI trace with the same time origin and end as the key. Use fixed bounds for a timing control. A jittered trace describes one realization. Run from the repository root with a compatible player profile.

```text
simc.exe player.simc route.simc iterations=1 threads=1 seed=71319 log=1 > trace.txt
python .agents/skills/wow-raid-events/scripts/audit_route.py combat.txt trace.txt timeline.json --key 3 > audit.json
```

Use UTF-8 for all files including redirected output. Omit `--key` for one start. Count every CHALLENGE_MODE_START from 1, including failed attempts. Use one file per run. Retain the input hashes, SimC build, player, command and trace locally. Output contains full target GUIDs. Share only reviewed aggregates.

## Input contract

- Advanced CLEU v22, M/D/YYYY HH:MM:SS.mmm with an optional constant trailing digit recorded separately. Confirm the suffix convention for the source before use. Time zero is the selected start. The successful matching end determines wall duration, independent of timer penalties. Check roster size, clock changes, missing lines and logging gaps separately.
- Use the exact generator ledger or supply a simple .simc file with a `# GUID <spawn-guid>; evidence` line immediately before each named count=1 adds event. The tested engine appends 1 to each such actor name. Every simulated actor must map uniquely. Aggregated packs, recurring names, additional enemy summons and unmatched scenario/trace sets require manual reconciliation. Never align by NPC name or order. The tool reads the actual trace for timing.
- The observed window spans first to last qualifying damage event, including intervening silences. It uses group affiliation bits 0x7, hostile destination bit 0x40, Creature/Vehicle GUIDs and SWING_DAMAGE, SWING_DAMAGE_LANDED, SPELL_DAMAGE, SPELL_PERIODIC_DAMAGE or RANGE_DAMAGE. Both swing records can affect extrema. No damage amounts are summed. This is a group proxy, including affiliated summons. Review individual player access separately.
- Check `last_nonhostile_ms`. Rerun with `--include-late` to extend previously hostile targets to later group damage records before key end. Periodic damage can persist through a flag change. Neither variant proves attackability or death. Single-time observations remain points with zero integrated duration.
- The trace must contain one DPS Ranking section and end on the same millisecond. Pair each enemy summon with its first dismissal. Ignore duplicate dismissals at that time and cleanup at key end. Check [anchor and runtime behavior](validation.md) separately.

## Read the report

All intervals are half-open. Arrays of paired metrics use [log, SimC]. Deltas use SimC minus log. Start with `log_only`, `sim_only` and `point_only`. Inspect `by_guid_ms` as [log start, log end, sim start, sim end, start delta, end delta]. Equal counts can hide different identities.

Compare `all` with `common` (shared GUIDs). Each `segments_ms` row gives [start, end, log count, sim count]. Integrate count over time for target-seconds and absolute count difference for absolute target-seconds. `different_seconds` counts unequal time once regardless of magnitude. `equal_count_pct` includes shared downtime. Zero-target time is the complement of covered windows in the key.

`pull_proxies` groups touching or overlapping positive observed windows across the key. Compare each group's span with the simulated span of its matched members. Missing groups have null deltas. A ledger also provides `ledger_pulls` by declared label on shared GUIDs, preserving chain pulls. Review membership and target-seconds even when span deltas are zero. Neither grouping proves combat transitions. Do not repair the original route automatically.
