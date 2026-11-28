#!/usr/bin/env python3
"""Build QuestXPData.lua: typical quest XP per quest level on WoW Forever.

    python3 tools/make_quest_xp.py            # latest QuestieDB master
    python3 tools/make_quest_xp.py --ref SHA  # a given QuestieDB commit

Reads the Forever data of QuestieDB (https://github.com/Questie/QuestieDB):

- support/Forever/QuestXP/xpDB-classic.lua and xpDB-traces.lua: quest level and
  full XP per quest. The traces file is built from real turn-ins recorded by
  Questie users on Forever, and wins over the Classic seed;
- data/Forever/foreverQuestDB.lua: zone and flags of each quest;
- support/Forever/Zones/dungeons.lua: which zones are dungeons and raids.

Only statistics are written (median, mean and count per level and type), not
QuestieDB's data. Quests are split into:

- dungeon: the quest's zone is a dungeon or raid;
- elite: any other quest above the full XP of its level in Blizzard's QuestXP
  table (reward tiers 125% and 150%), as elite group quests are;
- normal: the rest.

Repeatable and event quests are left out, and so are small quest-chain steps
(rewards of 25% of the level's full XP or less). Standard library only.
"""

import argparse
import datetime
import re
import statistics
import subprocess
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

REPO = "https://github.com/Questie/QuestieDB"
RAW = "https://raw.githubusercontent.com/Questie/QuestieDB/{ref}/{path}"
# Blizzard's QuestXP table (XP by quest level and reward tier), as exported in
# Questie's repository.
QUESTXP_DBC = ("https://raw.githubusercontent.com/Questie/Questie/master/"
               "ExternalScripts%28DONOTINCLUDEINRELEASE%29/DBC%20-%20WoW.tools/questxp_classic.csv")
OUT = Path(__file__).resolve().parent.parent / "QuestXPData.lua"
MAX_LEVEL = 60
# Reward tiers of the QuestXP table, as a share of the full XP of the level:
# 1 ~10%, 2 25%, 3 50%, 4 75%, 5 100% (a normal full quest), 6 125%, 7 150%.
FULL_TIER = 5


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8")


def fetch(ref, path):
    return get(RAW.format(ref=ref, path=path))


def tier_table():
    """{level: [xp of tier 0..9]} from the QuestXP table."""
    table = {}
    for line in get(QUESTXP_DBC).splitlines():
        cells = line.strip().split(",")
        if cells and cells[0].isdigit():
            table[int(cells[0])] = [int(c) for c in cells[1:]]
    return table


def tier_of(tiers, level, xp):
    """Closest reward tier of a quest's full XP (Forever can round differently)."""
    row = tiers[level]
    return min((i for i, v in enumerate(row) if v > 0), key=lambda i: abs(row[i] - xp))


def resolve(ref):
    out = subprocess.run(["git", "ls-remote", REPO + ".git", ref],
                         capture_output=True, text=True, check=True).stdout.split()
    if re.fullmatch(r"[0-9a-f]{40}", ref):
        return ref
    if not out:
        sys.exit(f"QuestieDB has no ref {ref!r}")
    return out[0]


# --- Minimal reader for Lua table literals (strings, numbers, nil, booleans, tables) ---

class LuaReader:
    TOKEN = re.compile(r"""(?:\s+|--\[\[.*?\]\]|--[^\n]*)*(?:
        (?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*') |
        (?P<num>-?(?:0x[0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)) |
        (?P<word>[A-Za-z_]\w*) |
        (?P<sym>[{}\[\]=,;])
    )""", re.X | re.S)

    def __init__(self, text, pos=0):
        self.text, self.pos = text, pos

    def next(self):
        m = self.TOKEN.match(self.text, self.pos)
        if not m:
            raise ValueError(f"cannot read Lua at {self.pos}: {self.text[self.pos:self.pos + 40]!r}")
        self.pos = m.end()
        kind = m.lastgroup
        return kind, m.group(kind)

    def peek(self):
        save = self.pos
        tok = self.next()
        self.pos = save
        return tok

    def value(self):
        kind, v = self.next()
        if kind == "str":
            return v[1:-1]
        if kind == "num":
            return int(v, 0) if re.fullmatch(r"-?(0x[0-9a-fA-F]+|\d+)", v) else float(v)
        if kind == "word":
            return {"nil": None, "true": True, "false": False}.get(v, v)
        if v == "{":
            return self.table()
        raise ValueError(f"unexpected {v!r} at {self.pos}")

    def table(self):
        t, i = {}, 1
        while True:
            kind, v = self.peek()
            if v == "}":
                self.next()
                return t
            if v == "[":
                self.next()
                key = self.value()
                self.next()  # ]
                self.next()  # =
                t[key] = self.value()
            else:
                t[i] = self.value()
                i += 1
            kind, v = self.peek()
            if v in (",", ";"):
                self.next()


