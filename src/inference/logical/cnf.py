"""Conversão das sentenças do SymPy para CNF.

Fizemos a conversão na mão (sem sympy.to_cnf), seguindo os passos do livro:
tirar ⇔ e ⇒, levar a negação até os símbolos e distribuir o OU sobre o E.

Os passos rodam em cima de tuplas tipo ("or", a, b) e ("not", "P_1_2"),
porque criar objetos do SymPy no meio do caminho ficava muito lento
(a KB de um 15x15 tem mais de 25 mil sentenças).

A saída é uma lista de cláusulas. Cada cláusula é um frozenset de literais
e cada literal é (nome, positivo). Ex.: ¬P_1_2 vira ("P_1_2", False).
"""

from functools import lru_cache
from itertools import product

from sympy import And, Equivalent, Implies, Not, Or, Symbol
from sympy.logic.boolalg import Boolean, BooleanFalse, BooleanTrue

type Literal = tuple[str, bool]
type Clause = frozenset[Literal]

# nome do símbolo, True/False ou uma tupla ("not"/"and"/"or"/"implies"/"iff", ...)
type Formula = str | bool | tuple


def from_sympy(sentence: Boolean) -> Formula:
    """Passa a sentença do SymPy para o formato de tuplas."""
    if isinstance(sentence, Symbol):
        return sentence.name
    if isinstance(sentence, (BooleanTrue, BooleanFalse)):
        return bool(sentence)

    tags = {Not: "not", And: "and", Or: "or", Implies: "implies", Equivalent: "iff"}
    tag = tags.get(sentence.func)
    if tag is None:
        raise TypeError(f"conectivo não suportado na conversão para CNF: {sentence.func.__name__}")
    return (tag, *(from_sympy(arg) for arg in sentence.args))


def eliminate_implications(formula: Formula) -> Formula:
    """Passo 1: troca ⇔ e ⇒ por ¬, ∧ e ∨."""
    if not isinstance(formula, tuple):
        return formula

    tag, *args = formula
    args = [eliminate_implications(arg) for arg in args]
    if tag == "implies":
        premise, conclusion = args
        return ("or", ("not", premise), conclusion)
    if tag == "iff":
        # a ⇔ b ⇔ c: todos iguais, então a⇒b, b⇒c e c⇒a
        pairs = zip(args, args[1:] + args[:1])
        return ("and", *(("or", ("not", a), b) for a, b in pairs))
    return (tag, *args)


def move_negation_inwards(formula: Formula, negated: bool = False) -> Formula:
    """Passo 2: De Morgan até a negação ficar só em cima dos símbolos."""
    if isinstance(formula, bool):
        return formula != negated
    if isinstance(formula, str):
        return ("not", formula) if negated else formula

    tag, *args = formula
    if tag == "not":
        return move_negation_inwards(args[0], not negated)
    if tag in ("and", "or"):
        if negated:
            tag = "or" if tag == "and" else "and"
        return (tag, *(move_negation_inwards(arg, negated) for arg in args))
    raise ValueError(f"tem que tirar ⇔ e ⇒ antes de mover a negação: {tag}")


def distribute(formula: Formula) -> list[Clause]:
    """Passo 3: distribui o ∨ sobre o ∧ (a fórmula já tem que estar em NNF)."""
    if formula is True:
        return []
    if formula is False:
        return [frozenset()]
    if isinstance(formula, str):
        return [frozenset({(formula, True)})]

    tag, *args = formula
    if tag == "not":
        return [frozenset({(args[0], False)})]
    if tag == "and":
        return _unique(clause for arg in args for clause in distribute(arg))
    if tag == "or":
        # (a1 ∧ a2) ∨ (b1 ∧ b2) = (a1 ∨ b1) ∧ (a1 ∨ b2) ∧ (a2 ∨ b1) ∧ (a2 ∨ b2)
        parts = [distribute(arg) for arg in args]
        return _unique(frozenset().union(*combo) for combo in product(*parts))
    raise ValueError(f"fórmula fora da NNF: {tag}")


def _unique(clauses) -> list[Clause]:
    seen: dict[Clause, None] = {}
    for clause in clauses:
        if not is_tautology(clause):
            seen.setdefault(clause, None)
    return list(seen)


def is_tautology(clause: Clause) -> bool:
    """Cláusula com A e ¬A é sempre verdadeira, então pode ser jogada fora."""
    return any((name, not positive) in clause for name, positive in clause)


@lru_cache(maxsize=200_000)
def _cached_cnf(sentence: Boolean) -> tuple[Clause, ...]:
    formula = from_sympy(sentence)
    return tuple(distribute(move_negation_inwards(eliminate_implications(formula))))


def to_cnf(sentence: Boolean) -> list[Clause]:
    """Converte a sentença em lista de cláusulas.

    Fica em cache porque os axiomas são os mesmos em toda consulta.
    """
    return list(_cached_cnf(sentence))
