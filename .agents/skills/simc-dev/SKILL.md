---
name: simc-dev
description: Develop, diagnose, test and review SimulationCraft (simulationcraft/simc) engine changes and PRs. Use for WoW class and spec mechanics, C++ actions, buffs, procs, gear, consumables, SpellDataDump, DBC extraction, Live/PTR behavior, built-in APLs and report correctness. Excludes standalone rotation optimization, WoW addons and APL Lab UI work.
---

# SimulationCraft development

Reply in the user's language. Lead with the conclusion and material limitations, then give supporting paths and symbols. Write code, comments, commit messages and upstream contributions in concise English. Distinguish explanation, read-only review, proposed diff, implementation and publication. Keep reviews read-only. Only mutate GitHub when requested.

For combat-log reconstruction, MDT, route modeling or Raidbots analysis, use `wow-raid-events` if available. Bring the observed events, profile and uncertainty back here for engine work. Either skill can be used independently.

## Establish scope and evidence

**Verify every game mechanic in WoW's in-game Combat Log.** SpellDataDump, DBC, exported WoWCombatLog files and Warcraft Logs can be wrong or incomplete, even when they agree. Use them to form hypotheses and design controls. SimC traces establish simulator behavior only. Apply this rule to previous fixes as well. Mark a mechanic **unverified in game** until a [controlled in-game check](references/testing.md#verify-in-the-game-client) distinguishes the proposed behavior from alternatives. If the journal omits the deciding detail, leave the claim open.

1. Identify the checkout, fork, target branch, merge base, head SHA, local changes and actual executable. Preserve user work and any explicitly requested historical baseline. For PRs, items and consumables start with [review guidance](references/review.md). Inventory all changed behaviors, including registrations, defaults, disabled drivers and generated inputs.
2. State the observable failure, expected behavior and a control that would distinguish competing explanations. For a new feature identify a decision the result would change and try existing input, options, expressions or report fields first. If they suffice, demonstrate the working input before expanding the API.
3. Check current upstream for overlap by aliases, item, driver and spell IDs and code symbols. Search open, closed and merged PRs, issues, related branches and reverts. Use local `git log -S`, `git log -G` and blame. Disclose inaccessible sources. Recheck the target before submission.
4. Match the requested SpellDataDump, generated data, source and runtime. Cite file, lines, IDs, effect numbers and arithmetic. Separate observed SimC behavior, client records, game logs and assumptions. When they disagree, identify the unresolved question and a discriminating test. A DPS gain alone cannot validate a mechanic.

## Choose the implementation

- Read [engine mechanics](references/engine.md) for action lifecycle, scheduling, auras, gear, consumables and extraction. For class work read the relevant section of [DK, DH, Druid, Evoker, Hunter, Mage, Monk](references/classes-a.md) or [Paladin, Priest, Rogue, Shaman, Warlock, Warrior](references/classes-b.md).
- Consult [gastank's commits](references/gastank.md) for modifier parsing, initialization, auras, consumables and Guardian. Verify each precedent against the target branch, later changes and the nearest current example in the same module.
- Trace registration through inheritance, parsing, callback eligibility, scheduling, impact, state changes and reporting. Locate the narrowest owner covering all affected specs. Check existing defaults, helpers, generators and data before adding manual multipliers, callbacks, persistent fields or options. Keep unrelated fixes, instrumentation and APL tuning separate.
- For effects involving multiple actors, cooldowns, absorbs, items or statistics, select relevant [interaction tests](references/interactions.md) before coding. Exercise at least one case where a plausible wrong implementation would still pass a simple single-use test.

## Validate and report

Use [reproduction and regression guidance](references/testing.md). Show the failure on the baseline, the intended event change on the candidate and an unaffected control. Verify the actual tested path, report attribution and measured samples. For broad changes cover shared consumers. Preserve the surrounding code style and check the scope of the final diff. When tests are unavailable, name the static evidence and remaining gaps.

For reviews, report material findings first with file and line, triggering conditions, expected and actual behavior, impact and confidence. Keep verified bugs separate from model assumptions and style advice. Before proposing upstream changes, inspect the final diff and [review checklist](references/review.md).

## Local tools

Run from the skill folder using Python 3.9+ and Git. Both helpers use only the standard library.

```sh
python scripts/preflight.py <repo> --base <local-ref> --class-file druid --spell 441835
python scripts/preflight.py <repo> --report <full-report.json> --expect PTR
```

[Preflight](scripts/preflight.py) reads local Git state, Live/PTR data and optional full JSON. Use a dump stem such as `nonclass`, repeat `--spell`, and read the matching effect blocks. Missing IDs are informational. A nonzero result needs investigation. The report check compares the recorded SHA to HEAD, checks the selected database and hotfix date, build and hash for the simulation and each player, and prints measured fight samples. A match cannot establish that the executable includes local edits. Check actual binary provenance separately.

[Item regression runner](scripts/item_regressions.py) exercises four historical PTR 71569 cases with a supplied local CLI. See [fixtures and applicability](references/interactions.md) before use. For other builds adapt the invariants to the relevant mechanics and data.
