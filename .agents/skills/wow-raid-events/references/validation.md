# Validation

For an observed Mythic+ key follow the [fixed-route checks](route-validation.md) before interpreting priority or total DPS.

## Timeline

Check key boundaries, clock conversions, unique spawn identity, chain pulls, target origin, phase windows, player access, Bloodlust and confidence. Compare generated starts/ends against the ledger. Distinct lifetimes must not be merged merely for a cleaner profile.

## Configuration

Inspect the expanded input for duplicate assignments, finite starts, valid duration bounds and evidence-supported boss classifications. Check how the selected fight style initializes the event list. In a smoke run, match expected event types and names against the report and inspect actual spawns, despawns and buff applications at representative timestamps. A successful exit or unrelated default event can coexist with a missing custom route. Account for jitter in approximate mode and verify that the baseline anchor contributes no fictitious damage.

Match each summon to the first corresponding dismissal in its lifetime. In the bundled single-spawn example on `c8555c18eb`, the trace repeats dismissal lines and prints cleanup dismissals at 300 s. Counting every line would inflate deaths. JSON2 event names can also differ from actor names by a spawn suffix. See the [optional engine check](tools-and-examples.md).

## Execution and reports

Run a compatible parser/smoke check and inspect warnings. Confirm the intended player, gear, talents, actions and event settings were used. Then inspect a debug timeline and the statistical series appropriate to the metric. Preserve commands, exit status, logs and reports. Compare target-specific damage, active time and owner/action/result scopes.

Label artifacts as teaching overlay, parsing checked, simulated or historical observation. A Python unit test or source-reading pass does not validate an encounter in SimC. Do not publish untested syntax as a working profile. See [scripts](tools-and-examples.md), [reproductions](minimal-repros.md) and [source audit](source-audit-2026-10-06.md).
