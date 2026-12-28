# Reconstruct observed windows

Use [reconstruct_route.py](../scripts/reconstruct_route.py) for one advanced v22 Mythic+ key. Follow the [clock, affiliation, shield and damage rules](route-audit.md). Run from the skill folder. Keep the original file read-only. The output path must be new. Ledger and audit JSON contain private full GUIDs, names and timestamps. Publish reviewed aggregates only.

```text
python scripts/reconstruct_route.py combat.txt --key 1 --player self --output observed.json
```

Count starts from 1, including failed attempts. Omit `--key` for a single start. Use `--player self` for one unambiguous player with the mine affiliation bit in qualifying attacks or tracked buff recipients. Alternatively supply an exact player GUID from the roster or affiliated evidence. Without a selection the ledger preserves buff transitions and leaves the modeled Bloodlust list empty. Verify `key.players` from COMBATANT_INFO against the wider `players` evidence list. Pets stay separate.

## Review the draft

1. Check build, suffix, duration and missing events. Use one ledger per sensitivity variant. Repeat with `--include-late` for later non-hostile records and examine any death conflicts.
2. Review `pull_proxies` before generating events. Each group contains the GUIDs in a connected span of touching or overlapping positive windows. A chain can connect multiple actual pulls. Check [engagement, origin, boss phases and access](combat-log-reconstruction.md) independently.
3. Each target has start/end in **seconds** and separate ordinary damage, absorption and selected-player bounds in **milliseconds**. Death markers remain separate. A missing player bound supplies no evidence about reachability. Preserve `point_only` for review. A single timestamp adds zero integrated time and receives no synthetic lifetime. A ledger with only points cannot generate a route.
4. Generated actor names are stable within this ledger. Only recognized Creature/Vehicle GUID layouts supply NPC IDs. Review the observed names, kind, origin, pull and evidence. Unknown kinds use generic adds in the observation proxy. Set `kind` to `boss` only with independent evidence. To graduate to a regular ledger, document and classify every target, resolve point observations, and remove the `observed_windows` model marker. Keep the original draft.
5. Check `bloodlust_events` and `bloodlust_pairs` by recipient, source and spell. Candidates are 2825, 32182, 80353, 264667 and 390386. Supply additional verified full-strength IDs with repeated `--lust-id`. The generator keeps independent 40 s pairs within 100 ms and flags unmatched, refreshed, overlapping or shortened applications for review. Drums 1243972 stay separate even if explicitly listed. Check [completeness, player windows, immunity and actual buff strength](route-validation.md).

## Check the result

For selected finite targets include `--budget-npc ID` during extraction. Follow the [iteration controls](iteration-controls.md) before running statistical series or trying a phase that retains DoTs.

After reviewing the draft, opt in to an observation proxy. This example uses a one-action timing probe. Use a compatible CLI and UTF-8 output.

```text
python scripts/build_route.py observed.json --observed --exact --output proxy.simc
simc.exe druid=RouteSmoke spec=guardian level=90 actions.precombat=bear_form "actions=thrash,if=time>0" proxy.simc iterations=1 threads=1 seed=71319 log=1 json2=proxy.json > trace.txt
python scripts/audit_route.py combat.txt trace.txt observed.json --key 1 --player self > audit.json
```

Check JSON2 event names, summons, dismissals, anchor hits and buff transitions. The timing probe guards its first action because an action and anchor invulnerability can both run at zero. Verify ordering on the actual build. The probe does not validate a production APL. Keep the original scenario as a separate comparator. Agreement on the source key measures reconstruction fidelity only. A matching timeline alone cannot establish geometry, HP, priority damage or DPS.
