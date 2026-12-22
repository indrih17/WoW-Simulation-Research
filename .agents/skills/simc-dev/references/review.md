# SimC contribution and review

Use the current source, discussion and final disposition. A comment describes its own context. For requests limited to contributors and above, inspect each comment's author_association (CONTRIBUTOR, COLLABORATOR, MEMBER, OWNER). Check replies separately from PR authorship. Exclude bots and distinguish questions, self-replies, suggestions, merged changes and reverts.

## Before implementing

1. **What can existing input already express?** In [#12090 on Vantus](https://github.com/simulationcraft/simc/pull/12090#discussion_r5006235027), ToppleTheNun pointed to existing input. For that flat stat case, try `,enchant=130vers` or `,enchant=162vers` on an otherwise unenchanted item in a profile copy. Check the rating delta. Those numbers belong to that case. Actual boss-specific eligibility would need its own justification.
2. **What decision would a new result change?** A [healing potion](https://github.com/simulationcraft/simc/pull/12090#discussion_r5009456544) used between dummy heals can create a heal entry. Demonstrate a meaningful outcome such as surviving a particular burst with identical incoming damage and external heals. A separate cooldown alone describes only the mechanic.
3. **What happens next patch?** [renanthera](https://github.com/simulationcraft/simc/pull/12090#issuecomment-7926105809) and [ToppleTheNun](https://github.com/simulationcraft/simc/pull/12090#issuecomment-7930730162) flagged maintenance costs. Trace extraction and standard potion lookup. The changes were withdrawn and #12090 closed unmerged. Verify whether the generator actually changed and whether a whitelist alone is sufficient.
4. **Who else is implementing it?** Compare [#12089](https://github.com/simulationcraft/simc/pull/12089) with [#12039](https://github.com/simulationcraft/simc/pull/12039) for Oblivion's Severed Claw, including Abyssal Crush. Inspect overlapping branches even when changes apply cleanly. Split independent effects, shared corrections and APL tuning into reviewable units. The [request for smaller PRs](https://github.com/simulationcraft/simc/pull/12089#issuecomment-7922759912) specifies no numerical limit.

## Review precedents

- [gastank, #11435](https://github.com/simulationcraft/simc/pull/11435#issuecomment-4465030761). For several identically named shield targets, consider `target_specific_t<buff_t>` and dynamic lookup. Adds can spawn outside DungeonRoute. Check late spawn, name reuse, despawn, pet ownership and initialization phase.
- [#12068](https://github.com/simulationcraft/simc/pull/12068#discussion_r4998288946). Check the immediate intermediate base when calling execute. Skipping `hungering_slash_base_t` lost Voidstep.
- [#12007](https://github.com/simulationcraft/simc/pull/12007#discussion_r4742941707) and [execution](https://github.com/simulationcraft/simc/pull/12007#discussion_r4742940512). The correct driver may already provide RPPM and execution of `execute_action`. Trace that path before introducing a second roll.
- [#11534](https://github.com/simulationcraft/simc/pull/11534#discussion_r3475778557), [#11539](https://github.com/simulationcraft/simc/pull/11539#discussion_r3564519308), [#11521](https://github.com/simulationcraft/simc/pull/11521#discussion_r3448967665). Look for existing DoT stacks, `effectN(n).trigger()` and expiration callbacks before adding another debuff, hardcoded ID or stack-change listener.
- [#11640](https://github.com/simulationcraft/simc/pull/11640#discussion_r3668703372). Preserve missile actions and `impact_action` when missiles can trigger callbacks. Equal damage can hide different event counts.
- [#11863](https://github.com/simulationcraft/simc/pull/11863#discussion_r3978494348). Reset persistent state every iteration and preserve in-combat event ordering. [#12093](https://github.com/simulationcraft/simc/pull/12093#discussion_r5017282668) illustrates resetting all charges. Verify the overload and meaning of -1.
- [#11677](https://github.com/simulationcraft/simc/pull/11677#discussion_r3732690481). Look up geometry, durations, caps, delays and line width in spell data. Document the source and removal condition for necessary constants.

## Audit an existing PR

- Pin the repository, target, head SHA and merge base. Read the actual diff, commits, description, linked issues and tests. Compare base behavior with the change, then check whether the current upstream has since altered a dependency. Separate new regressions from pre-existing behavior and disputed game assumptions. If the head moves, identify and recheck affected findings.
- For broad PRs inventory each registration and mode including disabled entries, paired equip/use drivers, added options, generator edits and all affected specs. Track one row per item or behavior with ID, expected rule, code path, test or static evidence, status and uncertainty. Reconcile this inventory with the final diff. A removed item stays outside the reviewed count.
- Retrieve general comments, review submissions and inline threads including all pages, resolved and outdated status where available. Check against current code. Report any visibility limits. If authorized to respond, reply briefly in the relevant thread.
- Lead with material findings. For each provide severity, pinned file and line, triggering conditions, expected result and evidence, observed result, consequence and narrow remedy. Separate correctness, uncertain modeling and maintainability. Label a hypothesis that lacks reproduction. Explain clean cases briefly. If there are no findings, list residual risks and untested paths.

## Patch readiness

Read [CONTRIBUTING](https://github.com/simulationcraft/simc/blob/daf8a6c742/CONTRIBUTING.md), [CodingGuidelines](https://github.com/simulationcraft/simc/wiki/CodingGuidelines), .clang-format and recent accepted changes in the same module. [DevelopersDocumentation](https://github.com/simulationcraft/simc/wiki/DevelopersDocumentation) is historical. Derive signatures, generators and commands from the selected checkout and CI.

Inspect `git diff --check`, `git diff --cached --check`, `git diff <base>...HEAD`, the local diff and untracked files. Check integration with an advanced base in isolation when relevant. Exclude local reports, diagnostic logging, private exports, incidental regeneration and unrelated formatting. Verify each intended generated artifact follows the repository workflow.

In an upstream description give the symptom, cause, scope, data build, exact IDs/effects and SHA-pinned source lines. Include a minimal reproduction, before/after numbers and negative controls. For WCL include report, fight, source, target, timestamps and comparable events. State assumptions and outstanding tests. Avoid claims of general balance from synthetic probes.
