"""Local boolean query parser and matcher for exclusion simulation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from modules.text_normalizer import keyword_in_text


@dataclass
class MatchResult:
    matched: bool
    matched_terms: list[str]


def _tokenize(query: str) -> list[str]:
    tokens: list[str] = []
    i = 0
    q = query.strip()
    while i < len(q):
        if q[i].isspace():
            i += 1
            continue
        if q[i] == "(":
            tokens.append("(")
            i += 1
            continue
        if q[i] == ")":
            tokens.append(")")
            i += 1
            continue
        if q[i] == '"':
            end = q.find('"', i + 1)
            if end == -1:
                tokens.append(q[i:])
                break
            tokens.append(q[i : end + 1])
            i = end + 1
            continue
        m = re.match(r"[A-Za-z0-9çğıöşüÇĞİÖŞÜ_\*]+", q[i:])
        if m:
            tokens.append(m.group(0))
            i += m.end()
            continue
        i += 1
    return tokens


class BooleanParser:
    def __init__(self, query: str):
        self.tokens = _tokenize(query)
        self.pos = 0
        self.matched_terms: list[str] = []
        self.text_norm = ""
        self.text_unacc = ""

    def _peek(self) -> Optional[str]:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def _consume(self, expected: Optional[str] = None) -> str:
        tok = self.tokens[self.pos]
        if expected and tok.upper() != expected.upper():
            raise ValueError(f"Beklenen {expected}, bulunan {tok}")
        self.pos += 1
        return tok

    def parse_or(self) -> "BoolNode":
        node = self.parse_and()
        while self._peek() and self._peek().upper() == "OR":
            self._consume("OR")
            right = self.parse_and()
            node = OrNode(node, right)
        return node

    def parse_and(self) -> "BoolNode":
        node = self.parse_not()
        while self._peek() and self._peek().upper() in ("AND", "NOT"):
            if self._peek().upper() == "AND":
                self._consume("AND")
                if self._peek() and self._peek().upper() == "NOT":
                    self._consume("NOT")
                    right = NotNode(self.parse_not())
                    node = AndNode(node, right)
                else:
                    right = self.parse_not()
                    node = AndNode(node, right)
            elif self._peek().upper() == "NOT":
                self._consume("NOT")
                right = NotNode(self.parse_not())
                node = AndNode(node, right)
        return node

    def parse_not(self) -> "BoolNode":
        if self._peek() and self._peek().upper() == "NOT":
            self._consume("NOT")
            return NotNode(self.parse_primary())
        return self.parse_primary()

    def parse_primary(self) -> "BoolNode":
        tok = self._peek()
        if tok == "(":
            self._consume("(")
            node = self.parse_or()
            if self._peek() == ")":
                self._consume(")")
            return node
        if tok:
            self._consume()
            term = tok.strip('"')
            return TermNode(term)
        return TermNode("")

    def parse(self) -> "BoolNode":
        if not self.tokens:
            return TermNode("")
        return self.parse_or()


class BoolNode:
    def evaluate(self, norm: str, unacc: str, matched: list[str]) -> bool:
        raise NotImplementedError


class TermNode(BoolNode):
    def __init__(self, term: str):
        self.term = term

    def evaluate(self, norm: str, unacc: str, matched: list[str]) -> bool:
        if not self.term:
            return True
        if keyword_in_text(self.term, norm, unacc):
            matched.append(self.term)
            return True
        return False


class AndNode(BoolNode):
    def __init__(self, left: BoolNode, right: BoolNode):
        self.left = left
        self.right = right

    def evaluate(self, norm: str, unacc: str, matched: list[str]) -> bool:
        left_m: list[str] = []
        right_m: list[str] = []
        ok = self.left.evaluate(norm, unacc, left_m) and self.right.evaluate(norm, unacc, right_m)
        if ok:
            matched.extend(left_m + right_m)
        return ok


class OrNode(BoolNode):
    def __init__(self, left: BoolNode, right: BoolNode):
        self.left = left
        self.right = right

    def evaluate(self, norm: str, unacc: str, matched: list[str]) -> bool:
        left_m: list[str] = []
        right_m: list[str] = []
        if self.left.evaluate(norm, unacc, left_m):
            matched.extend(left_m)
            return True
        if self.right.evaluate(norm, unacc, right_m):
            matched.extend(right_m)
            return True
        return False


class NotNode(BoolNode):
    def __init__(self, child: BoolNode):
        self.child = child

    def evaluate(self, norm: str, unacc: str, matched: list[str]) -> bool:
        sub: list[str] = []
        return not self.child.evaluate(norm, unacc, sub)


def match_query(text_normalized: str, text_unaccented: str, query: str) -> MatchResult:
    if not query.strip():
        return MatchResult(matched=False, matched_terms=[])
    try:
        parser = BooleanParser(query)
        tree = parser.parse()
        matched: list[str] = []
        result = tree.evaluate(text_normalized, text_unaccented, matched)
        return MatchResult(matched=result, matched_terms=list(set(matched)))
    except (ValueError, IndexError):
        return MatchResult(matched=False, matched_terms=[])


def match_any_keyword(text_normalized: str, text_unaccented: str, keywords: list[str]) -> MatchResult:
    matched = []
    for kw in keywords:
        if keyword_in_text(kw, text_normalized, text_unaccented):
            matched.append(kw)
    return MatchResult(matched=bool(matched), matched_terms=matched)
