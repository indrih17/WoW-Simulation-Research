# Verify a fixed route before comparing DPS

Use the [observed ledger](observed-windows.md), the [timeline audit](route-audit.md) and a single English SimC trace together. Run from this skill directory. Keep source logs, identifiers, per-target budgets and raw reports private. Archive input hashes, executable hash, revision, data build, exact command, stdout and JSON2 together.

## Review the log

- `key.completeness` compares successful encounter ends against repeated `--expected-encounter ID` arguments. Supply independently confirmed encounter IDs for this build. A failed pull is distinct from a missing kill. Verify the roster, first boss, deaths, penalties, loading gaps and restarts. A new start inside the selected attempt is an error. Start and end markers never establish coverage alone.
- Screening flags an unmatched encounter, a first encounter within five seconds, missing expected kills, a nonpositive timer or an absolute timer/wall difference above 15% of wall duration bounded to 120–300 seconds. These are review thresholds. A roster other than five gives `unchecked` unless stronger flags require `review`. Even `screened` does not certify completeness. The generator blocks `review` unless `--fragment` is explicit. Never extend the timeline using the timer.
- The [v22 reader](../scripts/log_checks.py) accepts doubled and backslash-escaped quotes and preserves other backslashes. It checks actor fields, flags and advanced damage positions. Keep the line number on failures. Nested combatant records supply only the roster prefix.
- A late `SWING_DAMAGE_LANDED` after death can retain a zero-HP snapshot without extending the window. Require one unused source snapshot in the preceding 50 ms with matching source, destination, amount, raw amount and overkill, plus the correct snapshot GUIDs. This bound is a pairing heuristic. Inspect `late_swing_mirrors`. Other eligible post-death damage blocks extraction, including the late flag variant.

## Separate party and player evidence

```text
python scripts/reconstruct_route.py combat.txt --key 1 --player self --output group.json
python scripts/reconstruct_route.py combat.txt --key 1 --player self --access player --output personal.json
```

`group_ms` retains the original bounds. `player_ms` uses positive HP damage and attributed absorption by this actor. A player window can shrink, collapse to a point or disappear. Compare both on an unchanged baseline by joining the same additional GUIDs and replacing only their reviewed bounds. Regenerating the whole route with `--access player` also changes the original targets and pull groups.

Inspect `contact.player_attacks`. Direct, periodic, absorbed and independently declared proc IDs (`--proc-id ID`) can overlap. A matching ABSORB miss can identify a periodic shield hit. Without a unique type, keep `unresolved`. Never add the miss to absorbed damage. Separate affiliated nonplayers until ownership is established. A direct event need not prove melee reach. Missing attacks, a long gap, ticks and procs alone cannot establish geometry.

## Preserve one actor across an immunity phase

Review enemy buff pairs with party IMMUNE evidence. Supplying `--immune-aura ID` asserts independent confirmation that the aura blocks damage. Approve only complete same-caster applications with at least one IMMUNE and no positive party damage or absorption inside the half-open interval. Exclude ambiguous refreshes. A single miss or silence alone is insufficient. Supply `--boss-npc ID` only for verified boss types. Review every matching spawn. Flags that take IDs are repeatable.

```text
python scripts/reconstruct_route.py combat.txt --key 1 --player self --boss-npc NPC_ID --immune-aura AURA_ID --output reviewed.json
python scripts/build_route.py reviewed.json --observed --exact --output fixed.simc
simc.exe actor.simc fixed.simc iterations=1 threads=1 seed=55123 log=1 json2=run.json > trace.txt
python scripts/audit_route.py combat.txt trace.txt reviewed.json --key 1 --player self > audit.json
python scripts/verify_run.py reviewed.json trace.txt run.json > verification.json
```

Replace the ID placeholders. For a classified ledger omit `--observed`. The generator requires strictly interior, disjoint, non-touching phases and fixed lengths. A named static enemy stays invulnerable outside its lifetime and during approved phases. The tested engine resolves names before dynamic adds exist. It can halt players and clear debuffs on entering immunity. Actor identity survives, debuff continuity is unsupported. Inspect targeting, incoming damage, resource state and time-zero actions separately. Avoid using this mode to infer tank survivability or exact DoT carryover.

