"""Testes do widget da grade, coordenadas, modo claro e heatmap dinâmico (Task 2.3)."""

import asyncio

from textual.app import App, ComposeResult

from src.core.config import WorldConfig
from src.core.environment import WumpusEnvironment
from src.core.generator import START
from src.core.models import Position
from src.gui.widgets.world_grid import (
    UNEXPLORED_PRIOR_COLOR,
    CellWidget,
    WorldGridWidget,
    risk_to_color,
)


class _GridHarnessApp(App[None]):
    def __init__(self, size: int = 4) -> None:
        super().__init__()
        self._grid_size = size

    def compose(self) -> ComposeResult:
        yield WorldGridWidget(self._grid_size, id="grid")


def test_risk_to_color_interpolacao_e_clamp():
    low = risk_to_color(0.0)
    low_mid = risk_to_color(0.25)
    mid = risk_to_color(0.5)
    high_mid = risk_to_color(0.75)
    high = risk_to_color(1.0)

    assert low == "#1b4332"
    assert low_mid == "#4a6b22"
    assert mid == "#7f6000"
    assert high_mid == "#9e4214"
    assert high == "#8b1e1e"
    assert len({low, low_mid, mid, high_mid, high}) == 5
    assert risk_to_color(-0.5) == low
    assert risk_to_color(1.8) == high


def test_grade_posiciona_origem_no_canto_inferior_esquerdo():
    async def run():
        app = _GridHarnessApp(size=4)
        async with app.run_test(size=(60, 24)):
            grid = app.query_one("#grid", WorldGridWidget)
            cells = list(grid.query(CellWidget))

            assert len(cells) == 16
            assert grid.region.width == 4 * 7 + 2
            assert grid.region.height == 4 * 4 + 2
            assert cells[0].region.width == 7
            assert cells[0].region.height == 4
            assert cells[0].position == Position(0, 3)   # topo esquerdo
            assert cells[3].position == Position(3, 3)   # topo direito
            assert cells[12].position == Position(0, 0)  # canto inferior esquerdo (START)
            assert cells[15].position == Position(3, 0)  # canto inferior direito

    asyncio.run(run())


def test_cor_de_fundo_dinamica_e_heatmap():
    async def run():
        app = _GridHarnessApp(size=4)
        async with app.run_test(size=(60, 24)):
            grid = app.query_one("#grid", WorldGridWidget)
            p1 = Position(1, 2)
            p2 = Position(2, 2)

            grid.set_cell_background(p1, "#123456")
            assert grid.cell_at(p1).custom_background == "#123456"
            assert grid.cell_at(p1).styles.background.hex == "#123456"

            grid.apply_heatmap({p1: 0.0, p2: 1.0})
            assert grid.cell_at(p1).custom_background == risk_to_color(0.0)
            assert grid.cell_at(p2).custom_background == risk_to_color(1.0)
            assert grid.cell_at(Position(0, 0)).custom_background is None

            grid.apply_heatmap(None)
            assert grid.cell_at(p1).custom_background is None
            assert grid.cell_at(p2).custom_background is None

    asyncio.run(run())


def test_modo_claro_revela_elementos_sem_marcar_como_visitadas():
    async def run():
        config = WorldConfig(size=4, seed=42, pit_count=3)
        env = WumpusEnvironment()
        env.reset(config)
        layout = env.layout()
        pit_pos = next(iter(layout.pits))

        app = _GridHarnessApp(size=4)
        async with app.run_test(size=(60, 24)):
            grid = app.query_one("#grid", WorldGridWidget)

            # Modo escuro: poço não visitado permanece oculto.
            grid.refresh_from_env(env, {START}, {START: set(env.percepts())}, light_mode=False)
            assert grid.cell_at(pit_pos).state.visited is False
            assert grid.cell_at(pit_pos).state.has_pit is False

            # Modo claro: poço e ouro aparecem, mas continuam não visitados.
            grid.refresh_from_env(env, {START}, {START: set(env.percepts())}, light_mode=True)
            assert grid.cell_at(pit_pos).state.visited is False
            assert grid.cell_at(pit_pos).state.has_pit is True
            assert grid.cell_at(layout.gold).state.has_gold is True

    asyncio.run(run())


