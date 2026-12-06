"""DPLL (propagação de unidade, símbolo puro e backtracking).

Para saber se KB ⊨ α, testamos se KB ∧ ¬α tem modelo.

A busca é feita com laço em vez de recursão, porque o 15x15 tem quase mil
símbolos e estourava o limite de recursão do Python. As atribuições vão
numa pilha (trail), e voltar atrás é só desempilhar até a última decisão.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence

from src.inference.logical.common import CNFEngine, IntClause


class DPLLEngine(CNFEngine):
    name = "DPLL"
    complete = True
    _MAX_CACHE = 64

    def __init__(self) -> None:
        super().__init__()
        self._component_sat_cache: dict[frozenset[IntClause], bool] = {}
        self._kb_sat_cache: dict[tuple[IntClause, ...] | tuple[int, int], bool] = {}

    def refute(self, clauses: list[IntClause], negated_query: list[IntClause]) -> bool:
        if any(not clause for clause in clauses):
            return True

        use_compiled = (
            self._current_compiled is not None
            and self._current_compiled.clauses is clauses
        )
        by_symbol = self._current_compiled.by_symbol if use_compiled else None

        relevant, remaining = partition_clauses(clauses, negated_query, by_symbol=by_symbol)
        if negated_query and not self.satisfiable(relevant + negated_query):
            return True

        # Se o componente da consulta ainda tem modelo (ou negated_query é vazio,
        # como em query=False), só há refutação se algum outro componente da KB
        # for insatisfazível. O cache evita retestar as ~25k cláusulas do Wumpus
        # quando a KB não mudou entre consultas.
        kb_key: tuple[IntClause, ...] | tuple[int, int] = (
            self._kb_cache_key
            if use_compiled and self._kb_cache_key is not None
            else tuple(clauses)
        )
        kb_sat = self._kb_sat_cache.get(kb_key)
        if kb_sat is not None:
            return not kb_sat

        to_check = remaining if negated_query else clauses
        for component in connected_components(to_check):
            if not self._is_component_satisfiable(component):
                self._cache_put(self._kb_sat_cache, kb_key, False)
                return True

        self._cache_put(self._kb_sat_cache, kb_key, True)
        return False

    def _is_component_satisfiable(self, component: list[IntClause]) -> bool:
        key = frozenset(component)
        cached = self._component_sat_cache.get(key)
        if cached is not None:
            return cached
        result = self.satisfiable(component)
        self._cache_put(self._component_sat_cache, key, result)
        return result

    def _cache_put[K](self, cache: dict[K, bool], key: K, value: bool) -> None:
        if len(cache) >= self._MAX_CACHE:
            cache.pop(next(iter(cache)))
        cache[key] = value

    def satisfiable(self, clauses: list[IntClause]) -> bool:
        return _Solver(
            list(dict.fromkeys(clauses)),
            self.count,
            self.check_deadline,
        ).solve()


def partition_clauses(
    clauses: list[IntClause],
    negated_query: list[IntClause],
    by_symbol: Mapping[int, Sequence[int]] | None = None,
) -> tuple[list[IntClause], list[IntClause]]:
    """Separa as cláusulas ligadas aos símbolos da consulta das demais."""
    if not negated_query:
        return [], list(clauses)

    if by_symbol is None:
        built: dict[int, list[int]] = defaultdict(list)
        for index, clause in enumerate(clauses):
            for literal in clause:
                built[abs(literal)].append(index)
        by_symbol = built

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

    relevant: list[IntClause] = []
    remaining: list[IntClause] = []
    for index, clause in enumerate(clauses):
        if index in kept:
            relevant.append(clause)
        else:
            remaining.append(clause)
    return relevant, remaining


def relevant_clauses(clauses: list[IntClause], negated_query: list[IntClause]) -> list[IntClause]:
    """Só as cláusulas que se ligam aos símbolos da consulta."""
    return partition_clauses(clauses, negated_query)[0]


def connected_components(clauses: list[IntClause]) -> list[list[IntClause]]:
    """Agrupa cláusulas em componentes conexos por símbolos compartilhados."""
    if not clauses:
        return []

    by_symbol: dict[int, list[int]] = defaultdict(list)
    for index, clause in enumerate(clauses):
        for literal in clause:
            by_symbol[abs(literal)].append(index)

    visited: set[int] = set()
    visited_symbols: set[int] = set()
    components: list[list[IntClause]] = []
    for start in range(len(clauses)):
        if start in visited:
            continue
        stack = [start]
        visited.add(start)
        indices: list[int] = []
        while stack:
            current = stack.pop()
            indices.append(current)
            for literal in clauses[current]:
                symbol = abs(literal)
                if symbol in visited_symbols:
                    continue
                visited_symbols.add(symbol)
                for neighbor in by_symbol[symbol]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        stack.append(neighbor)
        indices.sort()
        components.append([clauses[i] for i in indices])
    return components


class _Solver:
    def __init__(self, clauses: list[IntClause], count, check_deadline=None) -> None:
        self.clauses = [tuple(clause) for clause in clauses]
        self.count = count
        self.check_deadline = check_deadline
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

    def scan(self) -> tuple[list[int], tuple[int, ...] | None, bool, tuple[int, ...] | None]:
        """Acha símbolos puros, a menor cláusula aberta e a menor cláusula só positiva."""
        polarity: dict[int, int] = {}
        shortest: tuple[int, ...] | None = None
        shortest_size = 0
        shortest_all_negative = False
        shortest_positive: tuple[int, ...] | None = None
        shortest_positive_size = 0

        for clause in self.active_clauses:
            open_literals = []
            all_positive = True
            all_negative = True
            for literal in clause:
                current = self.value(literal)
                if current:
                    break
                if current is None:
                    open_literals.append(literal)
                    if literal > 0:
                        all_negative = False
                    else:
                        all_positive = False
            else:
                for literal in open_literals:
                    seen = polarity.get(abs(literal))
                    polarity[abs(literal)] = literal if seen in (None, literal) else 0
                size = len(open_literals)
                if shortest is None or size < shortest_size:
                    shortest = tuple(open_literals)
                    shortest_size = size
                    shortest_all_negative = all_negative
                if all_positive and (
                    shortest_positive is None or size < shortest_positive_size
                ):
                    shortest_positive = tuple(open_literals)
                    shortest_positive_size = size

        pure = [literal for literal in polarity.values() if literal != 0]
        return pure, shortest, shortest_all_negative, shortest_positive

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

        # Cláusulas já satisfeitas no nível 0 nunca voltam a abrir no backtracking.
        self.active_clauses = [
            clause
            for clause in self.clauses
            if not any(self.value(literal) for literal in clause)
        ]

        decisions: list[tuple[int, int, bool]] = []  # (posição no trail, literal, já testou o outro valor?)
        iterations = 0
        while True:
            iterations += 1
            if self.check_deadline is not None and iterations % 256 == 0:
                self.check_deadline()
            pure, shortest, shortest_all_negative, shortest_positive = self.scan()
            if shortest is None:
                return True  # tudo satisfeito, achou modelo
            if pure:
                # símbolo puro nunca deixa cláusula falsa, então não precisa propagar
                for literal in pure:
                    self.assign(literal)
                self.count(len(pure))
                continue

            mark = len(self.trail)
            # Se a menor cláusula é só negativa (ex.: ¬W_i ∨ ¬W_j) e há uma cláusula
            # at-least-one aberta (ex.: W_0_0 ∨ ...), testar um literal positivo propaga
            # todas as negações pares em 1 decisão em vez de N² decisões.
            if shortest_all_negative and shortest_positive is not None:
                literal = shortest_positive[0]
            else:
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
