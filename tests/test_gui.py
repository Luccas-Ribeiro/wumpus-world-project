"""Testes das telas, controles do modo humano, RichLog, seed e modo claro (Etapa 1)."""

import asyncio

from textual.widgets import Button, Input, Label, RichLog, Select

from src.core.config import WorldConfig
from src.core.environment import Outcome
from src.core.models import Action, Direction, Position
from src.gui import view
from src.gui.screens.config_screen import ConfigurationScreen
from src.gui.screens.game_screen import GameScreen, turn_actions
from src.gui.screens.result_screen import ResultScreen
from src.gui.state import GameSessionConfig, PitMode


def test_turn_actions_calcula_menor_caminho():
    assert turn_actions(Direction.NORTH, Direction.NORTH) == []
    assert turn_actions(Direction.NORTH, Direction.EAST) == [Action.TURN_RIGHT]
    assert turn_actions(Direction.NORTH, Direction.WEST) == [Action.TURN_LEFT]
    assert turn_actions(Direction.NORTH, Direction.SOUTH) == [
        Action.TURN_RIGHT,
        Action.TURN_RIGHT,
    ]
    assert turn_actions(Direction.WEST, Direction.NORTH) == [Action.TURN_RIGHT]


def test_navega_da_configuracao_ao_resultado_e_volta():
    async def navigate():
        app = view.WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            assert isinstance(app.screen, view.HomeScreen)
            await pilot.click("#open-normal")
            assert isinstance(app.screen, ConfigurationScreen)
            assert str(app.screen.query_one(".stage-title", Label).content) == "Configuração"

            await pilot.press("enter")
            assert isinstance(app.screen, GameScreen)
            assert str(app.screen.query_one(".stage-title", Label).content) == "Jogo"

            await pilot.click("#finish-game")
            assert isinstance(app.screen, ResultScreen)
            assert str(app.screen.query_one(".stage-title", Label).content) == "Resultado"

            await pilot.click("#new-game")
            assert isinstance(app.screen, ConfigurationScreen)
            assert str(app.screen.query_one(".stage-title", Label).content) == "Configuração"

    asyncio.run(navigate())


def test_configuracao_valida_campos_e_aplica_seed_e_pocos_fixos():
    async def run():
        app = view.WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            await pilot.click("#open-normal")
            # Tamanho inválido deve exibir erro e manter na configuração.
            app.screen.query_one("#size-input", Input).value = "2"
            await pilot.click("#start-game")
            await pilot.pause(0.25)
            assert isinstance(app.screen, ConfigurationScreen)
            assert "size" in str(app.screen.query_one("#config-error", Label).content)

            # Configuração válida com quantidade fixa de poços e seed explícita.
            app.screen.query_one("#size-input", Input).value = "5"
            app.screen.query_one("#pit-value-input", Input).value = "0,2"
            app.screen.query_one("#pit-mode-select", Select).value = PitMode.COUNT.value
            await pilot.pause()
            assert app.screen.query_one("#pit-value-input", Input).value == "3"
            app.screen.query_one("#pit-value-input", Input).value = "2"
            app.screen.query_one("#seed-input", Input).value = "12345"
            await pilot.click("#start-game")
            await pilot.pause(0.25)

            assert isinstance(app.screen, GameScreen)
            world = app.screen.session.world
            assert world.size == 5
            assert world.seed == 12345
            assert world.resolved_pit_count() == 2

    asyncio.run(run())


