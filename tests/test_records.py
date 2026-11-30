"""Testes opcionais do registro de partidas (tarefa 1.9).

Não são obrigatórios para o merge. Cobrem o que o records.py garante:
ida e volta, detecção de adulteração e recusa de sobrescrita.
"""

import json

import pytest

from src.core.config import WorldConfig
from src.core.generator import generate_layout
from src.core.records import RecordMismatchError, load_record, save_record


@pytest.mark.parametrize("size, seed, pit_count", [
    (4, 7, None),
    (10, 123, 15),
    (15, 999, None),
])
def test_ida_e_volta_preserva_config_e_layout(tmp_path, size, seed, pit_count):
    config = WorldConfig(size=size, seed=seed, pit_count=pit_count, wumpus_move_every=2)
    layout = generate_layout(config)
    path = tmp_path / "run.json"

    save_record(path, config, layout)
    loaded_config, loaded_layout = load_record(path)

    assert loaded_config == config
    assert loaded_layout == layout


def test_layout_adulterado_e_detectado(tmp_path):
    config = WorldConfig(size=4, seed=7)
    path = tmp_path / "run.json"
    save_record(path, config, generate_layout(config))

    record = json.loads(path.read_text(encoding="utf-8"))
    record["layout"]["gold"] = [0, 0]  # ouro no início: dado falso
    path.write_text(json.dumps(record), encoding="utf-8")

    with pytest.raises(RecordMismatchError):
        load_record(path)


def test_nao_sobrescreve_registro_existente(tmp_path):
    config = WorldConfig(size=4, seed=7)
    layout = generate_layout(config)
    path = tmp_path / "run.json"
    save_record(path, config, layout)
    original = path.read_text(encoding="utf-8")

    other = WorldConfig(size=5, seed=8)
    with pytest.raises(FileExistsError):
        save_record(path, other, generate_layout(other))

    assert path.read_text(encoding="utf-8") == original
