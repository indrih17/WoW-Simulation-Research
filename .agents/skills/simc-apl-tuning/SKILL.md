---
name: simc-apl-tuning
description: Tune, simplify or review standalone SimulationCraft action priority lists (APL) for any WoW specialization. Use for rotation experiments, ability priority breakpoints, resource spending, talent and tier transitions, tank damage versus survival, and regression checks across raid and Mythic+ profiles. Leave engine fixes and built-in APL integration to simc-dev.
---

# SimulationCraft APL tuning

Aim for decisions a skilled player can execute consistently. Prefer a short maintainable priority list when results are equivalent. Respond in the user's language. Write reusable documentation and generated APL comments in English unless requested otherwise.

## Choose a mode

- **Research** answers a specific question with isolated variants. Leave the user's APL untouched.
- **Tuning** improves a stated objective through small, attributable changes. Keep an immutable baseline and a separate candidate.
- **Refactoring** preserves behavior. Inspect decisions and action distributions even when DPS is unchanged. Evaluate intentional behavior changes separately.
- **Autonomous tuning** runs the same loop within the agreed scope and compute budget. Reserve time for confirmation. Save a resumable checkpoint before stopping. Keep radical alternatives and full rewrites on separate baselines.

Default to incremental tuning for an optimization request. For a review or an ambiguous goal, start with research. Respect explicit limits on edits, execution and publication.

## Work through a decision

1. Identify the intended build, specialization, profiles, objective, constraints and available evidence. Read prior decisions for this baseline. Separate observed results, verified mechanics, hypotheses and unknowns.
2. Locate a real conflict between actions. Trace list order, target selection, eligibility, resources, cooldowns and consequences of delaying each choice. Use [priority and readability](references/priority.md). For tanks read [tank tradeoffs](references/tanks.md).
3. State one falsifiable hypothesis and its expected signature in the report. Choose the smallest informative comparison and a control where the change should have no effect. Use [experiments and validation](references/experiments.md).
4. Compare the candidate with the current best and periodically with the original. Check that the intended decision changed. Investigate unexpected gains, regressions or mismatched inputs before promoting a variant.
5. Simplify the winner, retest the combined changes and confirm on relevant profiles outside the initial search. Keep the simpler baseline when evidence is inconclusive. Record the uncertainty.
6. Return the recommendation, minimal diff or proposed ordering, per-scenario evidence, tradeoffs, rejected alternatives and next unresolved question. State which inputs were inspected, parsed or simulated. Without a usable engine or reports, give a test plan and label predictions unverified.

## Reuse available tools

- With SimC APL Lab, use the project's baseline, named comparisons, characters, scenarios and report history. Verify expanded inputs and actor identity. With standalone SimC, keep equivalent profiles and explicit run settings.
- Use `wow-raid-events` when available for encounter reconstruction, priority windows and action statistics. Otherwise verify timings, ownership and aggregation from the supplied inputs and reports.
- Use `simc-dev` when available for implementation questions and Live/PTR checks. Otherwise inspect the matching source and data or mark the mechanic unresolved. Keep diagnostic engine changes separate.
- Reuse local summaries and run IDs. Read detailed traces only for disputed decisions. Never require either companion skill or a particular IDE.
