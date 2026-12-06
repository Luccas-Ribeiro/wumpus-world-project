"""Tela de resultados do benchmark com rolagem vertical (VerticalScroll)."""

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Label, Static

from src.gui.state import BenchmarkMode, BenchmarkViewData
from src.gui.widgets.benchmark_charts import (
    BarItem,
    DuelComparisonCard,
    HorizontalBarChart,
    OutcomeStackedChart,
    SignedBarChart,
)
from src.simulation.metrics import EpisodeOutcome
from src.simulation.stats import AgentSummary, DuelComparison, compare_pair, summarize

OUTCOME_LABELS: dict[EpisodeOutcome, str] = {
    EpisodeOutcome.WIN: "Vitória",
    EpisodeOutcome.FELL_IN_PIT: "Poço",
    EpisodeOutcome.EATEN_BY_WUMPUS: "Wumpus",
    EpisodeOutcome.LEFT_WITHOUT_GOLD: "Saiu s/ ouro",
    EpisodeOutcome.STEP_LIMIT: "Limite passos",
    EpisodeOutcome.TIMEOUT: "Timeout",
}


def _fmt_pct(value: float | None) -> str:
    return f"{value:.1%}" if value is not None else "—"


def _fmt_float(value: float | None, digits: int = 1, suffix: str = "") -> str:
    return f"{value:.{digits}f}{suffix}" if value is not None else "—"


def _fmt_int(value: int | None) -> str:
    return str(value) if value is not None else "—"


def _fmt_ms(seconds: float | None) -> str:
    return f"{seconds * 1000:.2f} ms" if seconds is not None else "—"


def _delta_cell(
    val_a: float | None,
    val_b: float | None,
    *,
    higher_is_better: bool = True,
    as_pct_points: bool = False,
    digits: int = 1,
    suffix: str = "",
) -> Text:
    if val_a is None or val_b is None:
        return Text("—", style="dim")
    diff = val_a - val_b
    if abs(diff) < 1e-9:
        return Text("0", style="dim")
    sign = "+" if diff > 0 else ""
    if as_pct_points:
        formatted = f"{sign}{diff * 100:.1f} pp"
    else:
        formatted = f"{sign}{diff:.{digits}f}{suffix}"
    is_a_better = diff > 0 if higher_is_better else diff < 0
    style = "bold green" if is_a_better else "bold red"
    return Text(formatted, style=style)


