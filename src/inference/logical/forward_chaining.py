"""Encadeamento para frente (PL-FC-ENTAILS do livro).

O encadeamento só funciona com regras do tipo p1 ∧ ... ∧ pn ⇒ q, mas os
axiomas do Wumpus têm OU e negação (B_1_1 ⇔ P_1_2 ∨ P_2_1, por exemplo).
Pra traduzir:

- cada literal negado vira um átomo positivo próprio: ¬P_1_2 funciona como
  "SemPoço_1_2". Como os literais já são números, o átomo de ¬X é só -X;
- a cláusula l1 ∨ ... ∨ lk vira k regras: "todos os outros falsos ⇒ li".
  Cláusula de um literal só vira fato.

Ex.: ¬B_0_0 ∨ P_1_0 ∨ P_0_1 gera B_0_0 ∧ SemPoço_1_0 ⇒ P_0_1 (entre outras).

Tudo que ele deriva está certo, mas ele não prova tudo (é incompleto),
porque não raciocina por casos. De A ∨ B e A ∨ ¬B sai A, mas nenhuma regra
dispara porque não sabemos nem B nem ¬B. No Wumpus isso aparece quando dois
fedores só se explicam com o Wumpus numa célula específica (por causa da
regra de "exatamente um Wumpus"). Tem um teste com esse caso em
tests/test_inference.py.

A consulta α é provada quando toda cláusula da CNF de α tem algum literal
derivado. Pra ¬P_x_y ∧ ¬W_x_y, precisa derivar SemPoço e SemWumpus.
"""

from collections import defaultdict, deque
from dataclasses import dataclass

from sympy.logic.boolalg import Boolean

from src.inference.logical.common import CNFEngine, IntClause, encoded_cnf, literal_name


@dataclass(frozen=True, slots=True)
class HornRule:
    premises: tuple[int, ...]
    conclusion: int

    def __str__(self) -> str:
        premises = " ∧ ".join(literal_name(p) for p in self.premises) or "⊤"
        return f"{premises} ⇒ {literal_name(self.conclusion)}"


def to_horn(clause: IntClause) -> list[HornRule]:
    """Uma regra pra cada literal da cláusula."""
    literals = tuple(clause)
    return [
        HornRule(tuple(-other for other in literals if other != literal), literal)
        for literal in literals
    ]


class ForwardChainingEngine(CNFEngine):
    name = "Encadeamento para frente"
    complete = False

    def __init__(self) -> None:
        super().__init__()
        self._inferred_cache_key: tuple[int, int] | None = None
        self._inferred_cache: frozenset[int] | None = None

    def _entails(self, clauses: list[IntClause], query: Boolean) -> bool:
        goals = encoded_cnf(query)
        use_cache = (
            self._current_compiled is not None
            and self._current_compiled.clauses is clauses
            and self._kb_cache_key is not None
        )
        if use_cache:
            if (
                self._kb_cache_key == self._inferred_cache_key
                and self._inferred_cache is not None
            ):
                inferred = self._inferred_cache
                self.count(max(1, len(goals)))
            else:
                inferred = frozenset(self.forward_chain(clauses))
                self._inferred_cache_key = self._kb_cache_key
                self._inferred_cache = inferred
        else:
            inferred = self.forward_chain(clauses)
        return all(any(literal in inferred for literal in goal) for goal in goals)

    def forward_chain(self, clauses: list[IntClause]) -> set[int]:
        """Roda até não dar pra derivar mais nada e devolve tudo que foi derivado."""
        rules = [rule for clause in clauses for rule in to_horn(clause)]
        missing = [len(rule.premises) for rule in rules]  # o count[c] do livro
        waiting: dict[int, list[int]] = defaultdict(list)
        agenda: deque[int] = deque()
        for number, rule in enumerate(rules):
            if rule.premises:
                for premise in rule.premises:
                    waiting[premise].append(number)
            else:
                agenda.append(rule.conclusion)

        inferred: set[int] = set()
        while agenda:
            atom = agenda.popleft()
            if atom in inferred:
                continue
            inferred.add(atom)
            for number in waiting.get(atom, ()):
                missing[number] -= 1
                if missing[number] == 0:
                    self.count()  # regra disparou
                    agenda.append(rules[number].conclusion)
        return inferred
