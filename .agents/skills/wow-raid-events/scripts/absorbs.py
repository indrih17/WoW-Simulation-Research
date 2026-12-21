"""Advanced CLEU v22 shield accounting. Amounts come only from SPELL_ABSORBED."""
from collections import defaultdict

AURAS = {"SPELL_AURA_APPLIED", "SPELL_AURA_REMOVED", "SPELL_AURA_REFRESH",
         "SPELL_AURA_APPLIED_DOSE", "SPELL_AURA_REMOVED_DOSE"}


def positive(value):
    if not value.isascii() or not value.isdecimal() or int(value) <= 0:
        raise ValueError(f"expected a positive integer, got {value!r}")
    return int(value)


def parse_absorb(row):
    # The swing layout omits the attacking spell triplet.
    if len(row) not in (19, 22):
        raise ValueError("unsupported v22 SPELL_ABSORBED layout")
    owner = row[-10]
    attack = "swing" if len(row) == 19 else str(positive(row[9]))
    if not owner or owner.isdecimal() or not row[1]:
        raise ValueError("invalid shield owner or attacker")
    return (row[5], owner, positive(row[-6])), attack, positive(row[-3])


class Shields:
    def __init__(self):
        self.events = defaultdict(list)

    def aura(self, row, t):
        if len(row) >= 13 and row[12] == "BUFF":
            amount = int(row[13]) if len(row) == 14 and row[13].isdecimal() else None
            self.events[row[5], row[1], int(row[9])].append((row[0], t, amount))

    def absorb(self, row, t, eligible):
        key, attack, amount = parse_absorb(row)
        self.events[key].append(("hit", t, (row[1], attack, amount, eligible)))

    def report(self, damage_guids):
        cycles = []
        by_target = defaultdict(int)
        for (guid, owner, spell), events in sorted(self.events.items()):
            if not any(k == "hit" and v[3] for k, _, v in events):
                continue
            current = None
            for kind, t, value in events:
                if current is None:
                    current = {"target": guid, "owner": owner, "shield_id": spell,
                               "initial": None, "remaining": None, "total": 0,
                               "group_total": 0, "records": [], "ambiguous": False}
                    cycles.append(current)
                if kind == "hit":
                    source, attack, amount, eligible = value
                    current["total"] += amount
                    if eligible:
                        by_target[guid] += amount
                        current["group_total"] += amount
                        current["records"].append([t, source, attack, amount])
                elif kind == "SPELL_AURA_APPLIED":
                    # Equal snapshots before the first hit are not additive.
                    if current["total"] or ("applied_ms" in current and current["initial"] != value):
                        current["ambiguous"] = True
                    current.setdefault("applied_ms", t)
                    current["initial"] = value
                elif kind == "SPELL_AURA_REMOVED":
                    current.update(remaining=value, removed_ms=t)
                    current = None
                else:
                    current["ambiguous"] = True
        cycles = [x for x in cycles if x["records"]]
        for x in cycles:
            if x.pop("ambiguous"):
                x["status"] = "ambiguous"
            elif x["initial"] is None or x["remaining"] is None:
                x["status"] = "incomplete"
            else:
                x["delta"] = x["initial"] - x["remaining"] - x["total"]
                x["status"] = "balanced" if x["delta"] == 0 else "mismatch"
        return {"group_total": sum(by_target.values()), "by_target": dict(by_target),
                "absorb_only": sorted(by_target.keys() - damage_guids), "cycles": cycles}
