#!/usr/bin/env python3
"""Generate a raid-events overlay from a reconstructed GUID target ledger."""
import argparse
import json
import re
from pathlib import Path

from compare_results import number

NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def fmt(value):
    return f"{value:.12g}"


def seconds(value, field):
    if isinstance(value, dict):
        raise ValueError(f"{field}: expected a single timestamp or duration")
    return number(value, field)


def immunity(target):
    """Only explicit, witnessed boss phases can use a static enemy."""
    rows = target.get("phase_evidence", [])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("invalid phase evidence")
    intervals = []
    for phase in rows:
        if type(phase.get("approved")) is not bool:
            raise ValueError("phase approval must be boolean")
        if not phase["approved"]:
            continue
        if target.get("kind") != "boss":
            raise ValueError("approved immunity requires an independently classified boss")
        for field in ("aura", "immune_records", "positive_records", "start_ms", "end_ms"):
            if type(phase.get(field)) is not int:
                raise ValueError(f"phase requires integer {field}")
        if phase["aura"] <= 0 or phase["positive_records"] != 0 or phase["immune_records"] <= 0:
            raise ValueError("missing or contradictory immunity evidence")
        a, b = phase["start_ms"], phase["end_ms"]
        if not round(target["start"]*1000) < a < b < round(target["end"]*1000):
            raise ValueError("immunity must lie inside a single positive target window")
        intervals.append((a, b))
    intervals.sort()
    if any(a <= end for (_, end), (a, _) in zip(intervals, intervals[1:])):
        raise ValueError("overlapping or touching immunity intervals require review")
    return intervals


def validate(document):
    version = document.get("schema_version") if isinstance(document, dict) else None
    if type(version) is not int or version != 1:
        raise ValueError("expected timeline schema_version=1")
    duration = seconds(document.get("duration"), "duration")
    if duration <= 0:
        raise ValueError("duration must be positive")
    observed = document.get("model") == "observed_windows"
    targets = document.get("targets")
    if not isinstance(targets, list) or not targets:
        raise ValueError("targets must be nonempty")
    seen_guid, seen_names = set(), set()
    clean = []
    for target in targets:
        if not isinstance(target, dict):
            raise ValueError("target must be an object")
        guid = target.get("guid")
        if not isinstance(guid, str) or not guid.strip():
            raise ValueError("each target needs spawn GUID")
        if guid != guid.strip():
            raise ValueError("unexpected whitespace around spawn GUID")
        if guid in seen_guid:
            raise ValueError(f"duplicate GUID {guid}: resolve chain pulls/windows before generation")
        seen_guid.add(guid)
        pull = target.get("pull")
        if isinstance(pull, bool) or not isinstance(pull, int) or pull < 1:
            raise ValueError("pull must be a positive integer")
        name = target.get("name")
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("target name must use safe ASCII letters/digits/underscore")
        final_name = f"{name}_P{pull:02d}"
        if final_name.lower() in seen_names:
            raise ValueError(f"name collision {final_name}; use unique spawn names")
        seen_names.add(final_name.lower())
        start, end = seconds(target.get("start"), "start"), seconds(target.get("end"), "end")
        if end <= start or end > duration:
            raise ValueError(f"{guid}: require 0 <= start < end <= duration")
        if target.get("kind") not in ("trash", "boss") and not (observed and target.get("kind") == "unknown"):
            raise ValueError(f"{guid}: kind must be trash or boss")
        if target.get("origin") not in ("initial", "spawned") and not (observed and target.get("origin") == "unknown"):
            raise ValueError(f"{guid}: origin must be initial or spawned")
        if target.get("confidence") not in ("confirmed", "estimated"):
            raise ValueError(f"{guid}: confidence must be confirmed or estimated")
        evidence = target.get("evidence")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(f"{guid}: evidence required")
        if "\n" in evidence or "\r" in evidence:
            raise ValueError("evidence must be a single-line note")
        npc_id = target.get("npc_id")
        if npc_id is not None and (isinstance(npc_id, bool) or not isinstance(npc_id, int) or npc_id <= 0):
            raise ValueError("npc_id must be a positive integer when provided")
        clean.append({**target, "start": start, "end": end, "simc_name": final_name})
        immunity(clean[-1])
    bl = document.get("bloodlust", [])
    if not isinstance(bl, list):
        raise ValueError("bloodlust must be a list of timestamps")
    bl = [seconds(t, "bloodlust timestamp") for t in bl]
    if bl != sorted(set(bl)) or any(t >= duration for t in bl):
        raise ValueError("bloodlust timestamps must be unique, increasing and before route end")
    return duration, clean, bl


