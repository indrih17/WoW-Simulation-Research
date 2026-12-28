#!/usr/bin/env python3
"""Build a reviewable observed-window ledger from one advanced v22 Mythic+ key."""
import argparse
import csv
import json
from pathlib import Path
import re

from audit_route import pull_groups, read_key
from observations import Evidence


def npc_id(guid):
    match = re.fullmatch(r"(?:Creature|Vehicle)-\d+-\d+-\d+-\d+-([1-9]\d*)-[A-Fa-f0-9]+", guid)
    return int(match[1]) if match else None


def reconstruct(lines, key=None, player=None, include_late=False, extra_lust=(),
                immune_auras=(), expected=(), procs=(), access="group", bosses=(), budget_npcs=()):
    if access not in ("group", "player") or (access == "player" and not player):
        raise ValueError("player windows require --player")
    evidence = Evidence(player, extra_lust, procs)
    evidence.facts.budget_npcs = {str(n) for n in budget_npcs}
    hits, duration, meta = read_key(lines, key, include_late, evidence=evidence, expected=expected)
    phases = evidence.facts.phases(set(immune_auras))
    records = evidence.player_records()
    group_hits = hits
    if access == "player":
        hits = {g: (v[0][0], v[-1][0]) for g, v in records.items() if v}
    groups = pull_groups(hits)
    pulls = {}
    for i, group in enumerate(groups, 1):
        group["pull"] = i
        for guid in group["members"]:
            pulls[guid] = i
    starts, status = evidence.bloodlust(duration)
    shields = meta["absorbs"]
    targets, points = [], []
    for i, guid in enumerate(sorted(group_hits, key=lambda g: (group_hits[g], g)), 1):
        if guid not in hits:
            continue
        a, b = hits[guid]
        events = records.get(guid, [])
        row = {"guid": guid, "npc_id": npc_id(guid), "observed_names": sorted(evidence.names[guid]),
               "group_ms": group_hits[guid], "phase_evidence": phases.get(guid, []),
               "contact": evidence.facts.summary(guid, evidence.player, evidence.procs),
               "start": a / 1000, "end": b / 1000,
               "damage_ms": evidence.damage.get(guid), "absorption_ms": evidence.absorbed.get(guid),
               "absorbed": shields["by_target"].get(guid, 0), "death_ms": evidence.deaths.get(guid, []),
               "player_ms": [events[0][0], events[-1][0]] if events else None}
        if row["npc_id"] in budget_npcs:
            row["contact"]["hp_events"] = evidence.facts.hp_events[guid]
        if a == b:
            points.append(row)
            continue
        row.update(name=f"Observed{i:03d}", pull=pulls[guid],
                   kind="boss" if row["npc_id"] in bosses else "unknown", origin="unknown",
                   confidence="estimated", evidence=f"First to last qualifying {access} record")
        targets.append(row)
    return {"schema_version": 1, "model": "observed_windows", "duration": duration / 1000,
            "access": access, "unobserved_by_player": sorted(group_hits.keys() - records.keys())
            if evidence.player else None, "bloodlust_pairs": evidence.pairs,
            "key": meta, "player_guid": evidence.player, "players": sorted(evidence.players),
            "pull_proxies": groups, "targets": targets, "point_only": points,
            "bloodlust": starts, "bloodlust_status": status, "bloodlust_events": evidence.auras}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("combat_log", type=Path)
    parser.add_argument("--key", type=int, help="1-based start index, including failed attempts")
    parser.add_argument("--player", help="Exact player GUID or self for local player evidence")
    parser.add_argument("--access", choices=("group", "player"), default="group")
    for option in ("immune-aura", "expected-encounter", "proc-id", "boss-npc", "budget-npc"):
        parser.add_argument("--" + option, type=int, action="append", default=[],
                            help="Independently verified ID (repeatable)")
    parser.add_argument("--lust-id", type=int, action="append", default=[],
                        help="Additional verified Bloodlust aura spell ID (repeatable)")
    parser.add_argument("--include-late", action="store_true", help="Include later non-hostile records")
    parser.add_argument("--output", type=Path, help="New local JSON file containing private GUIDs")
    args = parser.parse_args()
    if any(i <= 0 for i in args.lust_id + args.immune_aura + args.expected_encounter + args.proc_id
           + args.boss_npc + args.budget_npc):
        parser.error("IDs must be positive integers")
    try:
        with args.combat_log.open(encoding="utf-8-sig") as stream:
            ledger = reconstruct(stream, args.key, args.player, args.include_late, args.lust_id,
                                 args.immune_aura, args.expected_encounter, args.proc_id, args.access,
                                 args.boss_npc, args.budget_npc)
        text = json.dumps(ledger, indent=2, allow_nan=False)
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                print(text, file=stream)
        else:
            print(text)
    except (OSError, ValueError, IndexError, csv.Error, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
