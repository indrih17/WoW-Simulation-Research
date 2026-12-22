# Death Knight through Monk

Source snapshot [daf8a6c742](https://github.com/simulationcraft/simc/tree/daf8a6c742/engine/class_modules). Paths are relative to `engine/class_modules/`. Resolve the actual owner and version in the target checkout. These are implementation notes and suggested controls. Validate game behavior independently.

## Death Knight — `sc_death_knight.cpp`

Trace `runes_t::consume`, `runes_t::time_to_regen` and `death_knight_t::replenish_rune`. A refund must leave both the resource and the regeneration queue consistent. The include for `sc_death_knight_live.inc` is commented out in this snapshot.

- **Blood.** In the player's `death_strike_t final`, `execute` calls `trigger_drw_action` outside the `hit_any_target` guard. The `death_strike_heal_t` path is inside it. Compare a hit and a miss under Dancing Rune Weapon. Count mirrored attacks and heals separately.
- **Frost.** In `obliterate_t`, two-handed and dual-wield setups select different child spells. Compare main-hand and off-hand delays with the `total_delay` passed to `consume_killing_machine`. Check both hits and consumption for a single proc.
- **Unholy.** `festering_strike_t` and its replacement `festering_scythe_t` share `festering_base_t::execute`. Inspect `was_replaced` and the change in `lesser_ghoul_ready` per cast on one and many targets.

## Demon Hunter — `sc_demon_hunter.cpp`

`soul_fragment_t` separates `fragment_activate_t` and `fragment_expiration_t`. Account for travel before a fragment is available.

- **Havoc.** `chaos_strike_base_t::execute` schedules hits through `delayed_execute_event_t`. Cover `annihilation_t` too. Compare Essence Break at cast time and at each impact.
- **Vengeance.** `soul_cleave_t` caps consumption at `max_fragments_consumed`, transfers the actual count into `damage_state->da_multiplier` and schedules damage. Check zero, cap and cap + 1. Trace Frailty per hit. Instant consumption carries a TOCHECK comment.
- **Devourer.** In `collapsing_star_t`, inspect the nested `collapsing_star_damage_t`. With Impending Apocalypse, the primary target (`chain_target == 0`) schedules a buff 1.2 s later. On three targets check one event per primary impact and the separate secondary multiplier.

## Druid — `sc_druid.cpp`

Unroll the action template chain including form selection and each `trigger_*` layer. For APL dispatch, `druid_t::is_ptr` compares `dbc->wowv()` with `dbc::client_data_version( false )`. See `apl/druid/druid.cpp` for the includes.

- **Balance.** `lunar_eclipse_t` and `solar_eclipse_t` test `lunar_eclipse_override` in opposite directions. Then `eclipse_base_t::ready` checks the active buff. Try both buttons before, during and after Eclipse.
- **Feral.** Trace `ravage_fb` in `ferocious_bite_t` and `ravage_ferocious_bite_t::energy_modifier`. The energy modifier is zero on secondary targets. Hold combo points fixed on three targets and vary available energy.
- **Guardian.** In `trigger_gore_t::impact` a successful roll resets Mangle independently of the return from `buff.gore->trigger`. Count rolls, accepted triggers, resets and consumption in `mangle_t::execute` separately. Record the AoE target index.
- **Restoration.** The default APL focuses on DPS. Supply explicit healing actions. A Germination recast in `rejuvenation_t::execute` selects a HoT via `td( target )->hots`. Check the second application, refresh of the shorter HoT and switching allies.

## Evoker — `sc_evoker.cpp`

Follow `empowered_charge_t` and `empowered_release_t` for the player, then `empowered_pet_charge_t` and `empowered_pet_release_t` for copies.

- **Devastation.** Look for `reduction_from_empower` in the player's `fire_breath_t`. Higher ranks move periodic damage into the initial hit. Compare initial damage, duration and tick count at two ranks. Cone geometry carries a TODO.
- **Augmentation.** In `ebon_might_t`, check `ebon_value` across 12.1.0 and removal of other casters' contributions through `allied_ebons_on_me`. Compare one recipient with one and two Augmentation players. The default APL has a separate 12.1.5 boundary.
- **Preservation.** `preservation` in `apl/apl_evoker.cpp` is empty. The heal role needs `allow_experimental_specializations=1` and explicit actions. In `evoker_heal_t::composite_target_multiplier`, mastery applies at a strictly lower target health percentage. Test equality and just below.

## Hunter — `sc_hunter.cpp`

For the shared `kill_command_t`, separate pet actions, Tip of the Spear changes and Wildfire Bomb cooldown adjustments. Exercise both Beast Mastery and Survival.

- **Beast Mastery.** In `kill_command_t::execute`, trace `pets::active` for the main pet, Animal Companion and Nature's Ally. Match player commands against each pet's attacks before and after the temporary ally despawns.
- **Marksmanship.** The nested `aimed_shot_aspect_of_the_hydra_t` in `aimed_shot_t` consumes Lock and Load even without benefiting. Check stacks before the main shot and after the extra shot on one and two targets.
- **Survival.** `wildfire_bomb_t` checks MID1 4pc before `wildfire_bomb_base_t::execute` consumes Tip of the Spear. Test the final stack. Precombat travel time is zero, so repeat in combat.

## Mage — `sc_mage.cpp` and `sc_mage_live.inc`

Start at `mage_module_t::create_player`. At `wowv() >= wowv_t( 12, 2, 0 )` it selects the cpp's `mage_t`. Older data select `live_mage::mage_t` in the included file. Check both versions of shared names. Examples below refer to the cpp.

- **Arcane.** `arcane_blast_t::cost_pct_multiplier` reads current Arcane Charges. `execute` calls `trigger_arcane_charge` after base execution. Compare costs of consecutive casts and cast time with Presence of Mind.
- **Fire.** Find the player's `pyroblast_t` derived from `hot_streak_spell_t`. The phoenix has a namesake. The player uses `triggers.hot_streak = TT_MAIN_TARGET` and enables Ignite separately. Check each proc's target on additional hits.
- **Frost.** `ice_lance_t` stores Fingers of Frost and Thermal Void in `ice_lance_data_t`, consumes buffs in `execute` and calls `trigger_shatter` on impact. Test expiration in flight and Freezing consumption per target.

## Monk — `monk/sc_monk.cpp`

See `monk/sc_monk.hpp` for declarations and `monk/sc_monk_pets.cpp` for pets. Check shared `monk_action_t` flags and the resource selected by `_resource_by_stance`.

- **Brewmaster.** `purifying_brew_t` requires ticking Stagger. It requests the larger of a fraction of the pool and a fraction of maximum HP. In `monk/sc_stagger.hpp`, trace `purify_flat` to the actual `cleared` value used for healing. Test empty, small and large pools.
- **Windwalker.** `monk_action_t<Base>::is_combo_strike` checks `may_combo_strike` and the last ID in `combo_strike_actions`. The first eligible attack counts as a combo. Test repetition, alternation and an intervening ineligible action. The latter returns false for both `is_combo_break` and `is_combo_strike`.
- **Mistweaver.** `monk_t::validate_actor` returns false for `MONK_MISTWEAVER`. Verify the unsupported specialization diagnostic before interpreting any resource or talent branches.