# --- Inputs ---

def quest_xp(ref):
    xp = {}
    for path in ("support/Forever/QuestXP/xpDB-classic.lua", "support/Forever/QuestXP/xpDB-traces.lua"):
        for m in re.finditer(r"\[(\d+)\]\s*=\s*\{\s*(-?\d+)\s*,\s*(\d+)\s*\}", fetch(ref, path)):
            xp[int(m[1])] = (int(m[2]), int(m[3]))
    return xp


def quest_info(ref):
    text = fetch(ref, "data/Forever/foreverQuestDB.lua")
    head = text[text.index("questKeys"):]
    head = head[:head.index("\n}")]
    keys = {k: int(v) for k, v in re.findall(r"^\s*\['(\w+)'\]\s*=\s*(\d+),", head, re.M)}
    zone_key, flags_key = keys["zoneOrSort"], keys["specialFlags"]
    info = {}
    for m in re.finditer(r"^\s*\[(\d+)\]\s*=\s*(?=\{)", text, re.M):
        entry = LuaReader(text, m.end()).value()
        info[int(m[1])] = (entry.get(zone_key), entry.get(flags_key) or 0)
    return info


def dungeon_zones(ref):
    # One line per zone: [area] = {"Name", {alternative areas} or nil, parent, ...}
    text = fetch(ref, "support/Forever/Zones/dungeons.lua")
    zones = set()
    for m in re.finditer(r'^\s*\[(\d+)\]\s*=\s*\{\s*"(?:\\.|[^"\\])*"\s*,\s*(nil|\{[^}]*\})', text, re.M):
        zones.add(int(m[1]))
        zones.update(int(a) for a in re.findall(r"\d+", m[2]))
    if len(zones) < 20:
        sys.exit("dungeons.lua: too few dungeon zones read, has its format changed?")
    return zones


# --- Statistics ---

def build(ref):
    xp, info, dungeons, tiers = quest_xp(ref), quest_info(ref), dungeon_zones(ref), tier_table()
    groups = defaultdict(list)
    total = 0
    for qid, (level, full) in xp.items():
        if not (1 <= level <= MAX_LEVEL) or full <= 0:
            continue
        zone, flags = info.get(qid, (None, 0))
        if flags & 3:  # 1 repeatable, 2 needs an event
            continue
        tier = tier_of(tiers, level, full)
        if tier < FULL_TIER - 2:
            # Small quest-chain steps (talk to X, deliver a letter): left out,
            # they would drag the typical value far below what a quest gives.
            continue
        total += 1
        if zone in dungeons:
            t = "dungeon"
        elif tier > FULL_TIER:
            t = "elite"
        else:
            t = "normal"
        groups[t, level].append(full)

    stats = {}
    for (t, level), vals in groups.items():
        stats.setdefault(t, {})[level] = (
            int(round(statistics.median(vals))), int(round(statistics.mean(vals))), len(vals))
    return stats, total


def write(stats, ref, total):
    today = datetime.date.today().isoformat()
    lines = [
        "-- Generated by tools/make_quest_xp.py: do not edit by hand.",
        "-- Typical full quest XP on WoW Forever, per quest level and type, computed",
        "-- from QuestieDB's Forever data (https://github.com/Questie/QuestieDB).",
        "-- Each level: { median, mean, number of quests }.",
        "",
        "DingCalcQuestXP = {",
        f'    source = "QuestieDB {ref[:12]}",',
        f'    date = "{today}",',
        f"    quests = {total},",
    ]
    for t in ("normal", "elite", "dungeon"):
        lines.append(f"    {t} = {{")
        for level in sorted(stats.get(t, {})):
            med, mean, n = stats[t][level]
            lines.append(f"        [{level}] = {{ {med}, {mean}, {n} }},")
        lines.append("    },")
    lines.append("}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ref", default="master", help="QuestieDB branch, tag or commit (default: master)")
    args = ap.parse_args()
    ref = resolve(args.ref)
    stats, total = build(ref)
    write(stats, ref, total)
    print(f"{OUT.name}: {total} quests from QuestieDB {ref[:12]}")
    for t in ("normal", "elite", "dungeon"):
        print(f"  {t}: {sum(n for _, _, n in stats.get(t, {}).values())} quests, "
              f"{len(stats.get(t, {}))} levels")


if __name__ == "__main__":
    main()
