import asyncio

from textual.widgets import Label

from src.gui import view


def test_navega_da_configuracao_ao_resultado_e_volta():
    async def navigate():
        app = view.WumpusApp()
        async with app.run_test(size=(40, 14)) as pilot:
            assert str(app.screen.query_one(".stage-title", Label).content) == "Configuração"

            await pilot.press("enter")
            assert str(app.screen.query_one(".stage-title", Label).content) == "Jogo"

            await pilot.click("#finish-game")
            assert str(app.screen.query_one(".stage-title", Label).content) == "Resultado"

            await pilot.click("#new-game")
            assert str(app.screen.query_one(".stage-title", Label).content) == "Configuração"

    asyncio.run(navigate())
