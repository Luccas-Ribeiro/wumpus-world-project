"""Parte comum dos motores lógicos.

Aqui fica o que os três motores compartilham: pegar as cláusulas da KB,
trocar cada símbolo por um número (P_1_2 -> 7, ¬P_1_2 -> -7, bem mais
rápido do que comparar tuplas) e medir tempo/inferências de cada consulta.
"""

import time
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from sympy.logic.boolalg import Boolean

from src.inference.base import InferenceStats, LogicalEngine
from src.inference.logical.cnf import Clause, to_cnf

type IntClause = frozenset[int]

_symbol_ids: dict[str, int] = {}
_symbol_names: list[str] = [""]


def symbol_id(name: str) -> int:
    """Número do símbolo (sempre > 0). Símbolos novos ganham o próximo número."""
    if name not in _symbol_ids:
        _symbol_ids[name] = len(_symbol_names)
        _symbol_names.append(name)
    return _symbol_ids[name]


def literal_name(literal: int) -> str:
    """Volta do número para o nome, pra conseguir ler nos logs."""
    name = _symbol_names[abs(literal)]
    return name if literal > 0 else f"¬{name}"


def encode(clause: Clause) -> IntClause:
    return frozenset(symbol_id(name) if positive else -symbol_id(name) for name, positive in clause)


@lru_cache(maxsize=200_000)
def encoded_cnf(sentence: Boolean) -> tuple[IntClause, ...]:
    return tuple(encode(clause) for clause in to_cnf(sentence))


@dataclass(frozen=True, slots=True)
class CompiledKB:
    """Cláusulas únicas e índice símbolo → cláusulas compilados por versão da KB."""

    clauses: list[IntClause]
    by_symbol: dict[int, tuple[int, ...]]


def compile_clauses(clauses: list[IntClause]) -> CompiledKB:
    """Indexa as cláusulas por símbolo para particionamento rápido."""
    by_symbol_lists: dict[int, list[int]] = defaultdict(list)
    for index, clause in enumerate(clauses):
        for literal in clause:
            by_symbol_lists[abs(literal)].append(index)
    by_symbol = {symbol: tuple(indices) for symbol, indices in by_symbol_lists.items()}
    return CompiledKB(clauses=clauses, by_symbol=by_symbol)


def kb_clauses(kb: Any) -> list[IntClause]:
    """Cláusulas da KB sem repetição."""
    clauses: dict[IntClause, None] = {}
    for sentence in kb.sentences:
        for clause in encoded_cnf(sentence):
            clauses.setdefault(clause, None)
    return list(clauses)


class CNFEngine(LogicalEngine):
    """Base dos motores que trabalham com as cláusulas da KB."""

    complete: bool = True  # False no encadeamento, que não prova tudo

    def __init__(self) -> None:
        super().__init__()
        self._kb_cache_key: tuple[int, int] | None = None
        self._compiled_kb: CompiledKB | None = None
        self._current_compiled: CompiledKB | None = None

    def _get_compiled_kb(self, kb: Any) -> CompiledKB:
        version = getattr(kb, "version", None)
        if isinstance(version, int):
            key = (id(kb), version)
            if key == self._kb_cache_key and self._compiled_kb is not None:
                return self._compiled_kb
            compiled = compile_clauses(kb_clauses(kb))
            self._kb_cache_key = key
            self._compiled_kb = compiled
            return compiled
        return compile_clauses(kb_clauses(kb))

    def entails(self, kb: Any, query: Boolean) -> bool:
        self.check_deadline()
        self._counter = 0
        start = time.perf_counter()
        try:
            compiled = self._get_compiled_kb(kb)
            self._current_compiled = compiled
            return self._entails(compiled.clauses, query)
        finally:
            self._current_compiled = None
            elapsed = time.perf_counter() - start
            self.stats.queries += 1
            self.stats.inferences += self._counter
            self.stats.seconds += elapsed
            self.stats.last_inferences = self._counter
            self.stats.last_seconds = elapsed

    def _entails(self, clauses: list[IntClause], query: Boolean) -> bool:
        """KB ⊨ α quando KB ∧ ¬α é insatisfazível.

        Se α tem mais de uma cláusula, testamos uma de cada vez
        (KB ⊨ c1 ∧ c2 é o mesmo que KB ⊨ c1 e KB ⊨ c2). Negar uma cláusula
        só dá fatos soltos, então a pergunta de segurança ¬P ∧ ¬W vira dois
        testes pequenos: KB ∧ P e KB ∧ W. Isso ajudou muito na Resolução.
        """
        for clause in encoded_cnf(query):
            self.check_deadline()
            if not self.refute(clauses, [frozenset({-literal}) for literal in clause]):
                return False
        return True

    def refute(self, clauses: list[IntClause], negated_query: list[IntClause]) -> bool:
        """True se clauses ∧ negated_query for insatisfazível."""
        raise NotImplementedError
