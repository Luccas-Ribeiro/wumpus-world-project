"""Eliminação de variáveis (6.3).

Cada variável é "há poço na célula c". A rede vira uma lista de **fatores**:

* um fator de prior por célula desconhecida;
* um fator por brisa observada, sobre os vizinhos dessa célula.

Para responder `P(Poço_q | evidências)`:

1. **Restrição por evidência:** fixa em "sem poço" as variáveis das células
   visitadas dentro dos fatores de brisa.
2. Descarta os fatores que não se ligam à consulta (não mudam o resultado).
3. Elimina cada variável oculta, na ordem dada por uma heurística gulosa:
   multiplica os fatores que a mencionam (**produto**) e soma a variável
   (**soma**).
4. Multiplica o que sobrou e **normaliza**.

O custo é exponencial apenas no maior fator criado (a largura da rede), não no
tamanho total da fronteira como na enumeração.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from itertools import product
from typing import Any

from src.core.models import Position
from src.inference.base import ProbabilisticEngine
from src.inference.probabilistic.problem import PitProblem

Assignment = tuple[bool, ...]


def _row_major(position: Position) -> tuple[int, int]:
    return (position.y, position.x)


@dataclass(frozen=True, eq=False)
class Factor:
    """Tabela de valores não normalizados sobre variáveis booleanas."""

    variables: tuple[Position, ...]
    table: Mapping[Assignment, float]

    @classmethod
    def from_function(
        cls,
        variables: Iterable[Position],
        function: Callable[[Mapping[Position, bool]], float],
    ) -> "Factor":
        scope = tuple(variables)
        table = {
            values: function(dict(zip(scope, values)))
            for values in product((False, True), repeat=len(scope))
        }
        return cls(scope, table)

    def restrict(self, variable: Position, value: bool) -> "Factor":
        """Fixa `variable = value` e remove a variável do fator."""
        if variable not in self.variables:
            return self
        position = self.variables.index(variable)
        scope = self.variables[:position] + self.variables[position + 1 :]
        table = {
            values[:position] + values[position + 1 :]: weight
            for values, weight in self.table.items()
            if values[position] == value
        }
        return Factor(scope, table)

    def multiply(self, other: "Factor") -> "Factor":
        """Produto ponto a ponto, sobre a união das variáveis."""
        scope = self.variables + tuple(v for v in other.variables if v not in self.variables)
        left = [scope.index(v) for v in self.variables]
        right = [scope.index(v) for v in other.variables]
        table = {
            values: self.table[tuple(values[i] for i in left)]
            * other.table[tuple(values[i] for i in right)]
            for values in product((False, True), repeat=len(scope))
        }
        return Factor(scope, table)

    def sum_out(self, variable: Position) -> "Factor":
        """Soma a variável, removendo-a do fator."""
        position = self.variables.index(variable)
        scope = self.variables[:position] + self.variables[position + 1 :]
        table: dict[Assignment, float] = {}
        for values, weight in self.table.items():
            reduced = values[:position] + values[position + 1 :]
            table[reduced] = table.get(reduced, 0.0) + weight
        return Factor(scope, table)

    def normalize(self) -> "Factor":
        total = sum(self.table.values())
        if total == 0.0:
            raise ValueError("as brisas observadas são inconsistentes com o modelo")
        return Factor(self.variables, {k: v / total for k, v in self.table.items()})


def _multiply_all(
    factors: Iterable[Factor],
    count: Callable[[int], None] | None = None,
) -> Factor:
    iterator = iter(factors)
    result = next(iterator, None)
    if result is None:
        return Factor((), {(): 1.0})
    for factor in iterator:
        result = result.multiply(factor)
        if count is not None:
            count(len(result.table))
    return result


class VariableEliminationEngine(ProbabilisticEngine):
    """Elimina as variáveis ocultas uma a uma, somando fatores."""

    name = "Eliminação de Variáveis"

    def probability_of_pit(self, kb: Any, query: Position) -> float:
        with self._measure_query():
            problem = PitProblem.from_kb(kb)
            trivial = problem.trivial_answer(query)
            if trivial is not None:
                return trivial
            return self._posterior(problem, query)

    def pit_probabilities(self, kb: Any) -> dict[Position, float]:
        with self._measure_query():
            problem = PitProblem.from_kb(kb)
            result: dict[Position, float] = {}
            for y in range(kb.height):
                for x in range(kb.width):
                    position = Position(x, y)
                    trivial = problem.trivial_answer(position)
                    result[position] = (
                        self._posterior(problem, position) if trivial is None else trivial
                    )
            return result

    @staticmethod
    def _build_factors(problem: PitProblem) -> list[Factor]:
        factors = [
            Factor(
                (cell,),
                {(False,): 1.0 - problem.prior(cell), (True,): problem.prior(cell)},
            )
            for cell in problem.frontier
        ]
        for observed in problem.breezes:
            parents = problem.network.breeze_parents[observed]
            factor = Factor.from_function(
                parents, lambda pits, o=observed: problem.breeze_likelihood(o, pits)
            )
            for parent in parents:
                if parent in problem.known:
                    factor = factor.restrict(parent, problem.known[parent])
            if not factor.variables and factor.table[()] == 0.0:
                raise ValueError("as brisas observadas são inconsistentes com o modelo")
            factors.append(factor)
        return factors

    @staticmethod
    def _connected_to(query: Position, factors: list[Factor]) -> list[Factor]:
        """Fatores ligados à consulta por variáveis compartilhadas."""
        reached = {query}
        selected: list[Factor] = []
        pending = [factor for factor in factors if factor.variables]
        changed = True
        while changed:
            changed = False
            for factor in list(pending):
                if reached.intersection(factor.variables):
                    reached.update(factor.variables)
                    selected.append(factor)
                    pending.remove(factor)
                    changed = True
        return selected

    @staticmethod
    def _next_to_eliminate(hidden: set[Position], factors: list[Factor]) -> Position:
        """Heurística gulosa: a variável que cria o menor fator."""

        def created_size(variable: Position) -> tuple[int, tuple[int, int]]:
            scope: set[Position] = set()
            for factor in factors:
                if variable in factor.variables:
                    scope.update(factor.variables)
            return (len(scope) - 1, _row_major(variable))

        return min(hidden, key=created_size)

    def _posterior(self, problem: PitProblem, query: Position) -> float:
        factors = self._connected_to(query, self._build_factors(problem))
        hidden = {v for factor in factors for v in factor.variables} - {query}

        while hidden:
            variable = self._next_to_eliminate(hidden, factors)
            involved = [factor for factor in factors if variable in factor.variables]
            factors = [factor for factor in factors if variable not in factor.variables]
            combined = _multiply_all(involved, self.count)
            self.count(len(combined.table))
            factors.append(combined.sum_out(variable))
            hidden.discard(variable)

        joint = _multiply_all(factors, self.count).normalize()
        return joint.table[(True,)]
