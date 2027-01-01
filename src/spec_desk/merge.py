"""Join two versions of a text. Different lines are joined. Two versions of one line are never chosen between."""

from __future__ import annotations

import difflib
from dataclasses import dataclass


@dataclass
class Clash:
    """One place that both sides changed in a different way. The text keeps the last agreed words there."""

    base: list[str]
    ours: list[str]
    theirs: list[str]
    before: str = ""


def _edits(base: list[str], new: list[str]) -> list[tuple[int, int, list[str]]]:
    """The changes from base to new, cut into the smallest pieces: one line for one line where that is possible."""
    found = []
    for what, a1, a2, b1, b2 in difflib.SequenceMatcher(None, base, new, autojunk=False).get_opcodes():
        if what == "equal":
            continue
        if what == "replace" and a2 - a1 == b2 - b1:
            found += [(a1 + i, a1 + i + 1, [new[b1 + i]]) for i in range(a2 - a1) if base[a1 + i] != new[b1 + i]]
        else:
            found.append((a1, a2, new[b1:b2]))
    return found


def _meet(one: tuple[int, int, list[str]], two: tuple[int, int, list[str]]) -> bool:
    (a1, a2, _), (b1, b2, _) = one, two
    if a1 == a2 or b1 == b2:  # at least one only adds lines: a clash only when that is inside the other's lines
        return (a1 > b1 and a1 < b2) or (b1 > a1 and b1 < a2)
    return a1 < b2 and b1 < a2


def merge_lines(base: list[str], ours: list[str], theirs: list[str]) -> tuple[list[str], list[Clash]]:
    mine, other = _edits(base, ours), _edits(base, theirs)
    other = [edit for edit in other if edit not in mine]
    result, clashes, at = [], [], 0
    groups: list[tuple[int, int, list, list]] = []
    for side, edits in ((0, mine), (1, other)):
        for edit in edits:
            groups.append((edit[0], edit[1], [edit] if side == 0 else [], [edit] if side == 1 else []))
    changed = True
    while changed:  # put edits that meet into one group, until no two groups meet
        changed = False
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                one, two = groups[i], groups[j]
                if _meet((one[0], one[1], []), (two[0], two[1], [])):
                    groups[i] = (min(one[0], two[0]), max(one[1], two[1]), one[2] + two[2], one[3] + two[3])
                    del groups[j]
                    changed = True
                    break
            if changed:
                break
    for start, stop, mine_here, other_here in sorted(groups, key=lambda g: (g[0], g[1], bool(g[3]))):
        result += base[at:start]
        if mine_here and other_here:
            one, two = _apply(base, start, stop, mine_here), _apply(base, start, stop, other_here)
            if one == two:
                result += one
            else:
                before = next((line for line in reversed(base[:start]) if line.strip()), "")
                clashes.append(Clash(base[start:stop], one, two, before))
                result += base[start:stop]
        else:
            result += _apply(base, start, stop, mine_here or other_here)
        at = max(at, stop)
    return result + base[at:], clashes


def _apply(base: list[str], start: int, stop: int, edits: list[tuple[int, int, list[str]]]) -> list[str]:
    lines, at = [], start
    for a1, a2, new in sorted(edits, key=lambda e: (e[0], e[1])):
        lines += base[at:a1] + new
        at = a2
    return lines + base[at:stop]


def merge_text(base: str, ours: str, theirs: str) -> tuple[str, list[Clash]]:
    """Join two texts with line feeds."""
    if ours == theirs or theirs == base:
        return ours, []
    if ours == base:
        return theirs, []
    lines, clashes = merge_lines(base.split("\n"), ours.split("\n"), theirs.split("\n"))
    return "\n".join(lines), clashes
