"""Mutant generator for gate 2 (decision 003: own tool; decision 004: tagged bodies only).

Mutations are placed only inside the body of a function carrying `@implements`
(between its braces, code characters only: no comments or string literals).

Operators:
  ROR  relational replacement    <→<=,>=  <=→<,>  >→>=,<=  >=→>,<  ==→!=  !=→==
  AOR  arithmetic replacement    binary + ↔ -, * ↔ /
  LCR  logical connector         && ↔ ||
  NEG  condition negation        if (c) / while (c)  →  (!(c))
  CRP  constant replacement      0 / 0.0 → 1 / 1.0, any other literal → 0 / 0.0

Equivalent mutants are kept (protocol). Mutants that do not compile are reported
by the runner as build_error and excluded from scores.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

from traceability.tags import ROOT, TagMap, code_mask

_TOKEN = re.compile(r"""
    (?P<num>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?[fFuUlL]*)
  | (?P<id>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op><<=|>>=|->|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\||[-+*/%<>=!&|^~?:;,.(){}\[\]])
""", re.X)

ROR = {"<": ["<=", ">="], "<=": ["<", ">"], ">": [">=", "<="], ">=": [">", "<"],
       "==": ["!="], "!=": ["=="]}
AOR = {"+": ["-"], "-": ["+"], "*": ["/"], "/": ["*"]}
LCR = {"&&": ["||"], "||": ["&&"]}


@dataclass(frozen=True)
class Mutant:
    id: str
    path: str
    function: str          # contracts.function_ref
    targets: tuple         # requirement IDs of the function (1:N if > 1)
    operator: str
    line: int
    col: int
    start: int             # offsets in the source file
    end: int
    original: str
    replacement: str

    @property
    def one_to_many(self) -> bool:
        return len(self.targets) > 1

    def apply(self, text: str) -> str:
        assert text[self.start:self.end] == self.original, "source changed since generation"
        return text[:self.start] + self.replacement + text[self.end:]

    def as_row(self) -> dict:
        d = asdict(self)
        d["targets"] = " ".join(self.targets)
        d["one_to_many"] = self.one_to_many
        return d


def _tokens(text: str, mask: list[bool], lo: int, hi: int):
    toks = []
    i = lo
    while i < hi:
        if not mask[i] or text[i].isspace():
            i += 1
            continue
        m = _TOKEN.match(text, i, hi)
        if not m:
            i += 1
            continue
        toks.append((m.lastgroup, m.group(), m.start(), m.end()))
        i = m.end()
    return toks


def _const_replacement(lit: str) -> str:
    core = lit.rstrip("fFuUlL")
    suffix = lit[len(core):]
    is_float = any(c in core for c in ".eE")
    value = float(core)
    if is_float:
        return ("1.0" if value == 0 else "0.0") + suffix
    return ("1" if value == 0 else "0") + suffix


def _matching_paren(toks, k):
    depth = 0
    for j in range(k, len(toks)):
        if toks[j][1] == "(":
            depth += 1
        elif toks[j][1] == ")":
            depth -= 1
            if depth == 0:
                return j
    return None


def generate(tagmap: TagMap, root: Path = ROOT) -> list[Mutant]:
    out: list[Mutant] = []
    cache: dict[str, tuple[str, list[bool]]] = {}
    for fn in tagmap.functions:
        if fn.path not in cache:
            text = (root / fn.path).read_text(encoding="utf-8")
            cache[fn.path] = (text, code_mask(text))
        text, mask = cache[fn.path]
        toks = _tokens(text, mask, fn.body_start, fn.body_end)

        def add(op, start, end, repl):
            line = text.count("\n", 0, start) + 1
            col = start - (text.rfind("\n", 0, start) + 1) + 1
            out.append(Mutant("", fn.path, fn.ref, fn.reqs, op, line, col, start, end,
                              text[start:end], repl))

        for k, (kind, val, s, e) in enumerate(toks):
            prev = toks[k - 1] if k else None
            binary = prev is not None and (prev[0] in ("id", "num") or prev[1] in (")", "]"))
            if val in ROR:
                for r in ROR[val]:
                    add("ROR", s, e, r)
            elif val in AOR and binary:
                for r in AOR[val]:
                    add("AOR", s, e, r)
            elif val in LCR:
                for r in LCR[val]:
                    add("LCR", s, e, r)
            elif kind == "num":
                add("CRP", s, e, _const_replacement(val))
            elif kind == "id" and val in ("if", "while") and k + 1 < len(toks) and toks[k + 1][1] == "(":
                j = _matching_paren(toks, k + 1)
                if j is not None:
                    a, b = toks[k + 1][3], toks[j][2]  # inside the parentheses
                    add("NEG", a, b, f"!({text[a:b]})")
    for i, m in enumerate(out, 1):
        object.__setattr__(m, "id", f"M{i:04d}")
    return out
