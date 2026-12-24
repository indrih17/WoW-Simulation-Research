# Priority and readability

## Identify the decision

Follow the actual execution path through preconditions, list dispatch, earlier actions and target selection. Check whether both actions can compete for the same opportunity. Separate off-GCD actions, background effects and pet contributions. A missing cast may reflect an earlier spender, resource starvation or a target change.

Compare immediate damage, incremental DoT value, refresh loss, available targets and caps, resource generation, future spending, buff consumption, proc waste, cooldown drift and delayed casts. For a random effect, consider eligibility, chance, overwrite risk and whether the proc can be used. Treat average damage per execute as a clue. Different buff windows can reverse the apparent ranking.

Inspect representative sequences or counters where available. A single trace illustrates a decision. Estimate its frequency from broader evidence or leave frequency unknown.

## Example investigation — Guardian

Question: when does Mangle lose priority to Thrash? Verify the relevant talents, set bonuses, action names and buffs in the selected build. Treat expected winners as hypotheses.

1. Compare both orders with unchanged eligibility. If intervening actions exist, isolate the contested decision or document every additional priority change.
2. Screen one, two, three and five targets with the relevant raid and dungeon builds. Extend around a suspected crossover. Check adjacent counts and possible reversals from caps or procs.
3. For an Incarnation or Apex hypothesis, change the ordering only during the relevant natural window. Check overlap separately. Keep the rest of the fight intact. Report whole-fight impact separately from observations inside the window.
4. For a season transition compare old four-piece, mixed two plus two and new four-piece under the same intended engine balance. Add two-piece-only and no-set controls when useful. Verify active bonuses and record any unavoidable stat changes. Absence of the old bonus does not imply the new one.
5. Check casts, resource waste, proc use and damage by action. If uncertainty spans the crossover, report a range. Test the shortest rule that captures the useful gain on the continuous route.

## Simplify the result

- Try reordering before adding predicates. Remove checks already guaranteed by the execution path or verified action readiness. Preserve conditions that intentionally pool resources or delay a cast.
- Prefer the mechanic that changes the decision. Avoid repeated hero-tree, tier and target-count checks. Keep a threshold only where it earns its complexity. Group a shared gate only if list dispatch and fallback still work.
- Use a variable when it clarifies a meaningful repeated expression. Check evaluation time, reset behavior and scope. Comment the reason for an exception.
- Use estimates of pull timing or remaining life that an experienced player can anticipate. Perturb timings, pull size or duration to expose dependence on exact foresight.
- Compare the full candidate with a simpler version. Weigh gain, frequency, regression risk and cumulative complexity. Avoid a universal DPS cutoff. Keep isolated rewrites only if they outperform the simpler candidate on the same criteria.

For a refactor, compare matched traces where possible, cast counts, cooldown and buff usage, resource flows, target choices and resulting metrics. Investigate the first divergent decision. Sampling agreement alone cannot establish equivalence.
