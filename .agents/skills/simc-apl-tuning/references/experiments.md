# Experiments and validation

## Establish a baseline

Use the project's existing settings and history. Record engine revision, binary provenance, data build and Live/PTR selection, exact APL, profile, talents, gear, bonuses, encounter, duration, roster, seed policy, iterations and command or saved run ID. Verify warnings and expanded inputs. Check that actors or copies do not change the encounter or each other's results. For an APL comparison hold every other factor fixed within each scenario.

Define the objective before looking at winners. For raid, report total DPS by target count and priority damage where relevant. For Mythic+, prioritize overall DPS subject to survival constraints, and report priority damage separately. A priority loss warrants a raid check. Keep scenario results separate unless the user supplies weights.

## Spend the budget on informative comparisons

1. Read the experiment history. Revisit a rejected change only for a documented reason such as new data, a changed baseline, an interaction or insufficient precision.
2. Write the prediction, observable mechanism, expected cost and rejection criterion. Change one decision at a time. If edits are inseparable, label the group and isolate components later where feasible.
3. Screen on the most sensitive profile. Use short runs to discard clear losers. Increase samples near a crossover or when uncertainty affects the decision. Avoid blind threshold sweeps. Bound the search using resource costs, generation, caps or timing.
4. For promising edits A and B compare baseline, A, B and A+B. Do not sum isolated gains. Check which actions gained or lost uses and whether the mechanism matches the prediction.
5. Confirm finalists with fresh independent runs and relevant held-out profiles. Cover raid target counts, continuous dungeon routes, different talents, gear, burst windows and fight lengths as appropriate. Recheck the original baseline. Keep discovery and confirmation separate.
6. Stop when the budget is reached, evidence resolves the decision or additional complexity lacks a credible benefit. Save unresolved cases. Avoid repeated tests until a preferred result wins.

## Interpret the numbers

For each scenario show actual sample count, baseline and variant values, absolute and relative change, uncertainty and method. Compute relative change as `100 * (variant / baseline - 1)` for a positive baseline. Otherwise report absolute movement. Mark missing values unavailable.

For independent sample means with reliable standard errors and adequate sample size, approximate a 95% interval for the **absolute** difference by adding and subtracting `1.96 * sqrt(SE_base^2 + SE_variant^2)` from the difference. Use standard errors of means, never raw standard deviations or interval widths. For genuinely paired observations use the standard error of paired differences. Matching seeds alone cannot establish pairing. If dependence or uncertainty is unknown, report descriptive results and arrange independent confirmation.

Distinguish a mean's interval from an interval for a difference. Label screening results exploratory, especially after many comparisons. A noisy tie does not prove equivalence. If meaningful loss remains plausible, retain the baseline and flag the missing precision.

## Keep a compact experiment record

Use an existing project journal or attach this record to the results. Reuse snapshot IDs instead of duplicating reports. Keep private profiles and raw logs out of public commits.

| Field | Record |
| --- | --- |
| Identity | Experiment ID, parent, baseline, build and input snapshot |
| Decision | Hypothesis, diff, expected signature, control and budget |
| Evidence | Run IDs, sample counts, per-scenario changes, uncertainty and warnings |
| Outcome | Accept, reject or inconclusive, reason, simpler alternative and retest trigger |
| Resume | Current best, remaining budget and next discriminating test |
