"""Resolução por refutação.

Junta ¬α na KB e vai resolvendo pares de cláusulas até sair a cláusula
vazia (provou) ou não aparecer mais nada novo (não provou).

Resolução pura explode muito rápido, então colocamos alguns controles:

- antes de começar, propagamos os fatos unitários da KB. Assim um ¬W_1_2 que
  vem de "não tem fedor em (1,1)" já entra pronto, e cláusulas grandes como
  "o Wumpus está em alguma das N células" perdem os literais que já são falsos;
- conjunto de suporte: toda resolução usa pelo menos uma cláusula que veio de
  ¬α (ou de uma resolução anterior). Dois axiomas nunca são resolvidos entre
  si. Continua completo se a KB for consistente;
- as cláusulas menores são processadas primeiro (fila de prioridade);
- se o resolvente tem um literal que já é fato, ele é descartado, e se tem a
  negação de um fato, esse literal sai;
- limite de cláusulas novas e de tempo. Passou do limite, desiste e responde
  False ("não provado"). Pro agente isso é seguro, ele só não vai considerar a
  célula segura. Cada vez que isso acontece conta em stats.limit_hits.

Mesmo assim pode ficar pesado quando a resposta é "não", porque aí precisa
gerar tudo o que dá pra gerar. O pior caso é ask_wumpus em grade grande.
"""

import heapq
import time
from collections import defaultdict
from itertools import count

from src.inference.logical.common import CNFEngine, IntClause

DEFAULT_MAX_CLAUSES = 20_000
DEFAULT_MAX_SECONDS = 2.0


class ResolutionEngine(CNFEngine):
    name = "Resolução"
    complete = True  # desde que não bata nos limites

    def __init__(
        self,
        max_clauses: int = DEFAULT_MAX_CLAUSES,
        max_seconds: float = DEFAULT_MAX_SECONDS,
    ) -> None:
        super().__init__()
        self.max_clauses = max_clauses
        self.max_seconds = max_seconds

    def refute(self, clauses: list[IntClause], negated_query: list[IntClause]) -> bool:
        self.check_deadline()
        simplified = self.propagate_units(clauses)
        if simplified is None:
            return True  # KB inconsistente, prova qualquer coisa
        deadline = time.perf_counter() + self.max_seconds

        known: set[IntClause] = set()
        units: set[int] = set()
        index: dict[int, list[IntClause]] = defaultdict(list)

        def add(clause: IntClause) -> None:
            known.add(clause)
            if len(clause) == 1:
                units.update(clause)
            for literal in clause:
                index[literal].append(clause)

        for clause in simplified:
            add(clause)

        support: list[tuple[int, int, IntClause]] = []
        order = count()
        for clause in negated_query:
            if not clause:
                return True
            if clause not in known:
                add(clause)
            heapq.heappush(support, (len(clause), next(order), clause))

        attempts = 0
        generated = 0
        while support:
            _, _, clause = heapq.heappop(support)
            for literal in clause:
                for other in tuple(index[-literal]):
                    self.count()
                    attempts += 1
                    if attempts % 256 == 0:
                        self.check_deadline()
                        if time.perf_counter() > deadline:
                            self.stats.limit_hits += 1
                            return False
                    resolvent = self._simplify((clause - {literal}) | (other - {-literal}), units)
                    if resolvent is None or resolvent in known:
                        continue
                    if not resolvent:
                        return True  # chegou na cláusula vazia
                    add(resolvent)
                    heapq.heappush(support, (len(resolvent), next(order), resolvent))
                    generated += 1
                    if generated > self.max_clauses:
                        self.stats.limit_hits += 1
                        return False
        return False  # não tem mais o que resolver

    def propagate_units(self, clauses: list[IntClause]) -> list[IntClause] | None:
        """Resolução só com fatos unitários até parar. None se a KB se contradiz."""
        if any(not clause for clause in clauses):
            return None
        occurrences: dict[int, list[IntClause]] = defaultdict(list)
        for clause in clauses:
            for literal in clause:
                # guardamos pela negação: quando -literal vira fato, essa cláusula perde um literal
                occurrences[-literal].append(clause)

        true: set[int] = set()
        pending = [next(iter(clause)) for clause in clauses if len(clause) == 1]
        while pending:
            literal = pending.pop()
            if literal in true:
                continue
            if -literal in true:
                return None
            true.add(literal)
            for clause in occurrences.get(literal, ()):
                if any(other in true for other in clause):
                    continue
                remaining = [other for other in clause if -other not in true]
                if not remaining:
                    return None
                if len(remaining) == 1:
                    self.count()
                    pending.append(remaining[0])

        simplified: dict[IntClause, None] = {frozenset({literal}): None for literal in true}
        for clause in clauses:
            if any(literal in true for literal in clause):
                continue
            simplified.setdefault(frozenset(l for l in clause if -l not in true), None)
        return list(simplified)

    @staticmethod
    def _simplify(clause: IntClause, units: set[int]) -> IntClause | None:
        """None se a cláusula for tautologia ou já estiver coberta por um fato."""
        if any(-literal in clause or literal in units for literal in clause):
            return None
        if any(-literal in units for literal in clause):
            return frozenset(literal for literal in clause if -literal not in units)
        return clause
