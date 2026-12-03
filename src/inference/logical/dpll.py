"""DPLL (propagação de unidade, símbolo puro e backtracking).

Para saber se KB ⊨ α, testamos se KB ∧ ¬α tem modelo.

A busca é feita com laço em vez de recursão, porque o 15x15 tem quase mil
símbolos e estourava o limite de recursão do Python. As atribuições vão
numa pilha (trail), e voltar atrás é só desempilhar até a última decisão.
"""

from collections import defaultdict

from src.inference.logical.common import CNFEngine, IntClause


class DPLLEngine(CNFEngine):
    name = "DPLL"
    complete = True

    def refute(self, clauses: list[IntClause], negated_query: list[IntClause]) -> bool:
        return not self.satisfiable(relevant_clauses(clauses, negated_query) + negated_query)

    def satisfiable(self, clauses: list[IntClause]) -> bool:
        return _Solver(list(dict.fromkeys(clauses)), self.count).solve()


def relevant_clauses(clauses: list[IntClause], negated_query: list[IntClause]) -> list[IntClause]:
    """Só as cláusulas que se ligam aos símbolos da consulta.

    Grupos de cláusulas que não dividem nenhum símbolo podem ser testados
    separado, e como a KB do mundo real é consistente, os grupos que não
    tocam a consulta sempre têm modelo. Na prática: pergunta sobre poço não
    precisa das ~25 mil cláusulas do Wumpus no 15x15 (sem isso o DPLL
    levava quase 2s por consulta).
    """
    by_symbol: dict[int, list[int]] = defaultdict(list)
    for index, clause in enumerate(clauses):
        for literal in clause:
            by_symbol[abs(literal)].append(index)

    pending = list({abs(literal) for clause in negated_query for literal in clause})
    reached = set(pending)
    kept: set[int] = set()
    while pending:
        for index in by_symbol.get(pending.pop(), ()):
            if index in kept:
                continue
            kept.add(index)
            for literal in clauses[index]:
                if abs(literal) not in reached:
                    reached.add(abs(literal))
                    pending.append(abs(literal))
    return [clauses[index] for index in sorted(kept)]


class _Solver:
    def __init__(self, clauses: list[IntClause], count) -> None:
        self.clauses = [tuple(clause) for clause in clauses]
        self.count = count
        self.occurrences: dict[int, list[int]] = defaultdict(list)
        for index, clause in enumerate(self.clauses):
            for literal in clause:
                self.occurrences[literal].append(index)
        self.assignment: dict[int, bool] = {}
        self.trail: list[int] = []  # literais que viraram verdadeiros, na ordem

    def value(self, literal: int) -> bool | None:
        assigned = self.assignment.get(abs(literal))
        return None if assigned is None else assigned == (literal > 0)

    def assign(self, literal: int) -> None:
        self.assignment[abs(literal)] = literal > 0
        self.trail.append(literal)

    def undo(self, mark: int) -> None:
        while len(self.trail) > mark:
            del self.assignment[abs(self.trail.pop())]

    def propagate(self, start: int) -> bool:
        """Propagação de unidade a partir de trail[start]. Retorna False se der conflito."""
        head = start
        while head < len(self.trail):
            falsified = -self.trail[head]
            head += 1
            for index in self.occurrences.get(falsified, ()):
                unassigned = None
                open_literals = 0
                satisfied = False
                for literal in self.clauses[index]:
                    current = self.value(literal)
                    if current:
                        satisfied = True
                        break
                    if current is None:
                        open_literals += 1
                        unassigned = literal
                        if open_literals > 1:
                            break
                if satisfied or open_literals > 1:
                    continue
                if open_literals == 0:
                    return False  # cláusula toda falsa
                self.assign(unassigned)  # sobrou um literal só, ele tem que ser verdadeiro
                self.count()
        return True

    def scan(self) -> tuple[list[int], tuple[int, ...] | None]:
        """Acha os símbolos puros e a menor cláusula que ainda não foi satisfeita."""
        polarity: dict[int, int] = {}
        shortest: tuple[int, ...] | None = None
        shortest_size = 0
        for clause in self.clauses:
            open_literals = []
            for literal in clause:
                current = self.value(literal)
                if current:
                    break
                if current is None:
                    open_literals.append(literal)
            else:
                for literal in open_literals:
                    seen = polarity.get(abs(literal))
                    polarity[abs(literal)] = literal if seen in (None, literal) else 0
                if shortest is None or len(open_literals) < shortest_size:
                    shortest = tuple(open_literals)
                    shortest_size = len(open_literals)
        pure = [literal for literal in polarity.values() if literal != 0]
        return pure, shortest

    def solve(self) -> bool:
        if any(not clause for clause in self.clauses):
            return False
        for clause in self.clauses:
            if len(clause) == 1:
                current = self.value(clause[0])
                if current is False:
                    return False
                if current is None:
                    self.assign(clause[0])
        if not self.propagate(0):
            return False

        decisions: list[tuple[int, int, bool]] = []  # (posição no trail, literal, já testou o outro valor?)
        while True:
            pure, shortest = self.scan()
            if shortest is None:
                return True  # tudo satisfeito, achou modelo
            if pure:
                # símbolo puro nunca deixa cláusula falsa, então não precisa propagar
                for literal in pure:
                    self.assign(literal)
                self.count(len(pure))
                continue

            mark = len(self.trail)
            literal = shortest[0]
            decisions.append((mark, literal, False))
            self.assign(literal)
            self.count()

            while not self.propagate(mark):
                # backtracking: volta pra última decisão que ainda não testou o outro valor
                while decisions and decisions[-1][2]:
                    decisions.pop()
                if not decisions:
                    return False
                mark, literal, _ = decisions.pop()
                self.undo(mark)
                decisions.append((mark, -literal, True))
                self.assign(-literal)
                self.count()
