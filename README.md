# WoW Simulation Research

Three portable Codex skills connect combat-log observations to tested SimulationCraft changes.

| Skill | When to use it |
| --- | --- |
| [wow-raid-events](.agents/skills/wow-raid-events/SKILL.md) | Reconstruct Mythic+ pulls and analyze Warcraft Logs, MDT, Raidbots, profiles and APLs. |
| [simc-dev](.agents/skills/simc-dev/SKILL.md) | Implement and review C++ mechanics, items, consumables, class modules, built-in APLs and game data extraction. Compare Live and PTR results. |
| [simc-apl-tuning](.agents/skills/simc-apl-tuning/SKILL.md) | Investigate action priorities, resource use and tank tradeoffs. Tune or simplify standalone APLs across profiles. |

## Tune a rotation

Start with one contested decision. Keep the baseline reproducible, screen small variants and confirm gains on independent runs. Use [priority analysis](.agents/skills/simc-apl-tuning/references/priority.md), [experiment design](.agents/skills/simc-apl-tuning/references/experiments.md) and [tank tradeoffs](.agents/skills/simc-apl-tuning/references/tanks.md). This skill is documentation only. It can use existing SimC APL Lab projects or standalone SimC inputs.

## Build encounter models from logs

[Check later iterations](.agents/skills/wow-raid-events/references/iteration-controls.md) for extra AoE targets, compare damage immunity with a DoT-preserving proxy and replay measured party damage to refit a finite add window.

[Validate fixed routes](.agents/skills/wow-raid-events/references/route-validation.md) against combat logs, runtime traces and JSON2. Check fragments, player access, immune phases, shield budgets, priority damage and independent DPS repeats.

Reconstruct key boundaries, pull composition, distinct target spawns, chain pulls, boss phases, spawned adds, Bloodlust and downtime. Use MDT to contextualize planned initial composition while keeping the combat log as the source of observed events.

Choose between **Dungeon Route** for a health-driven model and **Raid Events** for observed time windows. The choice matters: fixed lifetimes answer damage under the same windows, while a health-driven route can answer questions about changing kill times only with appropriate target health and group-damage assumptions.

The intended result is an evidence-backed pull table, documented model inputs and an encounter profile with explicit uncertainty and verification status. For Dungeon Route, verify the format and required inputs against the selected implementation/build. Do not infer missing HP from target lifetimes. For Raid Events, [draft observed windows from an advanced v22 log](.agents/skills/wow-raid-events/references/observed-windows.md), review uncertain targets and [audit active GUID sets and missing targets](.agents/skills/wow-raid-events/references/route-audit.md).

Read: [combat-log reconstruction](.agents/skills/wow-raid-events/references/combat-log-reconstruction.md), [event modeling](.agents/skills/wow-raid-events/references/event-modeling.md), [model choice](.agents/skills/wow-raid-events/references/model-limitations.md), [validation](.agents/skills/wow-raid-events/references/validation.md).

## Investigate and improve SimulationCraft

Start with a reproducible discrepancy, the exact checkout and the data used by the executable. Trace the effect through [engine mechanics](.agents/skills/simc-dev/references/engine.md), find a current precedent in the module, and test [interactions](.agents/skills/simc-dev/references/interactions.md) with a positive and a negative control. Use [testing guidance](.agents/skills/simc-dev/references/testing.md) and the [review checklist](.agents/skills/simc-dev/references/review.md) before proposing a patch.

Class notes cover [Death Knight through Monk](.agents/skills/simc-dev/references/classes-a.md) and [Paladin through Warrior](.agents/skills/simc-dev/references/classes-b.md). [Selected gastank commits](.agents/skills/simc-dev/references/gastank.md) provide historical examples. Verify each precedent against the target revision.

## Supporting capabilities

