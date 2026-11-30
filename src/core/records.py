"""Registro das partidas em JSON (tarefa 1.9).

Guarda a configuração e o layout gerado. Na leitura, o layout é gerado de
novo a partir da seed e comparado com o salvo: se não bater, o gerador ou
os padrões mudaram, e a partida não é reproduzida em silêncio.
"""

import json
from dataclasses import asdict
from pathlib import Path

from src.core.config import WorldConfig
from src.core.generator import WorldLayout, generate_layout
from src.core.models import Position

FORMAT_VERSION = 1


class RecordMismatchError(Exception):
    """O layout gerado agora não é igual ao salvo no registro."""


def _pos_to_list(p: Position) -> list[int]:
    return [p.x, p.y]


def _pos_from_list(data: list[int]) -> Position:
    return Position(int(data[0]), int(data[1]))


def save_record(path: Path, config: WorldConfig, layout: WorldLayout) -> None:
    """Grava a config e o layout em um arquivo JSON."""
    record = {
        "format_version": FORMAT_VERSION,
        "config": asdict(config),
        "layout": {
            "size": layout.size,
            "pits": sorted(_pos_to_list(p) for p in layout.pits),
            "wumpus": _pos_to_list(layout.wumpus),
            "gold": _pos_to_list(layout.gold),
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)


    with path.open("x", encoding="utf-8") as f:
        f.write(json.dumps(record, indent=2))


def load_record(path: Path) -> tuple[WorldConfig, WorldLayout]:
    """Lê o registro, gera o mundo a partir da config e confere com o salvo.

    Devolve o layout gerado. Lança RecordMismatchError se for diferente.
    """
    record = json.loads(path.read_text(encoding="utf-8"))

    if record.get("format_version") != FORMAT_VERSION:
        raise ValueError(f"versão de registro não suportada: {record.get('format_version')}")

    config = WorldConfig(**record["config"])
    generated = generate_layout(config)

    saved = record["layout"]
    expected = WorldLayout(
        size=saved["size"],
        pits=frozenset(_pos_from_list(p) for p in saved["pits"]),
        wumpus=_pos_from_list(saved["wumpus"]),
        gold=_pos_from_list(saved["gold"]),
    )

    if generated != expected:
        raise RecordMismatchError(
            "o layout gerado agora é diferente do salvo no registro; "
            "o gerador ou os padrões de WorldConfig mudaram"
        )

    return config, generated
