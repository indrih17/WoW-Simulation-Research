"""Read-only local evidence for a SimulationCraft patch. Python 3.9+ and Git."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


def audit_report(path, head, versions, expected_realm):
    """Check the selected data for the simulation and each actor separately."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    sim = data["sim"]
    options = sim["options"]
    revision = str(data.get("git_revision", ""))
    print(f"Report {path.name} revision={revision or 'unknown'} "
          f"iterations={options.get('iterations')} threads={options.get('threads')} "
          f"seed={options.get('seed')} fight_style={options.get('fight_style')}")
    issues = []
    if not re.fullmatch(r"[a-fA-F0-9]{7,40}", revision) or not head.startswith(revision.lower()):
        issues.append("Report git revision missing or different from HEAD")

    def check_dbc(owner, dbc, expected):
        used = dbc.get("version_used")
        selected = dbc.get(used, {})
        version = selected.get("wow_version")
        hotfix = selected.get("hotfix_date"), selected.get("hotfix_build")
        print(f"{owner} {used} {version} hotfix={hotfix}")
        if expected and used != expected:
            issues.append(f"{owner} selected {used}, expected {expected}")
        if used not in versions or not version or version != versions[used][0]:
            issues.append(f"{owner} DBC missing or different from local data")
        else:
            if tuple(map(str, hotfix)) != versions[used][1]:
                issues.append(f"{owner} hotfix date/build differs or is missing")
            if selected.get("hotfix_hash") != versions[used][2]:
                issues.append(f"{owner} hotfix hash differs or is missing")
        return used

    realm = check_dbc("simulation", options.get("dbc", {}), expected_realm)
    if not sim.get("players"):
        issues.append("No players in report")
    for i, player in enumerate(sim.get("players", [])):
        actor = f"player[{i}] {player.get('name')} {player.get('specialization')} role={player.get('role')}"
        check_dbc(actor, player.get("dbc", {}), realm)
        count = player.get("collected_data", {}).get("fight_length", {}).get("count")
        print(f"  measured fight samples={count}")
        if not isinstance(count, int) or count <= 0:
            issues.append(f"{actor} missing positive fight length sample count")
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--base", help="locally available target branch or SHA")
    parser.add_argument("--report", type=Path, help="existing full SimC JSON report for this checkout")
    parser.add_argument("--expect", choices=("Live", "PTR"), help="expected database in the report")
    parser.add_argument("--spell", type=int, action="append", default=[])
    parser.add_argument("--class-file", default="allspells", help="dump stem, e.g. druid or deathknight")
    args = parser.parse_args()
    if args.expect and not args.report:
        parser.error("--expect requires --report")
    root = args.repo.resolve()
    if not (root/"engine/action/action.cpp").is_file() or not re.fullmatch("[a-z_]+", args.class_file):
        parser.error("Pass a SimC root and a plain dump stem")
    def git(*argv, diff_check=False):
        result = subprocess.run(["git","--no-optional-locks","-C",str(root),*argv],
                                stdout=subprocess.PIPE, encoding="utf-8", errors="replace")
        if result.returncode and not (diff_check and result.returncode in (1, 2)):
            raise SystemExit(result.returncode)
        return result.stdout.strip()
    print("Local only. No fetch, GitHub search or executable verification.")
    print("HEAD", git("log","-1","--format=%H %s"))
    status = git("status","--short","--branch")
    print(status)
    issues = []
    versions = {}
    for suffix in ("","_ptr"):
        version = root/f"engine/dbc/generated/client_data_version{suffix}.inc"
        dump = root/f"SpellDataDump/{args.class_file}{suffix}.txt"
        info = root/f"SpellDataDump/build_info{suffix}.txt"
        if not all(p.is_file() for p in (version,dump,info)):
            issues.append(f"Missing generated data or dump for {dump.name}")
            continue
        generated = version.read_text(encoding="utf-8")
        v = re.search(r'CLIENT_DATA_WOW_VERSION\s+"([^"]+)"', generated)
        date = re.search(r'CLIENT_DATA_HOTFIX_DATE\s+"([^"]+)"', generated)
        number = re.search(r'CLIENT_DATA_HOTFIX_BUILD\s+\((\d+)\)', generated)
        digest = re.search(r'CLIENT_DATA_HOTFIX_HASH\s+"([^"]+)"', generated)
        build = info.read_text(encoding="utf-8").partition('\n')[0].strip()
        print(build)
        with dump.open(encoding="utf-8-sig",errors="replace",newline="\n") as stream:
            header = stream.readline()
            realm = "PTR" if suffix else "Live"
            if not v or any(f"World of Warcraft {v[1]} {realm}" not in t for t in (build,header)):
                issues.append(f"Version mismatch or unknown format: {version.name}, {info.name}, {dump.name}")
            else:
                hotfix = re.search(r"hotfix (\d{4}-\d{2}-\d{2})/(\d+)", build)
                if not (date and number and digest and hotfix):
                    issues.append(f"Missing hotfix metadata for {realm}")
                else:
                    if (date[1], number[1]) != hotfix.groups():
                        issues.append(f"Hotfix mismatch between {version.name} and {info.name}")
                    versions[realm] = (v[1], (date[1], number[1]), digest[1])
            if args.spell:
                ids = set(args.spell)
                for n,line in enumerate(stream,2):
                    m = re.match(r"Name\s*:\s*.*?\(id=(\d+)\)",line)
                    if m and int(m[1]) in ids:
                        print(f"{dump.name}:{n} {line.strip()}")
                        ids.remove(int(m[1]))
                        if not ids:
                            break
                if ids:
                    print(f"{dump.name}: not listed {sorted(ids)}. Check allspells, hotfixes and source.")
    if args.report:
        if len(status.splitlines()) > 1:
            print("NOTE local changes present. A matching SHA cannot establish binary equivalence.")
        try:
            issues.extend(audit_report(args.report, git("rev-parse","HEAD"), versions, args.expect))
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            issues.append(f"Unreadable or unsupported report: {error}")
    if args.base:
        base = git("rev-parse","--verify","--end-of-options",args.base+"^{commit}")
        fork = git("merge-base",base,"HEAD")
        print("Base",base,"merge base",fork)
        print("Committed PR diff",git("diff","--stat",fork,"HEAD"))
        print("Working tree vs HEAD",git("diff","--stat","HEAD"))
        paths = lambda *revs: set(git("diff","--name-only",*revs).splitlines())
        overlap = paths(fork,base) & (paths(fork,"HEAD") | paths("HEAD"))
        if overlap:
            print("Also changed upstream since fork, inspect overlaps:",*sorted(overlap),sep="\n")
        if git("diff","--check",fork,"HEAD",diff_check=True):
            issues.append("Whitespace/conflict markers in committed changes. Run git diff --check "+fork+" HEAD")
    else:
        print("No base supplied. PR comparison skipped.")
    if git("diff","--check","HEAD",diff_check=True):
        issues.append("Run git diff --check HEAD for local changes")
    for issue in issues:
        print("CHECK",issue)
    return int(bool(issues))

if __name__ == "__main__":
    sys.exit(main())