def test_controles_humanos_wasd_setas_f_e_g_e_richlog():
    async def run():
        app = view.WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            # 0 poços e wumpus_move_every alto para testar os controles sem morte aleatória.
            session = GameSessionConfig(
                world=WorldConfig(size=4, seed=7, pit_count=0, wumpus_move_every=100),
                pit_mode=PitMode.COUNT,
            )
            app.start_game(session)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            game = app.screen
            log = game.query_one("#event-log", RichLog)
            initial_lines = len(log.lines)
            assert initial_lines >= 2  # cabeçalho da partida + percepção inicial

            # WASD vira nas direções cardeais sem mover de (0, 0).
            await pilot.press("d")
            assert game.env.direction() is Direction.EAST
            assert game.env.agent_position() == Position(0, 0)

            await pilot.press("s")
            assert game.env.direction() is Direction.SOUTH
            assert game.env.agent_position() == Position(0, 0)

            await pilot.press("a")
            assert game.env.direction() is Direction.WEST
            assert game.env.agent_position() == Position(0, 0)

            await pilot.press("w")
            assert game.env.direction() is Direction.NORTH
            assert game.env.agent_position() == Position(0, 0)

            # F dispara a flecha; tentar atirar novamente sem flecha não gasta turno nem pontos.
            assert game.env.arrows_left() == 1
            await pilot.press("f")
            assert game.env.arrows_left() == 0
            score_after_shot = game.env.score()
            turns_after_shot = game.env.turns()
            await pilot.press("f")
            assert game.env.score() == score_after_shot
            assert game.env.turns() == turns_after_shot

            # E tenta pegar ouro (executa GRAB sem erro).
            turns_before_grab = game.env.turns()
            await pilot.press("e")
            assert game.env.turns() == turns_before_grab + 1

            # Seta direita gira para Leste e anda para (1, 0) (se não houver Wumpus lá).
            if game.env.wumpus_position() != Position(1, 0):
                await pilot.press("right")
                assert game.env.agent_position() == Position(1, 0)
                assert game.env.direction() is Direction.EAST
                # Volta para (0, 0) com seta esquerda.
                await pilot.press("left")
                assert game.env.agent_position() == Position(0, 0)

            assert len(log.lines) > initial_lines

            # G na casa inicial encerra a partida mantendo a GameScreen aberta até clicar em "Ver resultado".
            await pilot.press("g")
            assert isinstance(app.screen, GameScreen)
            assert game.env.is_over() is True
            assert str(game.query_one("#finish-game", Button).label) == "Ver resultado"
            await pilot.click("#finish-game")
            assert isinstance(app.screen, ResultScreen)
            assert app.screen.result.outcome is Outcome.LEFT_WITHOUT_GOLD

    asyncio.run(run())


def test_tecla_l_alterna_modo_claro_sem_afetar_ambiente():
    async def run():
        app = view.WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=4, seed=42, pit_count=2),
                pit_mode=PitMode.COUNT,
            )
            app.start_game(session)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            game = app.screen
            assert game.light_mode is False
            turns_before = game.env.turns()
            score_before = game.env.score()

            await pilot.press("l")
            assert game.light_mode is True
            assert game.env.turns() == turns_before
            assert game.env.score() == score_before

            await pilot.press("l")
            assert game.light_mode is False
            assert game.env.turns() == turns_before

    asyncio.run(run())


def test_reproduzir_mesma_partida_pela_seed_na_tela_de_resultado():
    async def run():
        app = view.WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=4, seed=98765, pit_count=2),
                pit_mode=PitMode.COUNT,
            )
            app.start_game(session)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            original_layout = app.screen.env.layout()

            # Encerra saindo em (0, 0) com G e abre ResultScreen pelo botão "Ver resultado".
            await pilot.press("g")
            assert isinstance(app.screen, GameScreen)
            await pilot.click("#finish-game")
            assert isinstance(app.screen, ResultScreen)
            assert app.screen.result.session.world.seed == 98765

            # Clica em "Reproduzir partida".
            await pilot.click("#replay-game")
            assert isinstance(app.screen, GameScreen)
            assert app.screen.session.world.seed == 98765
            assert app.screen.env.layout() == original_layout
            assert app.screen.env.turns() == 0

    asyncio.run(run())


def test_espaco_aciona_botao_focado_na_game_screen():
    async def run():
        app = view.WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            await pilot.click("#open-normal")
            await pilot.press("enter")
            assert isinstance(app.screen, GameScreen)

            app.screen.query_one("#finish-game", Button).focus()
            await pilot.pause()
            await pilot.press("space")
            await pilot.pause()
            assert isinstance(app.screen, ResultScreen)

    asyncio.run(run())
