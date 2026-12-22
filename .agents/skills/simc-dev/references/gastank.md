# Implementation decisions in gastank's commits

Examples from simulationcraft/simc through `daf8a6c742`. Inspect the parent, the change and later edits to the same symbol. An accepted implementation is evidence of project practice. A live mechanic needs its own evidence.

## Core and modifiers

- [Actor initialization order](https://github.com/simulationcraft/simc/commit/dddb26f0bdf2e6de460c9bf0aef2a2bdd766cfe8). Find when the dependency becomes available and when the first consumer reads it. `register_actor_initializer` supports a priority or an offset from a named step. This change moved Power Infusion logic into the priest module and Potion Bomb of Power into `unique_gear_thewarwithin.cpp`. Verify ordering in the target branch before copying an offset.
- [Shared aura attribute](https://github.com/simulationcraft/simc/commit/d0c20af2058d4bb93626f17550e55925c92c80cd). The patch named flag 489 in DBC and spell query, handled `SX_AURA_DOES_NOT_REFRESH` in `buff_t` and removed explicit `DISABLED` settings from Warlock and two items. Retrigger before expiration and measure remaining duration. When `SX_REFRESH_EXTENDS_DURATION` is also present the extension branch runs first here. The author left that interaction open.
- [Modifier parsing](https://github.com/simulationcraft/simc/commit/f30e07ac12235200a953a1de9cafb3b5c33ce9b4). In `engine/action/parse_effects.hpp`, inspect `modified_spell_data_t` for changes to spell effects and `parse_spell_effect_mod` for arguments. Example 2 still used `false`. The implementation uses `IGNORE_STACKS` to skip stack multiplication, as in DK's `parse_effects( buffs.bone_shield, IGNORE_STACKS )`. `USE_DEFAULT` selects the buff value independently. Verify that manual arithmetic does not repeat a parsed effect.

## Items and consumables

Search `engine/player/unique_gear_midnight.cpp` by function name.

- [Keeper's Seething Core](https://github.com/simulationcraft/simc/commit/6943cd8cf542ee39d7bbe6edc14e6558fa2aa58e). During 1 → 2 the old `check()` gave the wrong threshold. In `buff_stat_stack_amount( stat, s )` start from the base result and apply `1 + driver()->effectN( 2 ).percent()` for `s >= 2`. Also test 2 → 1 and return to baseline. The comment identifies the tooltip as the threshold source.
- [Vile Vial of Volatile Venom](https://github.com/simulationcraft/simc/commit/0e6aa0d18e27a3f35107b4be40fecedd8e691bbc). Random buff selection uses an auxiliary `action_t` with `ACTION_OTHER`, `background = quiet = true` and `callbacks = false` to avoid extra proc and cooldown interactions. The debuff selects a stat independently at expiration. Count triggers and measure the next eligible use.
- [Stat-selecting food](https://github.com/simulationcraft/simc/commit/884dcfeab81cf781a5353e0457d508c519b09748). Register the amount via `add_stat` in the `selector_food_buff_t` constructor. Change only `stats.front().stat` in `start()`. Between those steps `initialize_consumable()` in `engine/player/consumable.cpp` doubles registered amounts for Pandaren. Hold ratings fixed across two races and test highest and lowest.

## Guardian and historical checks

- [Neither Berserk nor Incarnation](https://github.com/simulationcraft/simc/commit/661aff532849a2af21ea634dcdd035b52d58aa7b). `init_spells()` assigns `spell_data_t::not_found()` to missing Wild Guardian data. In `create_buffs()` the `make_fallback` condition checks the specific source's `->ok()`. Run both talent variants and a profile with neither.
- [Spirit's Wrath with no targets](https://github.com/simulationcraft/simc/commit/b69409532520251073ffc1204c0bcc6142cb4189). Check the same list in `execute()` before random selection and base execution. Despawn the final target before the event and compare with one surviving target.
- [Wild Guardian 1/4](https://github.com/simulationcraft/simc/commit/7d86fb9c3a86e29b946ffc15ff9ab5399accff97) was [reverted](https://github.com/simulationcraft/simc/commit/c8352dd12b9d57a9f510f29860969160e83653cc). Search both symbol history and commit subjects for follow-ups. Read the selected branch before adopting any historical solution.
