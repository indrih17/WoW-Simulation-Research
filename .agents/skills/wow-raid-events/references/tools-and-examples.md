# Scripts and examples

Use the [iteration controls](iteration-controls.md) for the Guardian Thrash probe, phase-specific retargeting and same-seed finite-budget replays.

For fixed-route JSON2 use [trace verification and independent series](route-validation.md). Keep [verify_run.py](../scripts/verify_run.py) diagnostics separate from [compare_runs.py](../scripts/compare_runs.py) statistical reports.

Offline scripts require Python 3.10+ and the standard library. Run repository examples from its root. The optional [Warcraft CLI](warcraft-cli.md) separately requires Python 3.12+ and network dependencies.

## Compare normalized metrics

```text
python .agents/skills/wow-raid-events/scripts/compare_results.py .agents/skills/wow-raid-events/assets/example-comparison.json
python .agents/skills/wow-raid-events/scripts/compare_results.py baseline.json variant.json --json
```

Each file requires integer schema_version=1 and a nonempty cases list. The first case of the first file is baseline. Each case requires label, action, owner, num_executes, num_direct_results, damage and damage_scope. Counters are numeric means or objects with numeric mean. Reject negative/nonfinite/bool/missing values and duplicate labels. Action, owner and damage scope must agree.

Require matching `spell_id` values across all cases, including missing on only one side. Null and omitted both mean unavailable. SimC can emit zero for auto attacks. Compare all-zero or all-unavailable cases only by name, owner and scope, flagged `spell_id_checked=false`. Positive IDs must match exactly. Check aggregation and child attribution separately.

The tool reports ratio of means and absolute/percentage deltas; zero denominators are undefined/null. It does not infer significance, confidence intervals or causality. Damage/result is intentionally not treated as a physical metric when direct/compound scope is unknown. The bundled comparison uses explicitly synthetic values and fictional action labels.

## Extract one action

```text
python .agents/skills/wow-raid-events/scripts/extract_action.py report.json --player YOUR_PLAYER --action YOUR_ACTION --label baseline --output baseline.json
```

Supported layout is `sim.players[].stats` with children; pet stats require explicit --pet via stats_pets. Exactly one player/action match is required. The tool does not search arbitrary layouts or sum parent/child damage. Layout was checked against [report_json.cpp](https://github.com/simulationcraft/simc/blob/cafc27227ec08760cb391d6a798e104435c29a87/engine/report/json/report_json.cpp#L273); other versions may require an adapter.

Default damage-field is actual_amount, which can include direct/tick contributions. Compound amount can aggregate children. Neither default means direct-only damage. Sample objects must have mean; sum/count are not substitutes. Missing fields are rejected unless --missing-zero explicitly declares the supported zero assumption. Output records selected path, owner, spell ID, source hash and assumptions. Tests use synthetic reports.

## Build a route overlay

Start from [observed windows](observed-windows.md) for automatic v22 extraction. Review the draft before opting into `--observed`. The following examples use an already classified ledger.

After simulation, [audit the trace against a combat log](route-audit.md) for missing spawns, absorbed attacks, shield balances, count differences, target-seconds, downtime and pull durations.

```text
python .agents/skills/wow-raid-events/scripts/build_route.py .agents/skills/wow-raid-events/assets/example-timeline.json --output route.simc
python .agents/skills/wow-raid-events/scripts/build_route.py .agents/skills/wow-raid-events/assets/example-timeline.json --exact --output route-exact.simc
```

Input schema_version=1 contains duration, targets and optional absolute bloodlust timestamps. Each target requires guid, name, pull, start, end, kind trash/boss, origin initial/spawned, confidence confirmed/estimated and evidence. Optional npc_id is null when unknown. Fixture identities are explicitly synthetic; do not substitute them for real GUIDs.

Reject duplicate GUIDs/name collisions and require `0 <= start < end <= duration`. Names are safe ASCII with a P01-style suffix. Different windows are not merged. Default lifetime jitter is duration_stddev=1; --exact fixes bounds. Starts use finite timestamps, baseline infrastructure spans the route, boss events are classified explicitly, and Bloodlust uses fixed 40-second bounds.

The generator accepts an already reconstructed ledger. It does not parse raw logs, establish evidence truth, define geometry/priority, predict party kill times or preserve arbitrary state across replacement actors. Choose uncertain bounds as declared sensitivity variants before generation. Output remains a teaching encounter overlay until validated with a real player profile and compatible engine.

## Repository checks

```text
python .agents/skills/wow-raid-events/scripts/check_repository.py
python -m unittest discover -s .agents/skills/wow-raid-events/scripts/tests -v
```

Checks cover simple name/description frontmatter, portable file links, required resources, synthetic fixtures and the archived original Git blob. Tests cover arithmetic, scopes, invalid values, ambiguous extraction, target identities, windows and scheduling. The default checks run offline. In a standalone copied skill, source preservation is checked only when the repository archive is present.

The [example timeline](../assets/example-timeline.json) is synthetic. Both generated modes ran on SimC `c8555c18eb` (Live 12.1.7.71319). Use `desired_targets=1` for the anchor and omit explicit fight styles throughout the input on this build. The generator prints [nominal coverage and gaps](event-modeling.md) as comments.

For an optional engine check, set `SIMC_EXE` to the absolute path of a compatible SimC CLI and run the unittest command above. The test checks JSON2 event names, summons, dismissals and Bloodlust in the English trace. It expects fixed ends only in exact mode. Inspect trace format changes before diagnosing a timing failure. Without this variable the engine test is skipped.