The timeline audit measures presence including immune time. [Runtime verification](../scripts/verify_run.py) checks actual transitions within 1 ms, damage before, inside and after each phase and damage elsewhere during it. A missing positive control is a warning. A positive hit during immunity is an error.

## Check roles, effects and damage

For multi-iteration use, check [terminal immunity and sampled AoE membership](iteration-controls.md). That guide also covers the optional DoT mode and iterative replay of selected HP or shield budgets. The ordinary verification report leaves all measured damage intact.

- Supply one fixed `log=1` run with its own JSON2. The trace must retain the full English event stream and DPS ranking. For another fixed scenario pass `--scenario fixed.simc` with one GUID comment per count-one add and both duration bounds fixed. This uses the scenario's own selection and timings for comparison with the ledger evidence. Use the ledger directly for static bosses. Check omitted targets with the timeline audit.
- Pass each independently reviewed `--priority-guid GUID`. Otherwise roles follow the ledger or declared scenario. Compare the JSON2 add list and static names with the trace. Sum positive player hits and ticks by mapped actor over the whole key. Compare total and selected-boss damage divided by wall time with JSON2 within 0.01 DPS. Missing priority DPS stays null. Resolve pet ownership and unsupported trace formats before attribution.
- Bloodlust uses the selected recipient's full pairs as a party proxy. Verify gain times, losses before fight end and the 0.30 value. Do not equate 15% drums with 30% Bloodlust. For additional gains pass `--buffs buffs.json`, for example `{"Probe":{"killing_strikes_combat":[0,60000]}}`. Use sorted integer milliseconds from independent expectations. A hidden buff missing in JSON2 can still be checked in the trace. Check recipients individually if party schedules differ.
- Inspect `by_guid` even when verification exits successfully. Compare each source and the sum against effective observed HP damage plus recorded absorption. Exclude overkill and duplicate landed snapshots. Check balanced shield pools, remaining values, refresh ambiguity and per-cycle damage separately. Cycle windows can overlap and include HP damage. Never sum simulated cycle subtotals across overlapping shields. The snapshot allowance uses a single sampled maximum HP, a conservative reported healing allowance including overheal and all complete shield pools. A shield proxy may itself appear as maximum HP. Neither comparison proves a hard HP cap. Incomplete cycles or changing HP limit inference. Warnings never truncate simulated damage.
- Exit 1 indicates mismatches, including a flagged fragment. Invalid inputs give a CLI error. Archive warnings and inspect unmodeled pairs even on exit 0.

## Compare repeated statistical runs

```text
python scripts/compare_runs.py --player Probe --action incarnation_guardian_of_ursoc --pair a1.json b1.json --pair a2.json b2.json > comparison.json
```

Use separate single-player fixed-duration statistical runs with independent positive seeds, identical non-scenario inputs and at least two measured iterations each. Use enough iterations for the normal approximation. [Comparison](../scripts/compare_runs.py) groups by revision, realm, game data and hotfix hash. Each pair requires matching settings and actor data. Each side must repeat its own exported event signature. JSON2 may omit APL text, role options and event timestamps. Check the original expanded inputs and random streams separately. Keep the matching trace checks for each variant. Repeated `--action NAME` records times and targets from the exported sequence only. This is a sample, never a distribution of casts.

The 95% interval uses the difference of independent means plus or minus `1.96 × hypot(SE_A, SE_B)` with JSON2 `mean_std_dev`. Pool means by measured counts, propagating independent standard errors with the same weights. This excludes encounter-model uncertainty. Report each pair alongside its build's pooled estimate. `replicated` requires at least two independent pairs, every interval excluding zero in the same direction and a consistent pooled direction. Otherwise report `single_series`, `not_replicated` or `unavailable` separately for each metric. Never combine builds or replace a missing priority result with zero.
