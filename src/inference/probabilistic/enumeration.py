"""Inferência por enumeração (6.2).

Calcula `P(Poço_q | evidências)` somando sobre todas as atribuições de poço da
fronteira que são consistentes com as brisas observadas (AIMA, seção 13.4):

    P(q | evidências) = α · Σ_{fronteira} P(brisas | poços) · P(poços)

As células fora da fronteira somam 1 e saem da conta. O custo é exponencial no
tamanho da fronteira. A busca é feita com *backtracking* e poda uma ramificação
assim que uma brisa já totalmente atribuída fica inconsistente, mas continua
enumerando todas as atribuições consistentes.
"""

from typing import Any

from src.core.models import Position
from src.inference.base import ProbabilisticEngine
from src.inference.probabilistic.problem import PitProblem


class EnumerationEngine(ProbabilisticEngine):
    """Soma sobre todas as atribuições consistentes da fronteira."""

    name = "Enumeração"

    def probability_of_pit(self, kb: Any, query: Position) -> float:
        with self._measure_query():
            problem = PitProblem.from_kb(kb)
            trivial = problem.trivial_answer(query)
            if trivial is not None:
                return trivial
            return self._frontier_posterior(problem)[query]

    def pit_probabilities(self, kb: Any) -> dict[Position, float]:
        """Uma única enumeração responde a fronteira inteira."""
        with self._measure_query():
            problem = PitProblem.from_kb(kb)
            posterior = self._frontier_posterior(problem) if problem.frontier else {}
            result: dict[Position, float] = {}
            for y in range(kb.height):
                for x in range(kb.width):
                    position = Position(x, y)
                    trivial = problem.trivial_answer(position)
                    result[position] = posterior[position] if trivial is None else trivial
            return result

    def _frontier_posterior(self, problem: PitProblem) -> dict[Position, float]:
        order = problem.frontier
        index = {cell: i for i, cell in enumerate(order)}

        # Cada brisa observada só pode ser avaliada depois que o último dos
        # seus vizinhos desconhecidos foi atribuído.
        ready_at: list[list[Position]] = [[] for _ in order]
        always_ready: list[Position] = []
        for observed in problem.breezes:
            unknown = [
                index[parent]
                for parent in problem.network.breeze_parents[observed]
                if parent in index
            ]
            (ready_at[max(unknown)] if unknown else always_ready).append(observed)

        pits: dict[Position, bool] = dict(problem.known)
        total = 0.0
        pit_mass = [0.0] * len(order)
        assignment = [False] * len(order)

        base_weight = 1.0
        for observed in always_ready:
            base_weight *= problem.breeze_likelihood(observed, pits)

        def extend(depth: int, weight: float) -> None:
            nonlocal total
            if depth == len(order):
                total += weight
                for i, has_pit in enumerate(assignment):
                    if has_pit:
                        pit_mass[i] += weight
                return

            cell = order[depth]
            prior = problem.prior(cell)
            for has_pit in (False, True):
                self.count()
                branch = weight * (prior if has_pit else 1.0 - prior)
                if branch == 0.0:
                    continue
                pits[cell] = has_pit
                assignment[depth] = has_pit
                for observed in ready_at[depth]:
                    branch *= problem.breeze_likelihood(observed, pits)
                    if branch == 0.0:
                        break
                if branch > 0.0:
                    extend(depth + 1, branch)

        if base_weight > 0.0:
            extend(0, base_weight)

        if total == 0.0:
            raise ValueError("as brisas observadas são inconsistentes com o modelo")
        return {cell: pit_mass[i] / total for i, cell in enumerate(order)}