def coverage(targets):
    """Union of nominal target windows across all pull labels."""
    windows = []
    for start, end in sorted((t["start"], t["end"]) for t in targets):
        if windows and start <= windows[-1][1]:
            windows[-1] = (windows[-1][0], max(windows[-1][1], end))
        else:
            windows.append((start, end))
    return windows


def retarget_apl(apl, targets):
    """Prepend phase-limited switches to an exported action list, never a full profile."""
    rows = apl.splitlines()
    starts = [i for i, line in enumerate(rows) if line.startswith("actions=")]
    if len(starts) != 1 or any(line.strip() and not line.lstrip().startswith("#")
            and not re.match(r"^actions(?:\.\w+)?\+?=.", line) for line in rows):
        raise ValueError("need a standalone save_actions export with one actions= line")
    i, = starts
    if any(line.startswith("actions+=") for line in rows[:i]):
        raise ValueError("default actions before actions= would be discarded")
    switches = []
    for row in targets:
        for a,b in immunity(row):
            alternatives = []
            for other in targets:
                if other == row or other["kind"] != "boss":
                    continue
                start = round(other["start"]*1000)
                for left,right in immunity(other) + [(round(other["end"]*1000), 0)]:
                    alternatives.append((start, left))
                    start = right
            if not any(start <= a and end >= b-1 and end > a for start,end in alternatives):
                raise ValueError("DoT mode needs another available boss throughout each phase")
            switches.append(f"retarget,target_if=max:target.is_boss&!debuff.vulnerable.up,"
                            f"line_cd=2,if=time>={fmt(a/1000)}&time<{fmt(b/1000)}")
    if not switches:
        raise ValueError("DoT mode requires approved boss phases")
    actions = switches + [rows[i].split("=", 1)[1].lstrip("/")]
    rows[i:i+1] = ["actions=" + actions[0]] + ["actions+=/" + x for x in actions[1:]]
    return "\n".join(rows)


