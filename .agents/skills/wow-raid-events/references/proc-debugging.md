# Reconciling an observed proc

Identify the equipped item and distinguish its driver, cast, damage, healing and buff IDs. A report label may group several IDs. Verify the profile, specialization, actor and observed time window.

Build a short event timeline around the suspected discrepancy. Include the last relevant aura transition before the window, player and pet recipients, refreshes and removals. Check for events at the same timestamp and for effects still in flight at the end of the observation.

Separate trigger attempts, successful callbacks, action executions, direct/tick results and reported damage. A buff proc can have no damaging action; one callback can create several child actions. Missing damage can reflect target selection, scheduling, result type or report scope, so do not identify a cause from headline DPS.

Use [target selection](target-selection.md), [evidence rules](evidence-rules.md) and [minimal reproductions](minimal-repros.md) to isolate the discrepancy. Pass the timeline, spell IDs, inputs and remaining hypotheses to `simc-dev` for changes to the engine.
