# Modeling raid events

`raid_events=` starts a list and `raid_events+=` appends. A second assignment can erase earlier events. Fight-style initialization can also change the list after parsing. In SimC `77b9685c99`, explicit `fight_style=Patchwerk` clears custom raid events during initialization, regardless of where the option appears. Omit the fight-style setting for a custom event timeline on that revision and verify the resulting events in the report and debug trace. [SimC source](https://github.com/simulationcraft/simc/blob/77b9685c99c9b3c6f433a383fc6e387577190d7d/engine/sim/sim.cpp#L2311-L2319) · [RaidEvents wiki](https://github.com/simulationcraft/simc/wiki/RaidEvents)

## Fixed timeline

Use a fixed-time setup for a declared observed window, disable automatic Bloodlust when supplying observed timings, and verify the expanded configuration. This does not create an exact replay: RNG, APL behavior and encounter approximations still matter.

Represent trash with `/adds`; use `type=add_boss` only for an evidence-supported boss classification. Targets with different start/end times require separate events. `count=N` is appropriate only when their windows coincide; retain real GUID mapping outside the profile.

For fixed lifetimes use checked `duration_min=duration_max=duration` bounds. The generator's default `duration_stddev=1` is an approximation with jitter, not a timestamp-perfect mode.

## Scheduling

- `first` sets an initial occurrence; cooldown/period schedules later occurrences.
- `last` can restrict starts without truncating an already active event; inspect the scheduler.
- `timestamps` supplies a finite colon-separated list of absolute starts, for example `10:70:140`.
- In the audited SHA, timestamps cannot be combined with first/last or their percentage options.
- A single timestamp expresses one intended start; keep cooldown valid for sanity checks.
- Separate adds events can overlap. One adds event has its own overlapping-spawn restrictions.

The historical `cooldown=5160` convention is not a guarantee for an arbitrary route. The generator uses finite starts and a route-length-aware cooldown. Its baseline anchor is encounter infrastructure, not an observed mob; verify that it contributes no fictitious damage. Do not remove infrastructure options from a generated overlay without checking the resulting timeline.

## Gaps and combat transitions

For a ledger or an existing fixed schedule, sort target intervals by start across all pulls. Extend the current window to the furthest end while the next start falls within it or touches its end. Keep every spawn separate in the events. Exclude the anchor. For jittered durations, compare the nominal windows with each realized trace.

In the [synthetic ledger](../assets/example-timeline.json), the last trash dies at 37 s and the boss begins at 50 s. The resulting 13 s gap is worth checking against the log. The phase add at 80 s appears while the boss remains present. Neither a pull label nor a gap proves combat exit. Check phase immunity, player access and combat-state evidence before modeling re-entry. If the task starts from a scenario alone, label the gaps as model-derived.

When approximating an entry effect, isolate it in a separate variant. Check the initial application, eligibility, subsequent gains and consumption against an unchanged control. Applying a buff alone cannot establish that the engine reset combat state.

## Bloodlust

Use actual player buff times. `override.bloodlust=0` disables automatic application; the generator supplies `/buff,buff_name=bloodlust` with explicit timestamps and 40-second fixed bounds. If the observed buff was shorter, verify how to represent it in the relevant build. Absolute timings in a fixed route and timings tied to health-driven pull progression answer different questions.

## Output and verification

Generate a teaching overlay from [example-timeline.json](../assets/example-timeline.json), then add a real player profile and validate in the intended SimC build. Keep PULL separators, unique names, evidence comments and uncertainty. State whether the result is a teaching overlay, parsing checked or simulated. Source inspection alone does not establish successful parsing. See [validation](validation.md).