def generate(document, exact=False, observed=False, fragment=False, *, preserve_dots=False, apl=None):
    duration, targets, bl = validate(document)
    draft = document.get("model") == "observed_windows"
    if draft and not observed:
        raise ValueError("review observed windows first, then use --observed for a proxy overlay")
    partial = document.get("key", {}).get("completeness", {}).get("status") == "review"
    if partial and not fragment:
        raise ValueError("key completeness requires review, use --fragment for a partial diagnostic")
    static = [t for t in targets if immunity(t)]
    if static and not exact:
        raise ValueError("boss phases require --exact")
    cooldown = max(5160.0, duration + 1)
    total = round(duration*1000)
    if total < 3 or abs(total-duration*1000) > .000001:
        raise ValueError("iteration guard needs a whole number of milliseconds, at least three")
    if preserve_dots != (apl is not None):
        raise ValueError("supply --preserve-dots and --apl together")
    dummy_duration = (total-1)/1000
    guards = ["RouteAnchor" if static else ""]
    lines = [
        "# Generated teaching encounter overlay; a player profile is required.",
        "# SimC parsing and runtime validation must be performed separately.",
        "# Mode: " + ("fixed lifetime bounds" if exact else "route approximation; duration_stddev=1"),
        "# Check the full profile for fight styles that clear custom events.",
        "fixed_time=1", f"max_time={fmt(duration)}",
        "vary_combat_length=0", "strict_parsing=1",
        "desired_targets=1", "ignore_invulnerable_targets=1", "override.bloodlust=0",
        "# Anchor invulnerability requested at zero. Check for earlier actions at the same timestamp.",
        f"raid_events=/invulnerable,timestamps=0,cooldown={fmt(cooldown)},"
        f"duration={fmt(dummy_duration)},duration_min={fmt(dummy_duration)},"
        f"duration_max={fmt(dummy_duration)},retarget=1",
    ]
    if draft:
        lines.append("# Observed windows only. Unknown kinds use generic adds. Point observations omitted.")
    if partial:
        lines.append("# PARTIAL diagnostic only. Do not report as a complete key.")
    if document.get("bloodlust_status") == "review":
        lines.append("# Check bloodlust_pairs. Drums or uncertain gains omitted from the 40 s model.")
    if any(p for t in targets for p in t.get("phase_evidence", []) if not p["approved"]):
        lines.append("# Unapproved immunity candidates remain unmodeled. Review phase_evidence.")
    if static:
        # Dynamic adds do not exist when the tested engine resolves target names.
        index = lines.index("desired_targets=1")
        lines[index:index+1] = ["enemy=RouteAnchor"] + [
            f"enemy={t['simc_name']}" for t in static] + ["active=none", "merge_enemy_priority_dmg=1"]
        lines.append("# Static bosses. Invulnerability can clear debuffs and halt actors.")
        if preserve_dots:
            lines.append("# DoT proxy. Zero damage keeps the boss in AoE lists. Check primary attacks.")
        for target in static:
            phases = immunity(target)
            intervals = [(0, round(target["start"]*1000)), *phases,
                         (round(target["end"]*1000), total)]
            for a, b in intervals:
                if b <= a:
                    continue
                soft = preserve_dots and (a, b) in phases
                if b == total:
                    if total-a < 3:
                        raise ValueError("terminal boss exclusion too short for iteration guard")
                    guards.append(target["simc_name"])
                    b -= 1
                span = fmt((b-a)/1000)
                event = "vulnerable,multiplier=-1" if soft else "invulnerable"
                lines.append(f"raid_events+=/{event},target={target['simc_name']},"
                             f"timestamps={fmt(a/1000)},cooldown={fmt(cooldown)},duration={span},"
                             f"duration_min={span},duration_max={span}" + ("" if soft else ",retarget=1"))
    elif any(t["kind"] == "boss" for t in targets):
        lines.append("merge_enemy_priority_dmg=1")
    lines.append("# Nominal target coverage in seconds, independent of combat state.")
    previous = 0
    for start, end in coverage(targets):
        if start > previous:
            lines.append(f"# No modeled targets [{fmt(previous)}, {fmt(start)})")
        lines.append(f"# Targets present [{fmt(start)}, {fmt(end)})")
        previous = end
    if previous < duration:
        lines.append(f"# No modeled targets [{fmt(previous)}, {fmt(duration)})")
    last_pull = None
    for target in sorted(targets, key=lambda t: (t["pull"], t["start"], t["simc_name"])):
        if target["pull"] != last_pull:
            last_pull = target["pull"]
            lines += ["# ============================================================",
                      f"# PULL {last_pull}",
                      "# ============================================================"]
        lines.append(f'# {target["confidence"]}; {target["origin"]}; {target["evidence"]}')
        if immunity(target):
            lines.append(f"# {target['simc_name']} uses the static boss windows above.")
            continue
        lifetime = target["end"] - target["start"]
        event = (f'raid_events+=/adds,name={target["simc_name"]},'
                 f'timestamps={fmt(target["start"])},count=1,cooldown={fmt(cooldown)},'
                 f'duration={fmt(lifetime)}')
        if exact:
            event += f",duration_min={fmt(lifetime)},duration_max={fmt(lifetime)}"
        else:
            event += ",duration_stddev=1"
        if target["kind"] == "boss":
            event += ",type=add_boss"
        lines.append(event)
    if bl:
        lines += ["# Bloodlust uses absolute timestamps rather than pull numbers.",
                  "raid_events+=/buff,buff_name=bloodlust,duration=40,"
                  "duration_min=40,duration_max=40,timestamps=" + ":".join(map(fmt, bl))]
    lines.append("# Release terminal invulnerability before reset. Suppress last-millisecond damage.")
    for actor in guards:
        target = f"target={actor}," if actor else ""
        lines.append(f"raid_events+=/vulnerable,{target}multiplier=-1,timestamps={fmt((total-2)/1000)},"
                     f"duration=1,duration_min=1,duration_max=1,cooldown={fmt(cooldown)}")
    if preserve_dots:
        lines.insert(0, retarget_apl(apl, targets))
    else:
        lines.append("# This overlay does not configure priority targeting or geometry.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("--exact", action="store_true", help="Use fixed duration bounds")
    parser.add_argument("--observed", action="store_true", help="Allow a reviewed observation proxy")
    parser.add_argument("--fragment", action="store_true", help="Allow a flagged partial diagnostic")
    parser.add_argument("--preserve-dots", action="store_true", help="Use zero damage and explicit retargeting")
    parser.add_argument("--apl", type=Path, help="Standalone save_actions export for DoT mode")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.output and args.output.resolve() in {args.timeline.resolve(),
                                                   args.apl.resolve() if args.apl else None}:
            raise ValueError("do not overwrite the ledger or APL")
        text = generate(json.loads(args.timeline.read_text(encoding="utf-8-sig")), args.exact,
                        args.observed, args.fragment, preserve_dots=args.preserve_dots,
                        apl=args.apl.read_text(encoding="utf-8-sig") if args.apl else None)
        if args.output:
            args.output.write_text(text, encoding="utf-8")
        else:
            print(text, end="")
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
