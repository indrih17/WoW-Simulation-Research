# Paladin through Warrior

Snapshot [daf8a6c742](https://github.com/simulationcraft/simc/tree/daf8a6c742/engine/class_modules). Paths are relative to `engine/class_modules/`. Recheck the symbols on the selected branch. Match profile, APL, seed, duration and build for each pair. Compare events by time, source, target and state at the trigger.

## Paladin

Start at `holy_power_consumer_t` in `paladin/sc_paladin.hpp`. Before changing Holy Power spending, check each constructor's `triggers_*` flags and `background` status.

- **Holy.** `paladin_t::validate_actor` in `paladin/sc_paladin.cpp` rejects Holy even in experimental mode. `paladin/sc_paladin_holy.cpp` still contains `holy_shock_t` with `holy_shock_damage_t` and `holy_shock_heal_t` branches. Expect validation failure on this revision.
- **Protection.** In shared `paladin/sc_paladin.cpp`, `shield_of_the_righteous_t` requires a shield and grants the buff regardless of the hit result. Check duration and armor in `shield_of_the_righteous_buff_t`. Compare a miss and a hit, then inspect Shining Light stacks from the background action. In `paladin/sc_paladin_protection.cpp`, test that `avengers_shield_base_t::composite_da_multiplier` applies `ferren_marcuss_fervor` only at `chain_target == 0` on two targets.
- **Retribution.** In `paladin/sc_paladin_retribution.cpp`, `divine_storm_t::execute` schedules Tempest separately. A successful Second Sunrise roll starts `second_sunrise_icd` and queues an echo at +200 ms. Compare spends, echoes and Crusade stacks. The constructors differ in `triggers_crusade_stacks` and `triggers_righteous_cause`.

## Priest

See `priest_action_t`, `priest_spell_t` and `priest_action_state_t` in `priest/sc_priest.hpp`. In `priest/sc_priest.cpp`, `priest_t::validate_actor` blocks Holy and Discipline without `allow_experimental_specializations` regardless of role. It checks `ROLE_HEAL` separately. The healing model is marked outdated. Use experimental mode for the first two controls.

- **Discipline.** In `priest/sc_priest_discipline.cpp`, `penance_base_t::snapshot_state` captures `bolts` with Harsh Discipline and `snapshot_mult` with Power of the Dark Side. Compare `tick_time` as charges increase and the buff expires mid-channel. Include the initial tick. Debug output shows `bolts + 1`.
- **Holy.** In `priest/sc_priest_holy.cpp`, `holy_fire_t::execute` swaps in `dummy_cooldown` during Empyreal Blaze. Verify restoration of the original cooldown and stack consumption only for `!proc`. Trace Chastise reduction separately through `do_holy_word_cdr`.
- **Shadow.** In `priest/sc_priest_shadow.cpp`, follow `shadowy_apparition_base_t::trigger` through `impact` to `shadowy_apparition_damage_t`. Child damage state is created at impact. Switch targets mid-flight and check `parent_target`, `can_trigger_shadeburst` and the actual Shadeburst recipient.

## Rogue

In `sc_rogue.cpp`, shared logic lives in `rogue_action_t` and hit state in `rogue_action_state_t`. Resolve virtual dispatch. The base has stubs for Deal Fate and Shadow Clone.

- **Assassination.** `rupture_t::composite_dot_duration` uses `get_combo_points()` and `get_exsanguinated_rate()`. The APL's `new_duration_expr_t` uses current CP and remaining duration with a 130% cap. Compare predictions against actual refreshes across CP values and check `trigger_venomous_wounds` on ticks.
- **Outlaw.** In `blade_flurry_attack_t`, `secondary_targets_only()` excludes the primary. Live caps secondaries using Blade Flurry effect 3 and Dancing Steel. The `is_ptr()` branch sets `aoe = -1` and scales above the threshold by `sqrt(softcap_targets / (n_targets + 1))`. Test both neighbors and the threshold. Separate `blade_flurry_instant_attack_t` from damage copies.
- **Subtlety.** `shadowstrike_t` checks `STEALTH_BASIC` for range and damage bonuses. Compare Stealth and Shadow Dance at equal distance. Separate the primary strike, `trigger_weaponmaster` and `shadow_clone_attack()`.

## Shaman

In `sc_shaman.cpp`, inspect `shaman_action_t`, `shaman_action_state_t` and the owner. Ancestors and players can share action names.

- **Elemental.** Find `lava_burst_t : public shaman_spell_t`. In `composite_target_crit_chance`, active Flame Shock on `target` forces 1.0 and carries a TODO. Compare two targets with different DoT states at impact. Separate `lava_burst_overload_t`. Use an explicit APL to hold priority fixed because `is_ptr()` selects `shaman_apl::elemental_ptr` or `shaman_apl::elemental`.
- **Enhancement.** In `stormstrike_base_t`, `mh` and optional `oh` execute on `execute_state->target` with `stormblast_trigger`. When dual wielding, count hits per hand and repeats from `stormflurry_event_t` separately.
- **Restoration.** `shaman_t::validate_actor` restricts Restoration with `ROLE_HEAL` unless experimental mode is enabled. Compare `chain_heal_t` on targets with and without `td( t )->heal.riptide`. Riptide effect 3 supplies the multiplier. Limit conclusions to the tested action.

## Warlock

See `warlock/sc_warlock.hpp` and `warlock/sc_warlock_init.cpp` for the actor and initialization. Shared `warlock_spell_t` and the examples below live in `warlock/sc_warlock_actions.cpp`. Check summons in `warlock/sc_warlock_pets.cpp`.

- **Affliction.** In `agony_t::tick`, a hit checks `progress_rng.agony_energize`. Trace the resource grant and `trigger_aura_applied_callbacks`. With `wowv() >= wowv_t( 12, 2, 0 )`, Pure Agony can add a stack before the normal increment. Compare per-DoT stacks and shared shard gains on one and many targets.
- **Demonology.** In `hand_of_guldan_t`, inspect `hand_of_guldan_state_t`, `shards_used`, `imp_delay_event_t` and the `wild_imp_spawns` queue. Match summons to the captured spend. Delays accumulate in 1–2 ms increments during meteor execution despite an older 0.18 s comment.
- **Destruction.** In `chaos_bolt_t`, inspect `havoc_rancora_mul_adjust` with `bugs`, Touch of Rancora and Havoc. Compare the original and the copy with `bugs` on and off, then check the next ordinary cast. Verify restoration of `base_aoe_multiplier`.

## Warrior

In `sc_warrior.cpp`, `warrior_action_t` uses `dbc->wowv()`. Compare the selected data with the relevant 12.0.5, 12.1.0 and 12.2.0 thresholds. Both builds can take the same branch.

- **Arms.** In `mortal_strike_t`, a primary crit with Fierce Followthrough queues `make_event` to grant the buff after hit resolution. Trace consumption of the previous buff and application of the new one. Repeat with only a secondary crit.
- **Fury.** Trace the four `rampage_attack_t` hits in `rampage_parent_t` in OH/MH/OH/MH order from effects 2–5. Separately inspect `rampage_attack_aoe_t` from effects 6–9 and Rampaging Ruin branches around 12.1.0. Compare one multi-target cast with and without Whirlwind.
- **Protection.** In `shield_block_t`, `shield_block_2` supplies extra charges. Reuse calls `extend_duration_or_trigger`. Overlap two charges and check remaining duration and block results on hits before and after expiration.
