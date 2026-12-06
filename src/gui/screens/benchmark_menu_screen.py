"""Menu de Benchmarks: seleção entre Benchmark Geral, Embate (1v1) e Histórico."""

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Label, Static

from src.gui.state import BenchmarkMode, BenchmarkViewData
from src.simulation.storage import (
    DEFAULT_ROOT,
    list_benchmarks,
    load_benchmark,
    load_benchmark_metadata,
)


class BenchmarkMenuScreen(Screen[None]):
    """Tela intermediária para escolher o modo de benchmark ou reabrir o histórico."""

    DEFAULT_CSS = """
    BenchmarkMenuScreen {
        align: center middle;
    }

    #benchmark-menu-scroll {
        width: 92;
        max-width: 96%;
        height: auto;
        max-height: 92%;
        padding: 1 2;
        border: round $primary;
        background: $surface;
    }

    .stage-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }

    .menu-subtitle {
        width: 100%;
        text-align: center;
        color: $text-muted;
        margin-bottom: 1;
    }

    .mode-buttons {
        width: 100%;
        height: auto;
        align: center middle;
        margin-bottom: 1;
    }

    .mode-buttons Button {
        width: 28;
        margin: 0 1;
    }

    .section-title {
        width: 100%;
        text-style: bold;
        color: $accent;
        margin-top: 1;
        margin-bottom: 1;
    }

    #history-table {
        height: auto;
        max-height: 12;
        margin-bottom: 1;
    }

    #history-empty {
        color: $text-muted;
        margin-bottom: 1;
    }

    #menu-error {
        color: $error;
        text-style: bold;
        height: auto;
    }

    .actions-row {
        width: 100%;
        height: auto;
        align: center middle;
        margin-top: 1;
    }

    .actions-row Button {
        margin: 0 1;
    }
    """

    def __init__(self, history_root: Path | None = None) -> None:
        super().__init__()
        self._history_root = history_root
        self._history_folders: list[Path] = []

    def _resolved_root(self) -> Path:
        return self._history_root if self._history_root is not None else DEFAULT_ROOT

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id="benchmark-menu-scroll"):
            yield Label("Benchmarks", classes="stage-title")
            yield Static(
                "Escolha entre comparar todos os motores ou fazer um embate direto (1v1).",
                classes="menu-subtitle",
            )

            with Horizontal(classes="mode-buttons"):
                yield Button(
                    "Benchmark Geral",
                    id="open-general-benchmark",
                    variant="primary",
                )
                yield Button(
                    "Embate (1v1)",
                    id="open-duel-benchmark",
                    variant="success",
                )

            yield Label("Histórico de Benchmarks Salvos", classes="section-title")
            yield DataTable(id="history-table", cursor_type="row")
            yield Static(
                "Nenhum benchmark salvo encontrado em data/benchmarks/.",
                id="history-empty",
            )
            yield Label("", id="menu-error")

            with Horizontal(classes="actions-row"):
                yield Button(
                    "Abrir selecionado",
                    id="open-history-item",
                    variant="default",
                )
                yield Button("Voltar", id="back-home", variant="default")
        yield Footer()

    def on_mount(self) -> None:
        self._populate_history()
        self.query_one("#open-general-benchmark", Button).focus()

    def _populate_history(self) -> None:
        table = self.query_one("#history-table", DataTable)
        empty_label = self.query_one("#history-empty", Static)
        open_btn = self.query_one("#open-history-item", Button)

        table.clear(columns=True)
        table.add_columns("Data / Pasta", "Modo", "Grade", "Episódios", "Modelos")
        self._history_folders = []

        for folder in list_benchmarks(self._resolved_root()):
            try:
                meta = load_benchmark_metadata(folder)
            except (ValueError, KeyError, OSError):
                continue
            cfg = meta.config
            mode_label = "Embate (1v1)" if len(cfg.agents) == 2 else "Geral"
            agents_preview = ", ".join(spec.label for spec in cfg.agents)
            if len(agents_preview) > 42:
                agents_preview = agents_preview[:39] + "..."
            table.add_row(
                meta.name,
                mode_label,
                f"{cfg.size}x{cfg.size}",
                str(cfg.episodes),
                agents_preview,
                key=str(folder),
            )
            self._history_folders.append(folder)

        has_items = bool(self._history_folders)
        table.display = has_items
        empty_label.display = not has_items
        open_btn.disabled = not has_items

    def _open_selected_history(self) -> None:
        if not self._history_folders:
            return
        table = self.query_one("#history-table", DataTable)
        row_index = table.cursor_row
        if row_index < 0 or row_index >= len(self._history_folders):
            return
        folder = self._history_folders[row_index]
        try:
            config, results = load_benchmark(folder)
        except (ValueError, KeyError, OSError) as exc:
            self.query_one("#menu-error", Label).update(
                f"Não foi possível abrir o benchmark: {exc}"
            )
            return

        if not results:
            self.query_one("#menu-error", Label).update(
                "O benchmark selecionado não contém episódios."
            )
            return

        mode = BenchmarkMode.DUEL if len(config.agents) == 2 else BenchmarkMode.GENERAL
        self.app.show_benchmark_results(  # type: ignore[attr-defined]
            BenchmarkViewData(
                config=config,
                results=tuple(results),
                mode=mode,
                saved_path=folder,
            )
        )

    def on_data_table_row_selected(self, _event: DataTable.RowSelected) -> None:
        self._open_selected_history()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "open-general-benchmark":
            self.app.open_general_benchmark()  # type: ignore[attr-defined]
        elif event.button.id == "open-duel-benchmark":
            self.app.open_duel_benchmark()  # type: ignore[attr-defined]
        elif event.button.id == "open-history-item":
            self._open_selected_history()
        elif event.button.id == "back-home":
            self.app.open_home()  # type: ignore[attr-defined]