- **WoW source research:** retrieve spell/item/NPC information, API documentation, guides and log data through Wowhead, Warcraft Wiki, Warcraft Logs, Method/Icy Veins, Raider.IO, Lorrgs, Blizzard and CurseForge. See [CLI setup](.agents/skills/wow-raid-events/references/warcraft-cli.md), [content research](.agents/skills/wow-raid-events/references/warcraft-content.md) and [WCL events](.agents/skills/wow-raid-events/references/warcraft-logs.md).
- **Simulation and build analysis:** inspect APLs and talents, compare profiles and consume shared Raidbots reports. See [SimC/Raidbots](.agents/skills/wow-raid-events/references/warcraft-simulation.md) and [APL/reporting](.agents/skills/wow-raid-events/references/apl-and-reporting.md).
- **Reproducible tooling:** generate overlays, extract action statistics, compare aligned metrics and validate the package. See [scripts and examples](.agents/skills/wow-raid-events/references/tools-and-examples.md).

The research tools retrieve external data on demand. The development helpers inspect a local SimC checkout, report or binary supplied by the user.

## Install and use

Open this repository in Codex and invoke the relevant skill. For another project, copy the desired complete skill folders from `.agents/skills/` to that project's `.agents/skills/`. Each skill works independently. Include its references, scripts and any assets.

Example requests:

> Use $wow-raid-events to reconstruct this Mythic+ run from its combat log. Build a pull table, choose Dungeon Route or Raid Events for the question, and document missing inputs, uncertain windows and validation status.

> Use $simc-dev to review this item PR against its base. Check every registration and show a reproducible failure before suggesting a fix. Keep the review read-only.

> Use $wow-raid-events to reconcile these casts and buff applications, then use $simc-dev to reproduce the discrepancy and test a local correction.

> Use $simc-apl-tuning to compare Mangle and Thrash priority on one, two, three and five targets. Check the mixed tier set separately and leave the baseline unchanged.

Documentation and generated comments are English. The assistant can respond in the user's language.

## Tools

The development helpers use Python 3.9+ and the standard library. The preflight also requires Git. See [simc-dev](.agents/skills/simc-dev/SKILL.md) for arguments. The item regression runner requires a trusted local CLI with historical PTR build 71569.

The encounter tools use Python 3.10+ and the standard library.

```text
python .agents/skills/wow-raid-events/scripts/build_route.py .agents/skills/wow-raid-events/assets/example-timeline.json --exact --output route.simc
python .agents/skills/wow-raid-events/scripts/compare_results.py .agents/skills/wow-raid-events/assets/example-comparison.json
python .agents/skills/wow-raid-events/scripts/extract_action.py report.json --player YOUR_PLAYER --action YOUR_ACTION --label baseline --output baseline.json
python .agents/skills/wow-raid-events/scripts/check_repository.py
python -m unittest discover -s .agents/skills/wow-raid-events/scripts/tests -v
```

Use `reconstruct_route.py` to draft a ledger and `build_route.py` to generate an overlay after review. Bundled data is explicitly synthetic. Generated overlays require a real player profile and compatible SimC engine validation.

The optional Warcraft CLI needs Python 3.12+ and dependencies. Follow [setup](.agents/skills/wow-raid-events/references/warcraft-cli.md). Recreate its ignored virtual environment after copying or moving the skill. WCL requires credentials and SimC runs require a configured engine binary; installing the CLI alone provides neither.

## Evidence and maintenance

Combat logs establish observations; MDT and route plans do not prove actual lifetimes. Fixed-window simulations do not automatically predict how extra player damage shortens group kill times. Keep units, owner, aggregation, versions and uncertainty explicit. Source reading, parsing checks and simulation runs have different verification status.

See [repository rules](AGENTS.md), [maintenance scope](.agents/skills/wow-raid-events/references/knowledge-maintenance.md), [provenance](source/provenance.md) and [validation record](source/validation-record.md). The original Russian methodology is preserved unchanged in [source/original-methodology.md](source/original-methodology.md) as a historical archive, not the current skill entrypoint. Individual exploratory investigations removed from the active skill remain recoverable in Git history.
