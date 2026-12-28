# Test fixed routes across iterations

Use these controls after [reviewing the ledger](observed-windows.md) and before [comparing DPS](route-validation.md). Run from the skill folder. Keep the executable, profile, logs and outputs local. Use trusted SimC inputs only. Check the build and archive the complete inputs including files referenced by profiles.

## Terminal immunity

The generator ends anchor immunity and the final post-lifetime immunity of static bosses 1 ms before the simulation ends. A `vulnerable` event with `multiplier=-1` starts 2 ms before the end and covers the release. On the tested engine this suppresses damage while allowing the invulnerability buff to expire before reset. Leave real active targets alone. The extra event can still affect ordering, target selection and callbacks during the final millisecond. Use integral millisecond durations and at least 3 ms for the route and any terminal exclusion.

An invulnerable enemy can reappear in an AoE hit list after reset even if its damage remains zero and the reported active count looks correct. A single `log=1` run cannot test this. Review `iteration_guards` in the audit and runtime report. A missing release or multiplier calls for a later-iteration check.

```text
python scripts/check_aoe.py reviewed.json --simc simc.exe --iterations 3 --seed 55123 > aoe.json
```

[check_aoe.py](../scripts/check_aoe.py) generates an exact overlay and a separate Guardian Thrash probe. It runs one iteration and then N iterations on one thread with `debug_each=1`, verifies the CLI iteration marker and reads the last trace of each run. Allow room for temporary debug output. For an existing dynamic route pass `--scenario fixed.simc` with one GUID comment per add, fixed bounds, no actor and no APL. For a generated DoT proxy pass `--preserve-dots` and the ledger.

Each sampled direct impact group is compared with the expected actor multiset at its own timestamp, including zero-damage hits. The hard mode excludes immune bosses. The DoT proxy keeps them but requires zero damage. Review the histogram, extra and missing actors and skipped timestamps within 1 ms of an edge. A mismatch returns exit 1. No interior samples or an inconsistent timeline are errors. This probe assumes stacked targets and uncapped direct Thrash. It does not certify every timestamp, attack or build. Check the production actor separately.

## Preserve periodic effects during an approved phase

By default `invulnerable` removes a boss from the normal candidate list and clears periodic effects. For a reviewed encounter with another available boss, compare it with a zero-damage proxy. Export a standalone action list from the matching player and build. Use fresh output names. Do not load another APL after the combined file.

```text
python scripts/build_route.py reviewed.json --observed --exact --output hard.simc
simc.exe actor.simc save_actions=rotation.simc hard.simc iterations=1 threads=1 seed=55123 output=export.txt
python scripts/build_route.py reviewed.json --observed --exact --preserve-dots --apl rotation.simc --output soft.simc
simc.exe actor.simc soft.simc iterations=1 threads=1 seed=55123 log=1 json2=soft.json > soft.trace
python scripts/audit_route.py combat.txt soft.trace reviewed.json --key 1 --player self --preserve-dots > audit.json
python scripts/verify_run.py reviewed.json soft.trace soft.json --preserve-dots --primary-action bear_melee > verify.json
```

The generator accepts action lines and comments with one default `actions=`. It prepends phase-limited `retarget` rules, preferring a boss without the vulnerability aura. It requires another boss covering each interval within 1 ms. Only the interior approved phases use `vulnerable,multiplier=-1`. Off-window exclusion remains hard. Avoid other vulnerability modifiers in this control. Check exported rotation equivalence first. To isolate the phase choice, test the same retarget instructions on the hard overlay as a matched control.

Specify a genuine single-target primary attack for the selected player. Inspect retarget schedules, primary attacks on both sides, zero ticks and positive damage before and after each phase. A hit before the first scheduled switch can reflect latency. Repeated hits after switching, missing switches or missing alternative primary attacks fail verification. Examine same-time ordering and refreshes in the trace. Zero hits can still proc effects, consume target slots or alter APL decisions. The proxy does not reproduce the game's IMMUNE result. Avoid treating the measured delta as the isolated cost of clearing DoTs.

## Refit a finite target window

Use [replay_budget.py](../scripts/replay_budget.py) for selected dynamic spawns. Reconstruct the log with the selected player and repeated `--budget-npc ID` options. This retains effective HP hits as private `[milliseconds, source GUID, amount]` records under `contact.hp_events`. Choose exact spawn GUIDs from that ledger. Match the simulated player's name to the logged character independently.

```text
python scripts/reconstruct_route.py combat.txt --key 1 --player self --budget-npc NPC_ID --output budget.json
python scripts/replay_budget.py budget.json --actor actor.simc --simc simc.exe --player Probe --guid SPAWN_GUID --seed 12841 --seed 39117 --output fit
```

Replace the placeholders. Use a new output directory. With no `--scenario` the tool generates an exact group proxy. Review and classify bosses first. To keep an existing fixed dynamic baseline, add `--scenario fixed.simc` with [GUID comments](route-audit.md). Selected windows must match the group contact bounds. Repeat `--guid` for joint fitting. Use clean standalone actor and encounter files, absolute paths for included dependencies and a single simulated player.

- Require a screened group key, one observed death and no external HP damage, healing or ambiguous affiliated nonplayers. An HP-only target needs effective damage equal to one stable maximum HP. A shielded target needs one balanced, depleted group shield present at first contact. The budget is the full shield plus effective observed HP loss. A one-point observed loss does not establish one maximum HP. Do not combine renewed, partial or overlapping shields into a single pool.
- For each seed remove the selected player's real damage from both HP and shield records. Keep everyone else's measured hits. Merge the simulated player's positive damage, process the group first on ties and set the proposed end to 1 ms after exhaustion, capped at the original end. A remaining budget means the log provides no evidence for a later end.
- Re-run the whole encounter using the same seed after changing only selected duration triplets. Reconcile JSON2, trace, roles and window edges each pass. Inspect `prefix_changed` if the earlier damage changed, including through synthetic HP or earlier deaths. A stable end can still have last-hit excess. The tool records it without reducing reported damage.
- `report.json` records input hashes, commands, seed histories, proposed ends, unresolved budgets and paired DPS differences. Inspect all warnings. A repeated nonstable state or the pass limit returns exit 1 and withholds the mean overlay. For stable runs inspect `seed-N.simc` and `mean.simc`. The latter is a calibration for this profile, with the original encounter comments retained. Revalidate it with independent statistical series and the fitted timings. Preserve the observed ledger separately. Check newly exposed gaps and retargeting. The procedure holds other players' behavior fixed and cannot predict a full group's reaction to earlier deaths.
