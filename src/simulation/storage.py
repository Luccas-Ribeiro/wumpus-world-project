"""Salva e carrega benchmarks em data/benchmarks/ (tarefa 7.A.6).

Cada benchmark vira uma pasta com o horário em que foi salvo:

    data/benchmarks/2026-12-04_15-30-00/
        config.json     BenchmarkConfig (dá pra rodar de novo igualzinho)
        episodes.csv    uma linha por episódio
        summary.json    o resumo por agente (stats.py)
"""

import csv
import json
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path

from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig
from src.simulation.metrics import EpisodeResult
from src.simulation.stats import summarize

DEFAULT_ROOT = Path("data") / "benchmarks"
FORMAT_VERSION = 1


@dataclass(frozen=True)
class BenchmarkMetadata:
    """Metadados leves de um benchmark salvo (para listar no histórico sem ler o CSV)."""

    folder: Path
    name: str
    config: BenchmarkConfig


def config_to_dict(config: BenchmarkConfig) -> dict[str, object]:
    data = asdict(config)
    data["format_version"] = FORMAT_VERSION
    return data


def config_from_dict(data: dict) -> BenchmarkConfig:
    data = dict(data)
    version = data.pop("format_version", None)
    if version != FORMAT_VERSION:
        raise ValueError(f"versão de benchmark não suportada: {version}")
    data["agents"] = tuple(
        AgentSpec(
            agent["agent"],
            agent["engine"],
            tuple((name, value) for name, value in agent.get("options", ())),
        )
        for agent in data["agents"]
    )
    if data["seeds"] is not None:
        data["seeds"] = tuple(data["seeds"])
    return BenchmarkConfig(**data)


def _new_folder(root: Path, now: datetime) -> Path:
    base = now.strftime("%Y-%m-%d_%H-%M-%S")
    folder = root / base
    suffix = 1
    while folder.exists():  # dois benchmarks no mesmo segundo
        suffix += 1
        folder = root / f"{base}_{suffix}"
    folder.mkdir(parents=True)
    return folder


def save_benchmark(
    config: BenchmarkConfig,
    results: list[EpisodeResult],
    root: Path = DEFAULT_ROOT,
    now: datetime | None = None,
) -> Path:
    """Grava config, episódios e resumo. Devolve a pasta criada."""
    folder = _new_folder(root, now or datetime.now())

    (folder / "config.json").write_text(
        json.dumps(config_to_dict(config), indent=2, ensure_ascii=False), encoding="utf-8"
    )

    with (folder / "episodes.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=[field.name for field in fields(EpisodeResult)])
        writer.writeheader()
        writer.writerows(result.to_row() for result in results)

    summary = [item.to_dict() for item in summarize(results)]
    (folder / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return folder


def load_benchmark(folder: Path) -> tuple[BenchmarkConfig, list[EpisodeResult]]:
    """Lê de volta a config e os episódios de um benchmark salvo."""
    config = config_from_dict(json.loads((folder / "config.json").read_text(encoding="utf-8")))
    with (folder / "episodes.csv").open(encoding="utf-8", newline="") as file:
        results = [EpisodeResult.from_row(row) for row in csv.DictReader(file)]
    return config, results


def load_benchmark_metadata(folder: Path) -> BenchmarkMetadata:
    """Lê apenas config.json de um benchmark salvo."""
    config = config_from_dict(json.loads((folder / "config.json").read_text(encoding="utf-8")))
    return BenchmarkMetadata(folder=folder, name=folder.name, config=config)


def list_benchmarks(root: Path = DEFAULT_ROOT) -> list[Path]:
    """Benchmarks salvos, do mais novo pro mais velho (pra tela de histórico, 7.B.5)."""
    if not root.exists():
        return []
    folders = [path for path in root.iterdir() if (path / "config.json").exists()]
    return sorted(folders, key=lambda path: path.name, reverse=True)