def test_modo_escuro_nao_revela_wumpus_em_celula_ja_visitada():
    async def run():
        config = WorldConfig(size=4, seed=42, pit_count=0)
        env = WumpusEnvironment()
        env.reset(config)
        wumpus_pos = env.wumpus_position()
        assert wumpus_pos is not None and wumpus_pos != START

        app = _GridHarnessApp(size=4)
        async with app.run_test(size=(60, 24)):
            grid = app.query_one("#grid", WorldGridWidget)

            # Mesmo se a célula atual do Wumpus já tiver sido visitada antes,
            # no modo escuro ele não deve aparecer enquanto o agente está em START.
            grid.refresh_from_env(env, {START, wumpus_pos}, {}, light_mode=False)
            assert grid.cell_at(wumpus_pos).state.visited is True
            assert grid.cell_at(wumpus_pos).state.has_wumpus is False

            # No modo claro, o Wumpus aparece normalmente.
            grid.refresh_from_env(env, {START, wumpus_pos}, {}, light_mode=True)
            assert grid.cell_at(wumpus_pos).state.has_wumpus is True

    asyncio.run(run())


def test_celulas_mostram_probabilidade_e_fundo_escuro_para_prior():
    async def run():
        config = WorldConfig(size=4, seed=42, pit_count=3)
        env = WumpusEnvironment()
        env.reset(config)
        prior = 0.2
        frontier_cell = Position(1, 0)
        unexplored_cell = Position(3, 3)
        pit_risks = {
            START: 0.0,
            frontier_cell: 0.31,
            unexplored_cell: prior,
        }
        heatmap_colors = {pos: risk_to_color(risk) for pos, risk in pit_risks.items()}

        app = _GridHarnessApp(size=4)
        async with app.run_test(size=(60, 24)):
            grid = app.query_one("#grid", WorldGridWidget)
            grid.refresh_from_env(
                env,
                {START},
                {START: set(env.percepts())},
                light_mode=False,
                heatmap_colors=heatmap_colors,
                pit_risks=pit_risks,
                pit_prior=prior,
            )

            # Não visitada ainda no prior: fundo escuro neutro e texto "20%".
            unexplored = grid.cell_at(unexplored_cell)
            assert unexplored.state.pit_is_prior is True
            assert unexplored.custom_background == UNEXPLORED_PRIOR_COLOR
            assert "20%" in str(unexplored.content)

            # Não visitada inferida (diferente do prior): cor do heatmap e texto "31%".
            frontier = grid.cell_at(frontier_cell)
            assert frontier.state.pit_is_prior is False
            assert frontier.custom_background == risk_to_color(0.31)
            assert "31%" in str(frontier.content)

            # Visitada (START): cor de 0% e sem poluir o texto com "%".
            start_cell = grid.cell_at(START)
            assert start_cell.custom_background == risk_to_color(0.0)
            assert "%" not in str(start_cell.content)

    asyncio.run(run())


def test_fronteira_com_prior_e_modo_claro_mantem_probabilidade_visivel():
    async def run():
        config = WorldConfig(size=4, seed=42, pit_count=3)
        env = WumpusEnvironment()
        env.reset(config)
        prior = 0.2
        frontier_prior = Position(1, 0)
        distant_prior = Position(3, 3)
        pit_risks = {
            START: 0.0,
            frontier_prior: prior,
            distant_prior: prior,
        }
        heatmap_colors = {pos: risk_to_color(risk) for pos, risk in pit_risks.items()}

        app = _GridHarnessApp(size=4)
        async with app.run_test(size=(60, 24)):
            grid = app.query_one("#grid", WorldGridWidget)
            grid.refresh_from_env(
                env,
                {START},
                {START: set(env.percepts())},
                light_mode=True,
                heatmap_colors=heatmap_colors,
                pit_risks=pit_risks,
                pit_prior=prior,
            )

            # Fronteira mesmo com P == prior usa cor real do heatmap e exibe "%".
            fp = grid.cell_at(frontier_prior)
            assert fp.state.pit_is_prior is False
            assert fp.custom_background == risk_to_color(prior)
            assert "20%" in str(fp.content)

            # Célula distante ainda fica no fundo escuro neutro, mas continua exibindo "%".
            dp = grid.cell_at(distant_prior)
            assert dp.state.pit_is_prior is True
            assert dp.custom_background == UNEXPLORED_PRIOR_COLOR
            assert "20%" in str(dp.content)

    asyncio.run(run())
