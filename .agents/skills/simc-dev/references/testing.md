# Reproductions and regressions

## Verify in the game client

1. State the competing predictions for each mechanic, including fixes under re-review. Pick a positive case and a control that give different observable results. Record Live or PTR, client build, date, talents, gear, buffs, resources and targets. Change one condition at a time.
2. Open the Combat Log tab inside WoW and check filters, sources, targets and event types. Reproduce both cases. Keep the relevant lines with timestamps and a screenshot, recording or direct transcription from that tab. For random effects record repeats and eligible opportunities. Check visible buffs, cooldowns or resource values alongside the journal when needed.
3. Compare the in-game observations with the predictions, exported logs, spell data and SimC separately. Exports and parsers may omit or misrepresent events. A missing line alone cannot establish that an event never occurred. If evidence conflicts, repeat with tighter controls and retain the discrepancy.
4. Report the game result per claim and build separately from the simulator regression result. With no client observation, an ambiguous journal or insufficient trials, mark it **unverified in game** and give the smallest remaining test. Never infer a hidden implementation from a matching visible outcome.

## Establish a matched baseline

1. Preserve input order, profile, APL, talents, equipment, scenario, options and SHA in isolation. For PTR, place `ptr=1` before actor creation. In APL Lab use an earlier-loaded file so the /simc export starts with the character declaration. On a PTR item lookup followed by a BCP failure, check database selection and ID first.
2. Check the actual binary path, CLI header, report and source. Inspect `CMAKE_HOME_DIRECTORY`, cached C++ standard and build type in reused build trees. A stale Git banner can survive incremental linking. For a definitive before/after result build both revisions with equivalent flags, dependencies and data. For an older binary, identify unchanged paths and dependencies, disclose the mismatch and limit the claim to that build. Hash delivered binaries when installation is requested.
3. See CMakeLists.txt and .github/workflows/build.yml. Example CLI build for the reference revision from the repo root, using a fresh dedicated directory.

```sh
cmake -S . -B build-local -DBUILD_GUI=OFF -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=20
cmake --build build-local --config Release --target simc
```

With Visual Studio check the Release subdirectory. Enable tests separately when needed. If asked to install both CLI and Qt GUI, verify behavior and hashes at both destinations and list included and missing changes.

4. Reduce to the minimum conditions and one distinguishing action. Use an explicit binary path, a valid local profile and unique output paths per run. Example for PTR in an isolated output directory.

```sh
simc ptr=1 item_db_source=local repro.simc iterations=1 threads=1 deterministic=1 seed=12345 fixed_time=1 max_time=30 vary_combat_length=0 desired_targets=1 debug=1 log=1 output=before.txt json=before.json
```

Check exit status, warnings, rejected options, actual actor, duration, casts and triggering events. Ensure the fixture exercises the suspected branch. A missing proc on an unequipped item proves nothing. Debug and logging can force a single iteration. Disable both for a separate statistical run.

5. Specify an observable invariant before changing code. Demonstrate failure on the baseline, success on the candidate and stability of a neighboring case. Check talent/set off, a sibling spec, one and many targets, cap boundaries, loss of the last target, one and multiple iterations as applicable. Use [interaction tests](interactions.md) for cross-effects. For shared engine changes expand across the relevant .github/workflows/spec_test.yml matrix. Add the smallest useful regression to existing tests when in scope. Finish with an uninstrumented normal profile.

## Measure the mechanism

- If normal logs are insufficient, instrument an isolated diagnostic build. Record time, iteration, actor and target IDs, source, cast/chain index, result, chance, ICD remaining, old/new stacks, charges and actual resource changes. Capture existing values. A second RNG call or state-changing query for logging can perturb the result.
- Reconcile events with actual JSON samples. Compare starts, refreshes, consumption and uptime separately. Use the denominator appropriate to each metric, including zero-event iterations when computing unconditional rates. For probabilities report successes, eligible trials and uncertainty. Cluster correlated outcomes by fight. Reuse seeds for debugging, then repeat across independent seeds. After RNG consumption diverges, equal seeds alone cannot establish event pairing.
- For DPS or balance, compare within each build/profile baseline and give total and priority damage, uncertainty, sample counts and meaningful defensive tradeoffs. Check the first divergent event before assigning cause. For WCL match event types, fight windows, source, target, pets, buffs, crits, mitigation, absorbs and overkill. Distinguish cast starts, successes, damage events and aura transitions. To distinguish server models, pick a case where they predict different results.

## Match logs to simulator events

