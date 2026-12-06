"""Testes da interface de benchmark em Textual (Fase 7.B)."""

import asyncio

from textual.containers import VerticalScroll
from textual.widgets import Button, DataTable, Input, Label, Select

from src.agents.random_agent import RandomAgent
from src.gui.app import WumpusApp
from src.gui.screens.benchmark_menu_screen import BenchmarkMenuScreen
from src.gui.screens.benchmark_results import BenchmarkResultsScreen
from src.gui.screens.benchmark_screen import (
    DuelBenchmarkScreen,
    GeneralBenchmarkScreen,
)
from src.gui.screens.config_screen import ConfigurationScreen
from src.gui.screens.home_screen import HomeScreen
from src.gui.state import BenchmarkMode
from src.gui.widgets.benchmark_charts import (
    DuelComparisonCard,
    HorizontalBarChart,
    OutcomeStackedChart,
    SignedBarChart,
)
from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig
from src.simulation.runner import run_benchmark
from src.simulation.storage import save_benchmark


def test_tela_inicial_direciona_para_iniciar_e_benchmarks(tmp_path):
    async def run():
        app = WumpusApp(benchmark_root=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            assert isinstance(app.screen, HomeScreen)
            assert str(app.screen.query_one("#open-normal", Button).label) == "Iniciar"
            assert str(app.screen.query_one("#open-benchmarks", Button).label) == "Benchmarks"

            await pilot.click("#open-normal")
            assert isinstance(app.screen, ConfigurationScreen)

            app.screen.query_one("#back-home", Button).press()
            await pilot.pause(0.25)
            assert isinstance(app.screen, HomeScreen)

            await pilot.click("#open-benchmarks")
            assert isinstance(app.screen, BenchmarkMenuScreen)

            await pilot.click("#open-general-benchmark")
            assert isinstance(app.screen, GeneralBenchmarkScreen)

            app.screen.query_one("#bench-back", Button).press()
            await pilot.pause(0.25)
            assert isinstance(app.screen, BenchmarkMenuScreen)

            await pilot.click("#open-duel-benchmark")
            assert isinstance(app.screen, DuelBenchmarkScreen)

    asyncio.run(run())


def test_benchmark_geral_executa_e_exibe_layout_geral_em_vertical_scroll(tmp_path):
    async def run():
        app = WumpusApp(benchmark_root=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.click("#open-benchmarks")
            await pilot.click("#open-general-benchmark")
            assert isinstance(app.screen, GeneralBenchmarkScreen)

            app.screen.query_one("#bench-size", Input).value = "4"
            app.screen.query_one("#bench-episodes", Input).value = "1"
            app.screen.query_one("#bench-max-steps", Input).value = "60"
            app.screen.query_one("#bench-time-limit", Input).value = "1.0"
            app.screen.query_one("#bench-run", Button).press()

            for _ in range(150):
                await pilot.pause(0.1)
                if isinstance(app.screen, BenchmarkResultsScreen):
                    break
            await pilot.pause()

            assert isinstance(app.screen, BenchmarkResultsScreen)
            assert app.screen.data.mode is BenchmarkMode.GENERAL
            assert app.screen.data.saved_path is not None
            assert app.screen.data.saved_path.exists()

            # Layout estritamente do modo Geral dentro de VerticalScroll
            assert app.screen.query_one("#results-scroll", VerticalScroll) is not None
            assert app.screen.query_one("#general-main-table", DataTable).row_count == 6
            assert app.screen.query_one("#general-solvability-table", DataTable).row_count == 6
            assert app.screen.query_one("#general-tactical-table", DataTable).row_count == 6
            assert len(app.screen.query(HorizontalBarChart)) >= 2
            assert len(app.screen.query(OutcomeStackedChart)) == 1
            assert len(app.screen.query(SignedBarChart)) == 1
            assert len(app.screen.query(DuelComparisonCard)) == 0

    asyncio.run(run())


def test_embate_1v1_valida_modelos_iguais_e_exibe_layout_duelo(tmp_path):
    async def run():
        app = WumpusApp(benchmark_root=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.click("#open-benchmarks")
            await pilot.click("#open-duel-benchmark")
            assert isinstance(app.screen, DuelBenchmarkScreen)

            # Modelos idênticos devem mostrar erro e não executar
            app.screen.query_one("#duel-a-agent", Select).value = RandomAgent.name
            app.screen.query_one("#duel-b-agent", Select).value = RandomAgent.name
            await pilot.pause()
            app.screen.query_one("#bench-run", Button).press()
            await pilot.pause(0.25)
            assert isinstance(app.screen, DuelBenchmarkScreen)
            assert "diferentes" in str(app.screen.query_one("#benchmark-error", Label).content)

            # Configura Embate válido: Lógico (DPLL) vs Aleatório
            app.screen.query_one("#duel-a-agent", Select).value = "Agente Lógico"
            await pilot.pause()
            app.screen.query_one("#duel-a-logical-engine", Select).value = "dpll"
            app.screen.query_one("#bench-size", Input).value = "4"
            app.screen.query_one("#bench-episodes", Input).value = "3"
            app.screen.query_one("#bench-max-steps", Input).value = "100"
            app.screen.query_one("#bench-run", Button).press()

            for _ in range(80):
                await pilot.pause(0.1)
                if isinstance(app.screen, BenchmarkResultsScreen):
                    break
            await pilot.pause()

            assert isinstance(app.screen, BenchmarkResultsScreen)
            assert app.screen.data.mode is BenchmarkMode.DUEL
            assert app.screen.query_one("#results-scroll", VerticalScroll) is not None
            assert len(app.screen.query(DuelComparisonCard)) == 1
            assert app.screen.query_one("#duel-metrics-table", DataTable).row_count > 10
            assert len(app.screen.query("#general-main-table")) == 0

    asyncio.run(run())


def test_historico_reabre_benchmark_salvo_no_modo_correto(tmp_path):
    cfg = BenchmarkConfig(
        size=4,
        episodes=2,
        agents=(
            AgentSpec("Agente Aleatório"),
            AgentSpec("Agente Lógico", "dpll", options=(("fallback", "conservative"),)),
        ),
        max_steps=80,
    )
    save_benchmark(cfg, run_benchmark(cfg), root=tmp_path)

    async def run():
        app = WumpusApp(benchmark_root=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.click("#open-benchmarks")
            assert isinstance(app.screen, BenchmarkMenuScreen)
            table = app.screen.query_one("#history-table", DataTable)
            assert table.row_count == 1

            app.screen.query_one("#open-history-item", Button).press()
            await pilot.pause()
            assert isinstance(app.screen, BenchmarkResultsScreen)
            assert app.screen.data.mode is BenchmarkMode.DUEL
            assert len(app.screen.query(DuelComparisonCard)) == 1

    asyncio.run(run())


def test_grafico_desfechos_usa_cores_distintas_para_todas_as_categorias():
    colors = [color for _attr, _label, color in OutcomeStackedChart.SEGMENTS]
    assert len(colors) == len(set(colors))
