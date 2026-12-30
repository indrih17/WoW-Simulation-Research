# Provenance and source preservation

## 2026-12-30 · In-game verification of SimC mechanics

At the owner's request, [simc-dev](../.agents/skills/simc-dev/SKILL.md) now requires a [controlled check in the WoW Combat Log tab](../.agents/skills/simc-dev/references/testing.md#verify-in-the-game-client) for new and existing mechanics. Spell records and exported logs can be inaccurate or incomplete. Earlier observations retain their original scope. Agreement across those sources and a passing simulator regression cannot establish in-game verification.

## 2026-12-28 · Iteration boundaries, DoTs and finite target replay

The [iteration controls](../.agents/skills/wow-raid-events/references/iteration-controls.md) supersede the terminal timing in `cca6e38bda5e530023d48e58e3b4341ccfdb895f`. Source logs and original methodology unchanged. The following simulated checks used the same Guardian and Live 12.1.7.71319 CLI identified below. Inputs and trace details remain private. Synthetic tests ship with the skill.

- Ending anchor immunity at or after the iteration boundary could leave an extra zero-damage target on a subsequent iteration. The [invulnerability buff](https://github.com/simulationcraft/simc/blob/c8555c18eb55ec0e7f8795a8124ef17581774f4e/engine/player/player.cpp#L498-L524) updates the target list on start and expiration. A 30 s Thrash control with one add from 1 to 29 s had five unexpected anchor hits in iteration three and none in iteration one at seed 55123. Releasing at 29.999 s eliminated the extra hits. In a separate King's Rest trace a last-millisecond hit at seed 614240 demonstrated why an overlapping zero multiplier is also needed.
- Three Temple logs from 12.1.5 used the same reviewed IDs as below. The default and optional DoT modes passed the direct Thrash set check on iterations 1 and 3, 3756 interior samples combined. In one +21 route the guarded generator versus the original overlay changed mean total DPS by +9.60% and priority DPS by +10.16% for the two classified bosses. Two independent 1000-measurement pairs used seeds 311835/311935 and 811835/811935, 12 threads and a common 1888.852 s duration. This is a route-specific correction to simulated target lists.
- [Hard immunity clears DoTs](https://github.com/simulationcraft/simc/blob/c8555c18eb55ec0e7f8795a8124ef17581774f4e/engine/player/player.cpp#L7341-L7360). A [negative vulnerability value](https://github.com/simulationcraft/simc/blob/c8555c18eb55ec0e7f8795a8124ef17581774f4e/engine/player/player.cpp#L5885-L5888) combined with explicit [retargeting](https://github.com/simulationcraft/simc/blob/c8555c18eb55ec0e7f8795a8124ef17581774f4e/engine/player/player.cpp#L10898-L10922) preserved zero-damage ticks on all five approved phases, with damage elsewhere. Four primary hits preceded a switch in one key, including repeats. Zero hits are not equivalent to IMMUNE for callbacks.
- King's Rest +19 from 12.1.0 used the previous 112-window control with end protection and the second 135765 spawn. Replacing only the selected player's damage and replaying the other players' recorded hits reduced its mean window from 30.355 to 24.553 s. All 96 seeds from 614200 through 614295 stabilized in two passes each. Paired total DPS changed by −251 with standard error 105, priority by −88 with standard error 68. The latter remains inconclusive. An HP-only spawn of 137989 also stabilized on seeds 81810 and 81811. An unchanged party timeline is an assumption and the fitted overlay is profile-specific.

## 2026-12-28 · Fixed-route verification

Starting from `cf551c62202f8a6265f9df105ec3595e4587d216`, the [route checks](../.agents/skills/wow-raid-events/references/route-validation.md) address nine ways a plausible timing match can hide errors. The workflow retains full independent haste pairs, checks key boundaries, separates player evidence, handles quoted names and strictly matched late swing snapshots, models confirmed immunity and reconciles damage budgets, role and buff controls and statistical repeats. Screening thresholds are review heuristics. Original methodology unchanged.

- Private advanced v22 logs from 12.1.0 and 12.1.5 covered 16 selected attempts across eight dungeons. The old reader accepted 12. All 16 were readable after the changes, including two unique zero-HP swing mirrors. One King's Rest +21 fragment had 946.155 s of wall time against a 1902.525 s timer and an encounter after 2.744 s. It failed the full-route check.
- Simulated single-actor Guardian controls used Live 12.1.7.71319, revision `c8555c18eb55ec0e7f8795a8124ef17581774f4e`, CLI SHA-256 `57377A3EC7AD789D18C0644A47AB1710BE2F314F107B981F5361B08465577C7D`. Use the linked commands with `--immune-aura 1289229 --boss-npc 262530 --boss-npc 262822` for the reviewed Temple cases, `--exact` and `iterations=1 threads=1 seed=55123 log=1`. A named dynamic add failed setup. The [event implementation](https://github.com/simulationcraft/simc/blob/c8555c18eb55ec0e7f8795a8124ef17581774f4e/engine/sim/raid_event.cpp#L1433-L1507) resolves static targets and clears debuffs. Three keys had five approved phases with zero damage to the protected actor, positive damage before and after and concurrent damage to other targets. The 64.199 s control previously allowed approximately 5.26 million damage. This establishes timing behavior only.
- Two full haste pairs survived one shortened 25.261 s application. Three drum pairs in another key remained unmodeled. Effect 1 in the same revision's SpellDataDump/allspells.txt showed 15% for 1243972 (lines 463839–463840) and 30% for 32182 (20008–20009). The full proxy produced 0.30 in the trace.
- King's Rest +19 had 89 baseline windows and 23 omitted spawns. Twenty had player contact, 18 had positive player windows. Removing six boss tags, removing Bloodlust and removing combat re-entry buffs separately left timings intact but changed priority availability, Bloodlust gains from 3 to 0 and expected re-entry buff gains from 13 to 1. Across 32 fixed single-iteration traces including all 23 additional windows (seeds 614200–614231), one actor exceeded a totem's full shield plus observed HP damage (1685198 + 1) in 21 traces. This is a diagnostic comparison, not a measured maximum HP.
- Archived JSON2 pairs for the same addition, seeds 54672/97814 and 833200/987561, gave +1.94% total DPS over 12000 measurements per side. The priority delta changed sign across repeats. A separate Live 12.1.0.69933 series (`9218da4`, seeds 88231/22791, 5000 measurements per side) was reported independently. These results do not predict live gains. Logs, player inputs, detailed traces, reports and identifiers remain private. Synthetic tests cover public reproduction of the checks.

## Original methodology

Repository: indrih17/Raid-events-skill. Original main was read on 2026-10-06 at commit `e453c502fa3287296e73e898bd9c706fce614d2c`. Original README Git blob: `248e16dfa99740f6ac6a25f2a3f11491cf553df1`. Its full Russian text is preserved byte-for-byte in [original-methodology.md](original-methodology.md). [Original version](https://github.com/indrih17/Raid-events-skill/blob/e453c502fa3287296e73e898bd9c706fce614d2c/README.md).

The accessible chat “Скиллы и агенты Codex”, conversation ID `6ac46703-e464-83ed-8cf1-e4969a8d3aef`, discussed packaging and migration, not full raw experiment reports. No unavailable research history, player profiles, binaries, seeds or reports was reconstructed by assumption. A linked Gist was not counted as independent evidence for the same README.

The original 17 sections informed the reusable chapters: reconstruction, event modeling, model limitations, APL/reporting, source research and validation. Some original examples are historical and do not define the current skill's scope. The original archive remains Russian by preservation requirement; current user-facing documentation is English.

## Source and tool checks

The dated SimC source audit uses SHA `cafc27227ec08760cb391d6a798e104435c29a87`. It records source facts, not a matching historical binary or game-behavior validation. Generated inputs are teaching overlays; Python checks are not SimulationCraft runs.

Duration_stddev=1 remains the approximate route default; exact diagnostics use fixed bounds. The original cooldown=5160 convention is not universal, so the generator uses finite timestamp starts and a route-length-aware cooldown. Counter semantics require owner/result/aggregation checks.

## Warcraft CLI adaptation

On 2026-10-06 the owner requested useful workflows from aurokin/warcraft_cli. Audited SHA: `dd77084311d169b812c5a3884c8441e595306aae`, package 0.6.0. The content, logs and simulation references adapt its interfaces with SHA links. Upstream source/skill was not republished wholesale. No license file was found in the reviewed upstream tree; external installation does not relicense it.

Pinned CLI dependencies are recorded in the skill's assets. The ignored local environment was installed separately. Wrapper/provider interface checks and live Wowhead spell 10060 and Wiki COMBAT_LOG_EVENT_UNFILTERED reads succeeded after adding tzdata 2026.5 and enabling Python UTF-8 on Windows. WCL credentials and configured SimC engine were absent; report extraction and simulations were not validated. The adaptation was published in commit `4bb65ace0219137c0766499b151d77852bfd1dc3`.

Source text, guides and comments remain distinct from code/runtime evidence. Static APL analysis is not a simulation; WCL summaries do not prove lifetimes and pagination must be checked.

## English scope revision and rename

Later on 2026-10-06 the owner requested an English public skill with WoW in its name, removing Guillotine, invulnerable and haste/RPPM investigations because they were exploratory personal questions. The active skill is now `wow-raid-events`; README, references, templates, generated comments and paths were updated.

Dedicated investigation chapters, case study, historical numeric fixture and focused reproduction overlays were removed from the distributed skill. Their prior contents remain in Git history, including commit `4bb65ace0219137c0766499b151d77852bfd1dc3`; removal is a scope decision, not a claim that the observations were disproved. Generic comparison/extraction tests now use clearly synthetic fictional actions and values, without altering historical results. General route infrastructure remains in the generator because removing it would change the encounter model; it is not presented as a separate mechanism investigation.

The original archive is unchanged. Reusable evidence, target-selection, model and validation guidance remains. Repository publication permission stays scoped to the owner's base rather than becoming permission for users who copy the skill.

## README positioning: 2026-10-09

The owner identified two primary benefits: building Dungeon Route/Raid Events encounter models from logs, and investigating/improving SimulationCraft. README now leads with those workflows and retains source research, APL/build analysis, tooling, installation and evidence guidance as supporting capabilities. It explicitly distinguishes the agent workflow from the bundled Raid Events generator, which is not a raw-log parser or Dungeon Route exporter. Dungeon Route inputs/syntax and proposed engine changes require validation in the selected implementation/build. This is a documentation revision, not a new verified simulation result. A broader name was proposed but not selected; the actual skill name and installation path remain wow-raid-events.

## Runtime validation and combined comparisons, 2026-12-11

On SimulationCraft `77b9685c99c9b3c6f433a383fc6e387577190d7d` with WoW Live `12.1.7.71319`, a synthetic control kept the same player and event line and varied only the fight-style option. With no explicit style, JSON2 included the `UserWave` event and the trace showed both targets spawning at 4.000 seconds. With `fight_style=Patchwerk`, the event and both spawns were absent even though the run completed and still reported the simulator's tank-heal event. The source branch clears `raid_events_str` during initialization. [SimC source](https://github.com/simulationcraft/simc/blob/77b9685c99c9b3c6f433a383fc6e387577190d7d/engine/sim/sim.cpp#L2311-L2319)

```text
simc.exe druid=RouteSmoke spec=guardian level=90 actions.precombat=bear_form actions=thrash max_time=12 fixed_time=1 vary_combat_length=0 desired_targets=1 iterations=1 threads=1 seed=71319 log=1 raid_events=/adds,name=UserWave,count=2,first=4,duration=4,cooldown=60 json2=custom.json
```

For the negative control, add `fight_style=Patchwerk` before the other arguments and change the JSON output filename. Inspect `sim.raid_events` and the summon lines in both runs. This is a runtime-checked synthetic fixture for that revision.

The benchmark guidance comes from a 12.1.7 Guardian comparison that ran individual fixes and a combined build, then re-ran the raid comparison with the exact talents from a logged pull. A manually added talent had activated a mechanic that the logged build did not use. A separate control kept the ally roster identical across arms when testing a mechanic that depended on an allied DoT. The guidance records those controls without publishing the private route input or treating its DPS figures as general results.

## Generated route smoke test, 2026-12-21

The December 11 warning had left the generator unchanged. We tested the [bundled synthetic ledger](../.agents/skills/wow-raid-events/assets/example-timeline.json) on local SimC 1210-01, revision `c8555c18eb55ec0e7f8795a8124ef17581774f4e`, Live 12.1.7.71319, CLI SHA-256 `57377a3ec7ad789d18c0644a47ab1710be2f314f107b981f5361b08465577c7d`. Generate both files with the [example commands](../.agents/skills/wow-raid-events/references/tools-and-examples.md) and repeat with each filename and separate outputs.

```text
simc.exe druid=RouteSmoke spec=guardian level=90 actions.precombat=bear_form actions=thrash route-exact.simc iterations=1 threads=1 seed=71319 log=1 json2=route.json > route.log
```

In the exact overlay, replacing `desired_targets=1` with `active_enemies=1` failed setup (unknown option, exit 70). With `desired_targets=1`, adding `fight_style=Patchwerk` exited 0 but left only tank_heal in JSON2. The corrected overlay exited 0 in both modes with five named adds events and five summons. Exact intervals in seconds were [5,35), [5,37), [14,22), [50,170) and [80,105). Bloodlust ran from 60 to 100. In approximate mode TrashB ended at 38.219 instead of 37. These checks cover one seed and a synthetic actor. They establish neither player combat transitions nor live dungeon behavior.

The coverage comments summarize the union of input lifetimes. They leave individual events intact and expose intervals to review before modeling a combat transition. Timeline validation now rejects sample objects as scalar times, ambiguous GUID whitespace and non-integer schema versions.

## Real-key timeline audit, 2026-12-21

Question: does the existing fixed-window King's Rest +19 scenario reproduce observed group damage windows? The private advanced v22 log (WoW 12.1.0, third start, five players) and its single-key extract gave identical late-inclusive audit output. These are two copies of one run. The scenario already uses damage windows, so this checks reconstruction fidelity on its source run. It provides no independent prediction of another key.

The local CLI was the same c8555c18eb build and binary hash as the generated route test above (Live 12.1.7.71319). Use the existing scenario with GUID comments and fixed duration bounds. Input hashes and the private trace remain local. The following commands use generic filenames.

```text
simc.exe druid=RouteSmoke spec=guardian level=90 actions.precombat=bear_form actions=thrash route.simc iterations=1 threads=1 seed=71319 log=1 json2=kr.json > kr.log
python .agents/skills/wow-raid-events/scripts/audit_route.py combat.txt kr.log route.simc --key 3 > audit.json
```

Over 1840.067 s, 89 of 98 observed GUIDs mapped to simulated actors. The [audit definitions](../.agents/skills/wow-raid-events/references/route-audit.md) yielded 5251.774 observed versus 5218.283 simulated target-seconds, 34.389 seconds with unequal counts and 193.963 versus 193.526 seconds uncovered. Nine log-only GUIDs included two point observations. No private GUIDs, player identities or raw events are bundled.

With the additional --include-late option, periodic damage after a reaction flag change extended one endpoint by 447 ms. Absolute count error on shared GUIDs fell from 0.450 to 0.003 target-seconds. In a separate copy, increasing one inner window from 78.761 to 83.761 s including both bounds raised that error to 5.003 without changing the enclosing group span. This control demonstrates why duration alone can miss a discrepancy. No assertion about attackability or live combat exit follows.

## Shield-aware audit, 2026-12-21

Rechecked the same private v22 key and unchanged SimC trace from the real-key audit above. Use its command with --damage-only to reproduce the earlier 98-GUID scope. Without that flag, the [shield-aware audit](../.agents/skills/wow-raid-events/references/route-audit.md) found 112 GUIDs, including 23 absent from the scenario. The previous nine missing targets absorbed 11,142,939. Another 14 had 985,679 absorbed without ordinary damage records. The group total of 12,128,618 comes from 821 records, independently matched by target, time, attack and amount with multiplicity preserved. The full log and single-key extract agreed.

Nine shields depleted completely and nine reconciled with positive remainders. Five lacked initial snapshots and remain incomplete. The observed first-to-last windows now cover 5371.972 target-seconds versus 5218.283 simulated, with unequal counts for 90.195 seconds. Shared-GUID metrics were unchanged. This supersedes the earlier all-target comparison for the default filter. Neither shield application nor death was used to extend those windows. The separate historical HP-based route was not revised.

## Separate development skill, 2026-12-22

The [simc-dev package](../.agents/skills/simc-dev/SKILL.md) owns implementation and PR guidance. The [encounter skill](../.agents/skills/wow-raid-events/SKILL.md) keeps the log, target and report investigation workflows. Its evidence rules, comparison guidance and WCL pagination checks informed the development testing reference. Both packages remain independently usable. The historical methodology is unchanged.

The four CLI probes were exercised against SimulationCraft PR #12089 at `47bf0d03b4` and an uncommitted local candidate on PTR 12.2.0.71569. All four distinguished the two binaries. These simulator checks do not establish live server behavior. The candidate patch, reports and raw logs are outside this repository.

## Standalone APL tuning

The initial simc-apl-tuning guidance derives from the repository owner's rotation research workflow and the existing encounter and engine skills. Guardian examples are proposed comparisons. They establish no seasonal ordering, damage gain or survival threshold. No new simulation results or private profiles are included.

## Observed windows and active identities, 2026-12-28

Starting from `468bf5ad929093b79a33bc548dde5e50c27f7153`, we tested [automatic extraction](../.agents/skills/wow-raid-events/references/observed-windows.md) and [identity and omission checks](../.agents/skills/wow-raid-events/references/route-audit.md) on the single-start copy of the same private WoW 12.1.0 advanced v22 King's Rest +19 key. The start index is 1 in this copy and 3 in the prior full log. Only aggregates are published. Raw inputs, identifiers, per-player observations, traces and detailed reports stay local.

From the skill folder, run the extraction and timing probe in the linked workflow. Compare the earlier scenario separately with `python scripts/audit_route.py combat.txt kr.log route.simc --key 1 --player self`, adding one `--priority-guid` per spawn marked `type=add_boss` in the existing scenario. These six selected windows are a priority assumption. Repeat without player or priority options and with `--damage-only` for the legacy control. The original trace is from `c8555c18eb`, Live 12.1.7.71319. Every pre-existing metric agreed with the respective archived shield-aware and damage-only reports.

- The 1840.067 s key yielded 112 observed GUIDs, 109 positive windows, three points, 14 connected groups and three selected buff gains. The original scenario contained 89 GUIDs. Active sets agreed for 95.098276% of the key. Its 23 omissions contributed 154.137 target-seconds, distinct from 154.587 target-seconds of total symmetric difference.
- The selected player's records covered 20 omissions. For 17, the same player and spell appeared on another target in the same millisecond. Sixteen coincided with a retained target and five with a selected boss. These are timing associations. They do not prove a single cast, melee access or a DPS effect.
- The new fixed proxy ran on SimC 1210-01 `e6e41a3ae6` (reported short revision), Live 12.1.5.70575, hotfix 2026-10-28/70575, CLI SHA-256 `b4a55d50403dd0ceb29c262cffc87c2cc02069b1f31310829cb35373b8ac83fd`. JSON2 and the CLI trace confirmed all 109 actors. One dismissal was 1 ms early. The second and third Bloodlust gains were 1 ms early. The first matched. This checks timing on the source run, without claiming independent validation of gameplay or boss classifications.
- As a negative control, exchanging the first and last positive target mappings in memory left count agreement unchanged and exposed 180.371 s of equal counts with different identities. No source was modified.
- A positive direct hit on the anchor preceded invulnerability at zero in the earlier trace and in the unguarded `actions=thrash` probe. The documented timing probe with `if=time>0` had no such hit. Generated comments now describe the requested schedule. Check actual ordering before using any APL for performance comparisons.

The comparison tool used to flatten empty inputs and ignore mismatched spell IDs. Each input must now contain cases and IDs must agree. An extracted Thrash row (77758) compared with a relabeled copy had zero damage delta. A deliberately changed ID and an empty first file both failed. Earlier SimC reports also contained zero IDs on auto attacks, retained as unverified identities.