- For Warcraft Logs record site, report, fight, difficulty or key level, source, target, owner, spell IDs, filters, date and known build. Identify the clock before matching report-relative milliseconds to fight or dungeon time. Mark the inspected interval. Finish all pages for totals, check cursor advancement, and label incomplete or truncated queries. Empty rankings only describe the applied filters.
- Keep events sharing a timestamp. Preserve event type, actor, recipient, pet instance and multiplicity. For paired rewards reconcile applications **and refreshes** on the owner with all recipients. Look for two distinct recipients before assuming one pending mark can explain every grant. Separate cast, shield application, damage absorbed and remaining shield at removal. Test whether children arrive at different times.
- To distinguish two absorb priorities, find both effects active on one actor and a hit where the orders predict different charge consumption, break or residual damage. Reconcile mitigation, block, other shields and maximum HP at the hit. Treat self-damage as a separate source. A health sample after simultaneous healing may hide the minimum.
- Track the pre-pull aura, encounter reset, first gain, second gain and steady cadence separately. A regular recharge period does not imply a full stack at pull or a full period before the first gain. In a dungeon distinguish the key start from later pulls. Recheck that both effects still overlap in a regression fixture after changing their initialization.
- Keep callback successes, action executions (`num_executes`), direct results (`num_direct_results`), hits and ticks separate. Verify result categories and child ownership. The ratio of mean counts weights fights by the denominator. A mean of per-fight ratios gives each included fight equal weight. Specify how zero denominators were handled.
- For several fixes compare the combined build directly with a common baseline, keeping the expanded input and roster identical. Summing isolated deltas can misstate effects that interact through resources, cooldowns or target selection. Retain the single-change runs to explain differences.

## Regression examples

Recheck the target SHA before treating any historical issue as current.

- [Claw Rampage](https://github.com/simulationcraft/simc/pull/12038). With p=0.2, ten independent rolls give 1−0.8¹⁰ ≈ 89.26% chance of at least one success. An ICD after success permits retries after failures. Count eligible casts, attempts and accepted procs separately for Feral Swipe and Guardian Thrash under the required aura. `chain_target == 0` selects the first chain target. Test a first-target miss and a second-target hit before reusing this guard.
- [Gore](https://github.com/simulationcraft/simc/pull/11931). In `trigger_gore_t::impact`, roll success leads to a trigger and an independent Mangle reset. Count ICD rejections, restored charges and extra casts with and without Harnessed Rage. A simulator trace alone cannot settle the server rule.
- [Twin Claw](https://github.com/simulationcraft/simc/pull/12056), [Lunar Beam](https://github.com/simulationcraft/simc/pull/12050), [Moonless Night](https://github.com/simulationcraft/simc/pull/12055). Compare the Raze cast target and last AoE target, recipients across consecutive pulses and Moonfire ownership. Changing recipients alone does not establish uniform sampling. Check [Moonfire](https://github.com/simulationcraft/simc/pull/12054) against the scheduled next swing.
- [Guardian](https://github.com/simulationcraft/simc/pull/12052) and [Feral](https://github.com/simulationcraft/simc/pull/12053). A shared Dreadful Wound label admitted two modifiers. Compare 1.08 × 1.15 with the intended spec-specific factor while holding the target modifier fixed. For [Moon Guardian](https://github.com/simulationcraft/simc/pull/12049) check the energize source and where its amount is evaluated.
- [Killing Blow](https://github.com/simulationcraft/simc/pull/12045), [Lunar Wrath](https://github.com/simulationcraft/simc/pull/12051), [MID3](https://github.com/simulationcraft/simc/pull/12033). Separate the damage coefficient, actual extra spend and spend accumulator. Test Maul, Raze, Ravage, Ironfur, a free cast, threshold ±1, remainder, aura cap, pre-spend stacks and missiles that land.
- Rogue in sc_rogue.cpp and SpellDataDump/rogue.txt. For Goremaw's Bite 426591/426593 change bleed coverage with the same primary, then switch primary. For Fatebound 1249093 repeat the same events at 0 and 40.1 s in 60 and 120 s fights. Separate max_time/2, end-of-sim cleanup and encounter-start interrupts. For Venomous Wounds 79134 compare the effect 1 tick to effect 2 in energy.regen_combined, accounting for tick period and poisoned bleeds. For Destiny Defined 454435 distinguish the observed poison roll from its intended Outlaw applicability.

## APL and defense

- Trace the source of generated data. Use profiles/generators for standard profiles. Follow APL includes, engine/class_modules/apl scripts and generate_apl_modules_ci.sh. At the reference revision CI generates DH and Elemental, while Druid includes .inc files. ConvertAPL.py expects actions and comments. Keep full profiles out of converter input. Verify conditions, ordering and Live/PTR dispatch after generation.
- Check talent and action availability independently of cooldown.up or dot.refreshable. Compare the first differing decision, GCD state, cooldown schedule, shapeshifts and downtime. Use the actual raid_events for routes. Validate Patchwerk trends on the target scenario.
- At `player_t::resource_gain` reconcile amount, before/after and overflow, including losses to Shapeshifting. Trace `player_t::assess_damage`, `player_t::do_damage` and `collect_dmg_taken_data` for pre-absorb `result_mitigated` and final `result_amount`. Check armor at each hit, school, bleeds and absorbs. Average stacks may increase while coverage drops at a burst. Separate target armor and attacker K, check applicability and the DR cap. Prove the scenario actually produces incoming attacks.
