# Validation record: 2026-10-06

## Initial checks

The original preparation passed 24 unittest cases and the repository check. The archived README matched Git blob `248e16dfa99740f6ac6a25f2a3f11491cf553df1`. Route generation and extraction were checked with synthetic fixtures. A dated source audit was recorded at SimC SHA `cafc27227ec08760cb391d6a798e104435c29a87`.

The engine was not supplied or run; generated overlays were not runtime-validated. The standard skill validator initially lacked PyYAML, so a dependency-free validator checked the actual simple frontmatter. No Python check proves game mechanics.

## Warcraft CLI integration

Pinned Warcraft CLI installation, provider interfaces, live Wowhead spell 10060 and Wiki COMBAT_LOG_EVENT_UNFILTERED reads passed. Windows needed tzdata 2026.5 and PYTHONUTF8=1. WCL report reads were not validated without credentials; engine simulations and talent round-trip were not validated without a configured SimC binary.

## Two independent skills (2026-12-22)

Both skill manifests passed the Codex skill validator. With `SIMC_EXE` set to the local candidate described in [provenance](provenance.md), the repository check and all 42 unittest cases passed, including the route simulation and rejection of an invalid sibling manifest. The development preflight identified PTR build 71569 and 37 measured samples per player in a multi-actor report. All four historical item probes passed on that binary. The slot-order probe checks reproducibility under the assumed starting charges. It cannot determine the in-game starting charges or priority.

The original methodology retains its Git blob. A path-specific Git attribute preserves those bytes on checkouts with automatic line-ending conversion.

An installed copy also contained an unrelated source snapshot beside the skill folders. Its wiki links caused false failures. Link validation now skips neighboring workspaces without a manifest while retaining both packaged skills and any additional skills with a manifest. All 43 tests passed with the route simulation enabled.

## English scope revision

The active package was renamed to wow-raid-events, converted to English, and detached from the removed exploratory investigations. All 26 unittest cases passed, including standalone skill-copy validation, broken-link rejection and refusal to omit the repository archive. Repository checks passed with the original Git blob unchanged. Synthetic metric comparison, exact route generation, pip dependency checks and the relocated Warcraft CLI doctor passed. The active documentation scan found no Cyrillic text or removed investigation topics; only the generator retains its required infrastructure options. Validation applies to tooling and package structure, not a real encounter replay.