class BenchmarkResultsScreen(Screen[None]):
    """Exibe métricas e gráficos do benchmark em VerticalScroll, adaptado ao modo."""

    DEFAULT_CSS = """
    BenchmarkResultsScreen {
        align: center top;
    }

    #results-scroll {
        width: 100%;
        height: 1fr;
        padding: 1 2;
    }

    .stage-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }

    .section-title {
        width: 100%;
        text-style: bold;
        color: $accent;
        margin-top: 1;
        margin-bottom: 1;
    }

    #context-banner {
        width: 100%;
        height: auto;
        padding: 1 2;
        margin-bottom: 1;
        border: round $primary;
        background: $surface;
    }

    .results-table {
        width: 100%;
        height: auto;
        max-height: 18;
        margin-bottom: 1;
    }

    .actions-row {
        width: 100%;
        height: auto;
        align: center middle;
        margin-bottom: 1;
    }

    .actions-row Button {
        margin: 0 1;
    }

    .empty-note {
        color: $text-muted;
        margin-bottom: 1;
    }
    """

    def __init__(self, data: BenchmarkViewData) -> None:
        super().__init__()
        self._data = data
        self._summaries: list[AgentSummary] = summarize(list(data.results))
        self._duel: DuelComparison | None = None
        if data.mode is BenchmarkMode.DUEL and len(self._summaries) >= 2:
            self._duel = compare_pair(
                list(data.results),
                self._summaries[0].agent,
                self._summaries[1].agent,
            )

    @property
    def data(self) -> BenchmarkViewData:
        return self._data

    def _context_text(self) -> str:
        cfg = self._data.config
        if cfg.pit_count is not None:
            pits_info = f"{cfg.pit_count} fixos"
        elif cfg.pit_ratio is not None:
            pits_info = f"{cfg.pit_ratio:.0%} ({cfg.world_config(0).resolved_pit_count()})"
        else:
            pits_info = f"padrão ({cfg.world_config(0).resolved_pit_count()})"
        seed_info = (
            f"{cfg.first_seed}..{cfg.first_seed + cfg.episodes - 1}"
            if cfg.seeds is None
            else f"{len(cfg.seeds)} seeds explícitas"
        )
        time_info = (
            f"{cfg.decision_time_limit}s" if cfg.decision_time_limit is not None else "sem limite"
        )
        solvable_count = self._summaries[0].solvable_episodes if self._summaries else 0
        lines = [
            f"Grade: {cfg.size}x{cfg.size}  |  Poços: {pits_info}  |  Wumpus move a cada k={cfg.wumpus_move_every}",
            f"Episódios: {cfg.episodes} ({solvable_count} solucionáveis, {cfg.episodes - solvable_count} sem caminho seguro)  |  Seeds: {seed_info}",
            f"Limites: {cfg.max_steps} passos/ep  |  {time_info}/decisão  |  Modelos: {len(cfg.agents)}",
        ]
        if self._data.saved_path is not None:
            lines.append(f"Salvo em: {self._data.saved_path}")
        return "\n".join(lines)

    def compose(self) -> ComposeResult:
        is_duel = self._data.mode is BenchmarkMode.DUEL and self._duel is not None
        title = (
            "Resultados — Embate (1v1)" if is_duel else "Resultados — Benchmark Geral"
        )

        yield Header()
        with VerticalScroll(id="results-scroll"):
            yield Label(title, classes="stage-title")
            with Horizontal(classes="actions-row"):
                yield Button("Novo benchmark", id="res-new", variant="primary")
                yield Button("Menu de benchmarks", id="res-menu", variant="default")
                yield Button("Início", id="res-home", variant="default")

            yield Static(self._context_text(), id="context-banner")

            if is_duel and self._duel is not None:
                yield from self._compose_duel(self._duel)
            else:
                yield from self._compose_general()
        yield Footer()

    def _compose_general(self) -> ComposeResult:
        ordered_win = sorted(self._summaries, key=lambda s: (s.win_rate, s.mean_score), reverse=True)
        ordered_score = sorted(self._summaries, key=lambda s: s.mean_score, reverse=True)
        ordered_time = sorted(self._summaries, key=lambda s: s.mean_decision_seconds)

        yield Label("1. Tabela Comparativa Principal", classes="section-title")
        yield DataTable(id="general-main-table", classes="results-table")

        yield Label("2. Gráficos Comparativos", classes="section-title")
        yield HorizontalBarChart(
            "Taxa de Vitória (%)",
            [
                BarItem(s.agent, s.win_rate, f"{s.win_rate:.1%} ({s.wins}/{s.episodes})", "green")
                for s in ordered_win
            ],
            max_value=1.0,
            id="chart-win-rate",
        )
        yield OutcomeStackedChart(
            "Distribuição de Desfechos (%)",
            ordered_win,
            id="chart-outcomes",
        )
        yield SignedBarChart(
            "Pontuação Média (eixo em 0)",
            [
                BarItem(s.agent, s.mean_score, f"{s.mean_score:.1f} ± {s.std_score:.1f}")
                for s in ordered_score
            ],
            id="chart-score",
        )
        yield HorizontalBarChart(
            "Latência Média por Decisão (ms)",
            [
                BarItem(
                    s.agent,
                    s.mean_decision_seconds * 1000.0,
                    f"{s.mean_decision_seconds * 1000:.2f} ms (pico {s.max_decision_seconds * 1000:.1f} ms)",
                    "yellow",
                )
                for s in ordered_time
            ],
            id="chart-latency",
        )

        with_inf = [s for s in self._summaries if s.mean_inferences is not None]
        if with_inf:
            ordered_inf = sorted(with_inf, key=lambda s: s.mean_inferences or 0.0)
            yield HorizontalBarChart(
                "Inferências Médias por Episódio",
                [
                    BarItem(
                        s.agent,
                        s.mean_inferences or 0.0,
                        f"{s.mean_inferences:.1f} ({_fmt_float(s.mean_inferences_per_step)}/passo)",
                        "magenta",
                    )
                    for s in ordered_inf
                ],
                id="chart-inferences",
            )

        yield Label("3. Solvabilidade (Caminho Seguro vs. Sem Caminho Seguro)", classes="section-title")
        yield DataTable(id="general-solvability-table", classes="results-table")

        yield Label("4. Eficiência Tática e Métricas do Motor", classes="section-title")
        yield DataTable(id="general-tactical-table", classes="results-table")

    def _compose_duel(self, duel: DuelComparison) -> ComposeResult:
        a = duel.summary_a
        b = duel.summary_b

        yield DuelComparisonCard(duel, id="duel-card")

        yield Label("1. Comparação Direta (Modelo A vs. Modelo B)", classes="section-title")
        yield DataTable(id="duel-metrics-table", classes="results-table")

        yield Label("2. Gráficos Comparativos (1v1)", classes="section-title")
        yield OutcomeStackedChart(
            "Distribuição de Desfechos — A vs. B",
            [a, b],
            id="duel-outcomes-chart",
        )
        yield HorizontalBarChart(
            "Taxa de Vitória por Tipo de Mundo",
            [
                BarItem(f"[A] Geral ({a.agent})", a.win_rate, _fmt_pct(a.win_rate), "green"),
                BarItem(f"[B] Geral ({b.agent})", b.win_rate, _fmt_pct(b.win_rate), "cyan"),
                BarItem(
                    "[A] Mundos solucionáveis",
                    a.solvable_win_rate or 0.0,
                    _fmt_pct(a.solvable_win_rate),
                    "green",
                ),
                BarItem(
                    "[B] Mundos solucionáveis",
                    b.solvable_win_rate or 0.0,
                    _fmt_pct(b.solvable_win_rate),
                    "cyan",
                ),
                BarItem(
                    "[A] Sem caminho seguro",
                    a.unsolvable_win_rate or 0.0,
                    _fmt_pct(a.unsolvable_win_rate),
                    "green",
                ),
                BarItem(
                    "[B] Sem caminho seguro",
                    b.unsolvable_win_rate or 0.0,
                    _fmt_pct(b.unsolvable_win_rate),
                    "cyan",
                ),
            ],
            max_value=1.0,
            id="duel-win-chart",
        )
        yield HorizontalBarChart(
            "Latência Média por Decisão (ms)",
            [
                BarItem(
                    f"[A] {a.agent}",
                    a.mean_decision_seconds * 1000.0,
                    f"{_fmt_ms(a.mean_decision_seconds)} (pico {_fmt_ms(a.max_decision_seconds)})",
                    "yellow",
                ),
                BarItem(
                    f"[B] {b.agent}",
                    b.mean_decision_seconds * 1000.0,
                    f"{_fmt_ms(b.mean_decision_seconds)} (pico {_fmt_ms(b.max_decision_seconds)})",
                    "magenta",
                ),
            ],
            id="duel-latency-chart",
        )

        yield Label("3. Seeds Notáveis (Divergências entre A e B)", classes="section-title")
        if duel.notable_seeds:
            yield DataTable(id="duel-seeds-table", classes="results-table")
        else:
            yield Static(
                "Os dois modelos tiveram exatamente o mesmo desfecho e pontuação em todas as seeds.",
                classes="empty-note",
            )

    def on_mount(self) -> None:
        if self._data.mode is BenchmarkMode.DUEL and self._duel is not None:
            self._populate_duel_tables(self._duel)
        else:
            self._populate_general_tables()
        self.query_one("#results-scroll", VerticalScroll).focus()

    def _populate_general_tables(self) -> None:
        total_cells = self._data.config.size * self._data.config.size

        main = self.query_one("#general-main-table", DataTable)
        main.add_columns(
            "Agente / Motor",
            "Vitória",
            "Pontuação (média ± dp)",
            "Mediana",
            "Sobrev.",
            "Passos",
            "Passos (vit.)",
            "Mapa %",
            "ms/decisão",
            "Pico ms",
            "Infer./ep",
        )
        for s in self._summaries:
            coverage = s.mean_cells_explored / total_cells if total_cells else 0.0
            main.add_row(
                s.agent,
                _fmt_pct(s.win_rate),
                f"{s.mean_score:.1f} ± {s.std_score:.1f}",
                f"{s.median_score:.0f}",
                _fmt_pct(s.survival_rate),
                f"{s.mean_steps:.1f}",
                _fmt_float(s.mean_win_steps),
                _fmt_pct(coverage),
                f"{s.mean_decision_seconds * 1000:.2f}",
                f"{s.max_decision_seconds * 1000:.1f}",
                _fmt_float(s.mean_inferences),
            )

        solv = self.query_one("#general-solvability-table", DataTable)
        solv.add_columns(
            "Agente / Motor",
            "Geral",
            "Com caminho seguro",
            "Sem caminho seguro",
            "Saiu s/ ouro",
            "Poço",
            "Wumpus",
            "Lim. passos",
            "Timeout",
        )
        for s in self._summaries:
            solv.add_row(
                s.agent,
                _fmt_pct(s.win_rate),
                _fmt_pct(s.solvable_win_rate),
                _fmt_pct(s.unsolvable_win_rate),
                _fmt_pct(s.left_without_gold_rate),
                _fmt_pct(s.pit_death_rate),
                _fmt_pct(s.wumpus_death_rate),
                _fmt_pct(s.step_limit_rate),
                _fmt_pct(s.timeout_rate),
            )

        tact = self.query_one("#general-tactical-table", DataTable)
        tact.add_columns(
            "Agente / Motor",
            "Uso flecha",
            "Abate Wumpus",
            "Precisão tiro",
            "Ouro s/ vit.",
            "Consultas/ep",
            "Tempo motor",
            "Lim. internos",
        )
        for s in self._summaries:
            tact.add_row(
                s.agent,
                _fmt_pct(s.arrow_usage_rate),
                _fmt_pct(s.wumpus_kill_rate),
                _fmt_pct(s.arrow_accuracy),
                _fmt_pct(s.gold_without_win_rate),
                _fmt_float(s.mean_queries),
                _fmt_ms(s.mean_engine_seconds),
                _fmt_int(s.total_limit_hits),
            )

    def _populate_duel_tables(self, duel: DuelComparison) -> None:
        a = duel.summary_a
        b = duel.summary_b
        total_cells = self._data.config.size * self._data.config.size
        cov_a = a.mean_cells_explored / total_cells if total_cells else 0.0
        cov_b = b.mean_cells_explored / total_cells if total_cells else 0.0

        table = self.query_one("#duel-metrics-table", DataTable)
        table.add_columns("Métrica", f"[A] {a.agent}", f"[B] {b.agent}", "Diferença (A - B)")

        rows: list[tuple[str, str, str, Text]] = [
            (
                "Taxa de vitória",
                _fmt_pct(a.win_rate),
                _fmt_pct(b.win_rate),
                _delta_cell(a.win_rate, b.win_rate, as_pct_points=True),
            ),
            (
                "Vitória (com caminho seguro)",
                _fmt_pct(a.solvable_win_rate),
                _fmt_pct(b.solvable_win_rate),
                _delta_cell(a.solvable_win_rate, b.solvable_win_rate, as_pct_points=True),
            ),
            (
                "Vitória (sem caminho seguro)",
                _fmt_pct(a.unsolvable_win_rate),
                _fmt_pct(b.unsolvable_win_rate),
                _delta_cell(a.unsolvable_win_rate, b.unsolvable_win_rate, as_pct_points=True),
            ),
            (
                "Sobrevivência",
                _fmt_pct(a.survival_rate),
                _fmt_pct(b.survival_rate),
                _delta_cell(a.survival_rate, b.survival_rate, as_pct_points=True),
            ),
            (
                "Pontuação média (± dp)",
                f"{a.mean_score:.1f} ± {a.std_score:.1f}",
                f"{b.mean_score:.1f} ± {b.std_score:.1f}",
                _delta_cell(a.mean_score, b.mean_score),
            ),
            (
                "Mediana (mín..máx)",
                f"{a.median_score:.0f} ({a.min_score}..{a.max_score})",
                f"{b.median_score:.0f} ({b.min_score}..{b.max_score})",
                _delta_cell(a.median_score, b.median_score, digits=0),
            ),
            (
                "Morte por poço",
                _fmt_pct(a.pit_death_rate),
                _fmt_pct(b.pit_death_rate),
                _delta_cell(a.pit_death_rate, b.pit_death_rate, higher_is_better=False, as_pct_points=True),
            ),
            (
                "Morte pelo Wumpus",
                _fmt_pct(a.wumpus_death_rate),
                _fmt_pct(b.wumpus_death_rate),
                _delta_cell(a.wumpus_death_rate, b.wumpus_death_rate, higher_is_better=False, as_pct_points=True),
            ),
            (
                "Saída sem ouro",
                _fmt_pct(a.left_without_gold_rate),
                _fmt_pct(b.left_without_gold_rate),
                _delta_cell(a.left_without_gold_rate, b.left_without_gold_rate, higher_is_better=False, as_pct_points=True),
            ),
            (
                "Passos médios",
                f"{a.mean_steps:.1f}",
                f"{b.mean_steps:.1f}",
                _delta_cell(a.mean_steps, b.mean_steps, higher_is_better=False),
            ),
            (
                "Passos nas vitórias",
                _fmt_float(a.mean_win_steps),
                _fmt_float(b.mean_win_steps),
                _delta_cell(a.mean_win_steps, b.mean_win_steps, higher_is_better=False),
            ),
            (
                "Cobertura do mapa",
                _fmt_pct(cov_a),
                _fmt_pct(cov_b),
                _delta_cell(cov_a, cov_b, as_pct_points=True),
            ),
            (
                "Uso da flecha / Abate",
                f"{_fmt_pct(a.arrow_usage_rate)} / {_fmt_pct(a.wumpus_kill_rate)}",
                f"{_fmt_pct(b.arrow_usage_rate)} / {_fmt_pct(b.wumpus_kill_rate)}",
                _delta_cell(a.wumpus_kill_rate, b.wumpus_kill_rate, as_pct_points=True),
            ),
            (
                "Precisão do tiro",
                _fmt_pct(a.arrow_accuracy),
                _fmt_pct(b.arrow_accuracy),
                _delta_cell(a.arrow_accuracy, b.arrow_accuracy, as_pct_points=True),
            ),
            (
                "Ouro sem vitória",
                _fmt_pct(a.gold_without_win_rate),
                _fmt_pct(b.gold_without_win_rate),
                _delta_cell(a.gold_without_win_rate, b.gold_without_win_rate, higher_is_better=False, as_pct_points=True),
            ),
            (
                "Tempo médio por decisão",
                _fmt_ms(a.mean_decision_seconds),
                _fmt_ms(b.mean_decision_seconds),
                _delta_cell(
                    a.mean_decision_seconds * 1000.0,
                    b.mean_decision_seconds * 1000.0,
                    higher_is_better=False,
                    digits=2,
                    suffix=" ms",
                ),
            ),
            (
                "Pico de decisão (máx)",
                _fmt_ms(a.max_decision_seconds),
                _fmt_ms(b.max_decision_seconds),
                _delta_cell(
                    a.max_decision_seconds * 1000.0,
                    b.max_decision_seconds * 1000.0,
                    higher_is_better=False,
                    digits=1,
                    suffix=" ms",
                ),
            ),
            (
                "Inferências médias / ep",
                _fmt_float(a.mean_inferences),
                _fmt_float(b.mean_inferences),
                _delta_cell(a.mean_inferences, b.mean_inferences, higher_is_better=False),
            ),
            (
                "Consultas ao motor / ep",
                _fmt_float(a.mean_queries),
                _fmt_float(b.mean_queries),
                _delta_cell(a.mean_queries, b.mean_queries, higher_is_better=False),
            ),
            (
                "Limites internos (limit_hits)",
                _fmt_int(a.total_limit_hits),
                _fmt_int(b.total_limit_hits),
                _delta_cell(
                    float(a.total_limit_hits) if a.total_limit_hits is not None else None,
                    float(b.total_limit_hits) if b.total_limit_hits is not None else None,
                    higher_is_better=False,
                    digits=0,
                ),
            ),
        ]
        for row in rows:
            table.add_row(*row)

        if duel.notable_seeds:
            seeds_table = self.query_one("#duel-seeds-table", DataTable)
            seeds_table.add_columns(
                "Seed",
                "Solucionável",
                "Desfecho A",
                "Pontos A",
                "Desfecho B",
                "Pontos B",
                "Diff (A - B)",
            )
            for item in duel.notable_seeds:
                seeds_table.add_row(
                    str(item.seed),
                    "Sim" if item.solvable else "Não",
                    OUTCOME_LABELS[item.outcome_a],
                    str(item.score_a),
                    OUTCOME_LABELS[item.outcome_b],
                    str(item.score_b),
                    _delta_cell(float(item.score_a), float(item.score_b), digits=0),
                )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "res-new":
            if self._data.mode is BenchmarkMode.DUEL:
                self.app.open_duel_benchmark(self._data.config)  # type: ignore[attr-defined]
            else:
                self.app.open_general_benchmark(self._data.config)  # type: ignore[attr-defined]
        elif event.button.id == "res-menu":
            self.app.open_benchmark_menu()  # type: ignore[attr-defined]
        elif event.button.id == "res-home":
            self.app.open_home()  # type: ignore[attr-defined]
