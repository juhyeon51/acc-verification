"""C2 `@implements` tag parser (docs/interfaces.md C2, decision 004).

Finds every block comment carrying `@implements` in a .c file and binds it to the
function definition that starts on the line right after the comment (C2-3). Returns
the function name, its line range (definition line .. closing brace) and the body
span (character offsets inside the braces) used by the mutation tool.

Errors (never silently ignored, C2-4): malformed tag, tag in a `//` comment,
orphan tag (no function definition on the next line), unknown requirement ID.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from contracts import extract_implements, function_ref

ROOT = Path(__file__).resolve().parent.parent
_IDENT_BEFORE_PAREN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\($")


class TagError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class TaggedFunction:
    path: str            # repo-relative, '/' separators
    name: str
    reqs: tuple[str, ...]
    start_line: int      # first line of the definition (1-based)
    end_line: int        # line of the closing brace
    body_start: int      # offset just after '{'
    body_end: int        # offset of the closing '}'

    @property
    def ref(self) -> str:
        return function_ref(self.path, self.name)

    @property
    def one_to_many(self) -> bool:
        return len(self.reqs) > 1


@dataclass
class TagMap:
    functions: list[TaggedFunction] = field(default_factory=list)

    def for_req(self, req_id: str) -> list[TaggedFunction]:
        return [f for f in self.functions if req_id in f.reqs]

    def reqs(self) -> set[str]:
        return {r for f in self.functions for r in f.reqs}


def _scan(text: str):
    """Yield ('block'|'line', start, end) for comments, skipping string/char literals."""
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            yield "block", i, j
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            yield "line", i, j
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
        else:
            i += 1


def code_mask(text: str) -> list[bool]:
    """True for characters that are code (not inside comments or string/char literals)."""
    mask = [True] * len(text)
    i, n = 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
        elif text[i] in "\"'":
            q, j = text[i], i + 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
        else:
            i += 1
            continue
        for k in range(i, j):
            mask[k] = False
        i = j
    return mask


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def parse_file(path: str | Path, known_ids: set[str] | None = None, root: Path = ROOT) -> TagMap:
    path = Path(path)
    abs_path = path if path.is_absolute() else root / path
    try:
        rel = abs_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        rel = abs_path.as_posix()
    text = abs_path.read_text(encoding="utf-8")
    mask = code_mask(text)
    lines = text.split("\n")
    problems: list[str] = []
    out = TagMap()

    for kind, s, e in _scan(text):
        body = text[s:e]
        if "@implements" not in body:
            continue
        line = _line_of(text, s)
        if kind == "line":
            problems.append(f"{rel}:{line}: @implements in a // comment is not allowed (C2-2)")
            continue
        try:
            ids = extract_implements(body)
        except ValueError as exc:
            problems.append(f"{rel}:{line}: {exc}")
            continue
        end_line = _line_of(text, e - 1)
        # C2-3: the next line must start the function definition
        nxt = end_line  # index of the following line in `lines` (0-based)
        if nxt >= len(lines) or not lines[nxt].strip() or lines[nxt].lstrip().startswith(("/*", "//", "#")):
            problems.append(f"{rel}:{line}: orphan tag (no function definition right after the comment)")
            continue
        start_off = sum(len(x) + 1 for x in lines[:nxt])
        # header runs until the first code '{' or ';'
        k = start_off
        while k < len(text) and not (mask[k] and text[k] in "{;"):
            k += 1
        header = text[start_off:k]
        paren = header.find("(")
        m = _IDENT_BEFORE_PAREN.search(header[:paren + 1]) if paren >= 0 else None
        if k >= len(text) or text[k] != "{" or m is None:
            problems.append(f"{rel}:{line}: orphan tag (line {nxt + 1} is not a function definition)")
            continue
        depth, j = 0, k
        while j < len(text):
            if mask[j]:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
            j += 1
        if depth != 0:
            problems.append(f"{rel}:{line}: unbalanced braces in {m.group(1)}")
            continue
        if known_ids is not None:
            unknown = [r for r in ids if r not in known_ids]
            if unknown:
                problems.append(f"{rel}:{line}: unknown requirement ID(s) {unknown}")
                continue
        out.functions.append(TaggedFunction(rel, m.group(1), tuple(ids), nxt + 1,
                                            _line_of(text, j), k + 1, j))
    if problems:
        raise TagError(problems)
    return out


def parse_files(paths, known_ids: set[str] | None = None, root: Path = ROOT) -> TagMap:
    tm = TagMap()
    problems: list[str] = []
    for p in paths:
        try:
            tm.functions.extend(parse_file(p, known_ids, root).functions)
        except TagError as e:
            problems.extend(e.problems)
    if problems:
        raise TagError(problems)
    return tm
