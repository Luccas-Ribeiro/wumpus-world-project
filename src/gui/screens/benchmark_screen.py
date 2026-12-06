"""Telas dedicadas de configuração e execução de Benchmark (Geral e Embate 1v1)."""

import math
import threading
from abc import abstractmethod
from pathlib import Path

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Input,
    Label,
    ProgressBar,
    Select,
    Static,
)

from src.agents.logical_agent import LogicalAgent
from src.agents.probabilistic_agent import (
    DEFAULT_RISK_THRESHOLD,
    ProbabilisticAgent,
)
from src.agents.random_agent import RandomAgent
from src.core.config import DEFAULT_PIT_RATIO, MAX_SIZE, MIN_SIZE
from src.gui.screens.config_screen import (
    LOGICAL_ENGINE_OPTIONS,
    LOGICAL_FALLBACK_OPTIONS,
    PIT_MODE_OPTIONS,
    PROB_ENGINE_OPTIONS,
)
from src.gui.state import (
    DEFAULT_LOGICAL_FALLBACK,
    BenchmarkMode,
    BenchmarkViewData,
    PitMode,
)
from src.inference.logical import DEFAULT_LOGICAL_ENGINE, LOGICAL_ENGINES
from src.inference.probabilistic import (
    DEFAULT_PROBABILISTIC_ENGINE,
    PROBABILISTIC_ENGINES,
)
from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig
from src.simulation.runner import run_benchmark
from src.simulation.storage import DEFAULT_ROOT, save_benchmark

BENCHMARK_AGENT_OPTIONS: list[tuple[str, str]] = [
    (LogicalAgent.name, LogicalAgent.name),
    (ProbabilisticAgent.name, ProbabilisticAgent.name),
    (RandomAgent.name, RandomAgent.name),
]


def _parse_int(raw: str, label: str, *, minimum: int | None = None) -> int:
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{label} deve ser um número inteiro.") from exc
    if minimum is not None and value < minimum:
        raise ValueError(f"{label} deve ser pelo menos {minimum}.")
    return value


def _parse_float(
    raw: str,
    label: str,
    *,
    min_value: float | None = None,
    max_value: float | None = None,
    strictly_positive: bool = False,
) -> float:
    try:
        value = float(raw.strip().replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"{label} deve ser um número decimal válido.") from exc
    if not math.isfinite(value):
        raise ValueError(f"{label} deve ser um número finito.")
    if strictly_positive and value <= 0:
        raise ValueError(f"{label} deve ser maior que zero.")
    if min_value is not None and value < min_value:
        raise ValueError(f"{label} deve ser pelo menos {min_value}.")
    if max_value is not None and value > max_value:
        raise ValueError(f"{label} deve ser no máximo {max_value}.")
    return value


class _BaseBenchmarkConfigScreen(Screen[None]):
    """Base compartilhada com parâmetros do mundo e execução assíncrona com progresso."""

    BENCHMARK_MODE: BenchmarkMode
    SCREEN_TITLE: str

    DEFAULT_CSS = """
    _BaseBenchmarkConfigScreen {
        align: center middle;
    }

    #benchmark-scroll {
        width: 90;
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

    .section-title {
        width: 100%;
        text-style: bold;
        color: $accent;
        margin-top: 1;
        margin-bottom: 1;
    }

    .field-row {
        height: auto;
        margin-bottom: 1;
    }

    .field-col {
        width: 1fr;
        height: auto;
        margin-right: 1;
    }

    .field-col-last {
        width: 1fr;
        height: auto;
    }

    .field-label {
        margin-bottom: 0;
        color: $text;
    }

    .duel-row {
        height: auto;
        margin-bottom: 1;
    }

    .duel-card {
        width: 1fr;
        height: auto;
        padding: 1;
        border: round $secondary;
        margin-right: 1;
    }

    .duel-card-last {
        width: 1fr;
        height: auto;
        padding: 1;
        border: round $secondary;
    }

    .card-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }

    .hint-text {
        color: $text-muted;
        height: auto;
        margin-bottom: 1;
    }

    #benchmark-error {
        color: $error;
        text-style: bold;
        height: auto;
    }

    #progress-box {
        height: auto;
        margin-top: 1;
        padding: 1;
        border: round $accent;
        display: none;
    }

    #progress-label {
        width: 100%;
        text-align: center;
        margin-bottom: 1;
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

    def __init__(
        self,
        initial_config: BenchmarkConfig | None = None,
        *,
        save_root: Path | None = None,
    ) -> None:
        super().__init__()
        self._initial = initial_config
        self._save_root = save_root
        self._cancel_event = threading.Event()
        self._benchmark_running = False

    def compose(self) -> ComposeResult:
        initial = self._initial
        default_size = str(initial.size) if initial else str(MIN_SIZE)
        default_k = str(initial.wumpus_move_every) if initial else "1"
        if initial is not None and initial.pit_count is not None:
            default_pit_mode = PitMode.COUNT.value
            default_pit_value = str(initial.pit_count)
        else:
            default_pit_mode = PitMode.RATIO.value
            ratio = (
                initial.pit_ratio
                if initial is not None and initial.pit_ratio is not None
                else DEFAULT_PIT_RATIO
            )
            default_pit_value = str(ratio)

        default_episodes = str(initial.episodes) if initial else "20"
        default_first_seed = str(initial.first_seed) if initial else "0"
        default_max_steps = str(initial.max_steps) if initial else "500"
        default_time_limit = (
            ""
            if initial is not None and initial.decision_time_limit is None
            else str(initial.decision_time_limit if initial else 5.0)
        )

        yield Header()
        with VerticalScroll(id="benchmark-scroll"):
            yield Label(self.SCREEN_TITLE, classes="stage-title")
            yield Label("Parâmetros do Mundo e Execução", classes="section-title")

            with Horizontal(classes="field-row"):
                with Vertical(classes="field-col"):
                    yield Label(f"Grade ({MIN_SIZE} a {MAX_SIZE}):", classes="field-label")
                    yield Input(value=default_size, id="bench-size")
                with Vertical(classes="field-col-last"):
                    yield Label("Mover Wumpus a cada k turnos:", classes="field-label")
                    yield Input(value=default_k, id="bench-wumpus-k")

            with Horizontal(classes="field-row"):
                with Vertical(classes="field-col"):
                    yield Label("Modo de poços:", classes="field-label")
                    yield Select(
                        PIT_MODE_OPTIONS,
                        value=default_pit_mode,
                        allow_blank=False,
                        id="bench-pit-mode",
                    )
                with Vertical(classes="field-col-last"):
                    pit_label = (
                        "Proporção de poços (0.0 a 1.0):"
                        if default_pit_mode == PitMode.RATIO.value
                        else "Quantidade fixa de poços:"
                    )
                    yield Label(pit_label, id="bench-pit-label", classes="field-label")
                    yield Input(value=default_pit_value, id="bench-pit-value")

            with Horizontal(classes="field-row"):
                with Vertical(classes="field-col"):
                    yield Label("Número de episódios (seeds):", classes="field-label")
                    yield Input(value=default_episodes, id="bench-episodes")
                with Vertical(classes="field-col-last"):
                    yield Label("Seed inicial (sequência a partir dela):", classes="field-label")
                    yield Input(value=default_first_seed, id="bench-first-seed")

            with Horizontal(classes="field-row"):
                with Vertical(classes="field-col"):
                    yield Label("Limite de passos por episódio:", classes="field-label")
                    yield Input(value=default_max_steps, id="bench-max-steps")
                with Vertical(classes="field-col-last"):
                    yield Label("Limite por decisão (s, vazio = sem limite):", classes="field-label")
                    yield Input(value=default_time_limit, id="bench-time-limit")

            yield from self.compose_mode_section()

            yield Checkbox("Salvar resultado em data/benchmarks/", value=True, id="bench-save")
            yield Label("", id="benchmark-error")

            with Vertical(id="progress-box"):
                yield Label("Preparando benchmark...", id="progress-label")
                yield ProgressBar(total=1, show_eta=False, id="bench-progress")

            with Horizontal(classes="actions-row"):
                yield Button("Voltar", id="bench-back", variant="default")
                yield Button("Executar benchmark", id="bench-run", variant="primary")
                yield Button("Cancelar", id="bench-cancel", variant="error", disabled=True)
        yield Footer()

    @abstractmethod
    def compose_mode_section(self) -> ComposeResult:
        """Campos específicos do modo (Geral ou Embate 1v1)."""

    @abstractmethod
    def build_agents(self) -> tuple[AgentSpec, ...]:
        """Monta os AgentSpec conforme as opções selecionadas na tela."""

    def on_mount(self) -> None:
        self.query_one("#bench-run", Button).focus()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id != "bench-pit-mode":
            return
        label = self.query_one("#bench-pit-label", Label)
        pit_input = self.query_one("#bench-pit-value", Input)
        if event.value == PitMode.COUNT.value:
            label.update("Quantidade fixa de poços:")
            pit_input.placeholder = "ex.: 3"
            if "." in pit_input.value or "," in pit_input.value:
                pit_input.value = "3"
        else:
            label.update("Proporção de poços (0.0 a 1.0):")
            pit_input.placeholder = str(DEFAULT_PIT_RATIO)
            if pit_input.value.isdigit():
                pit_input.value = str(DEFAULT_PIT_RATIO)

    def _set_error(self, message: str) -> None:
        self.query_one("#benchmark-error", Label).update(message)

    def _build_config(self) -> BenchmarkConfig:
        size = _parse_int(self.query_one("#bench-size", Input).value, "Tamanho da grade")
        wumpus_k = _parse_int(
            self.query_one("#bench-wumpus-k", Input).value,
            "Intervalo de movimento do Wumpus",
            minimum=1,
        )
        episodes = _parse_int(
            self.query_one("#bench-episodes", Input).value,
            "Número de episódios",
            minimum=1,
        )
        first_seed = _parse_int(
            self.query_one("#bench-first-seed", Input).value,
            "Seed inicial",
        )
        max_steps = _parse_int(
            self.query_one("#bench-max-steps", Input).value,
            "Limite de passos",
            minimum=1,
        )

        time_raw = self.query_one("#bench-time-limit", Input).value.strip()
        decision_time_limit: float | None = None
        if time_raw:
            decision_time_limit = _parse_float(
                time_raw,
                "Limite por decisão",
                strictly_positive=True,
            )

        pit_mode = PitMode(str(self.query_one("#bench-pit-mode", Select).value))
        pit_raw = self.query_one("#bench-pit-value", Input).value.strip()
        pit_count: int | None = None
        pit_ratio: float | None = None
        if pit_mode is PitMode.RATIO:
            pit_ratio = (
                DEFAULT_PIT_RATIO
                if not pit_raw
                else _parse_float(
                    pit_raw,
                    "Proporção de poços",
                    min_value=0.0,
                    max_value=1.0,
                )
            )
        else:
            pit_count = _parse_int(pit_raw, "Quantidade fixa de poços", minimum=0)

        agents = self.build_agents()
        return BenchmarkConfig(
            size=size,
            episodes=episodes,
            agents=agents,
            pit_count=pit_count,
            pit_ratio=pit_ratio,
            first_seed=first_seed,
            wumpus_move_every=wumpus_k,
            max_steps=max_steps,
            decision_time_limit=decision_time_limit,
        )

    def _set_running_ui(self, running: bool, total: int = 1) -> None:
        self._benchmark_running = running
        self.query_one("#bench-run", Button).disabled = running
        self.query_one("#bench-back", Button).disabled = running
        self.query_one("#bench-cancel", Button).disabled = not running
        progress_box = self.query_one("#progress-box")
        progress_box.display = running
        if running:
            bar = self.query_one("#bench-progress", ProgressBar)
            bar.update(total=total, progress=0)
            self.query_one("#progress-label", Label).update(f"0 / {total} episódios executados")

    def _update_progress(self, done: int, total: int) -> None:
        if not self.is_mounted:
            return
        self.query_one("#bench-progress", ProgressBar).update(total=total, progress=done)
        self.query_one("#progress-label", Label).update(f"{done} / {total} episódios executados")

    def _finish_run(
        self,
        config: BenchmarkConfig,
        results: list,
        saved_path: Path | None,
        cancelled: bool,
        error: str | None = None,
    ) -> None:
        if not self.is_mounted:
            return
        self._set_running_ui(False)
        if error is not None:
            self._set_error(f"Erro ao executar benchmark: {error}")
            return
        if cancelled:
            self._set_error("Execução cancelada pelo usuário.")
            return
        self.app.show_benchmark_results(  # type: ignore[attr-defined]
            BenchmarkViewData(
                config=config,
                results=tuple(results),
                mode=self.BENCHMARK_MODE,
                saved_path=saved_path,
            )
        )

    @work(thread=True, exclusive=True)
    def _run_worker(self, config: BenchmarkConfig, should_save: bool) -> None:
        total = config.episodes * len(config.agents)
        try:
            results = run_benchmark(
                config,
                on_progress=lambda done, tot: self.app.call_from_thread(
                    self._update_progress, done, tot
                ),
                is_cancelled=self._cancel_event.is_set,
            )
            cancelled = self._cancel_event.is_set() or len(results) < total
            saved_path: Path | None = None
            if not cancelled and should_save:
                root = self._save_root if self._save_root is not None else DEFAULT_ROOT
                saved_path = save_benchmark(config, results, root=root)
            self.app.call_from_thread(
                self._finish_run, config, results, saved_path, cancelled, None
            )
        except Exception as exc:  # pragma: no cover - proteção contra erro inesperado
            self.app.call_from_thread(self._finish_run, config, [], None, False, str(exc))

    def _try_run(self) -> None:
        if self._benchmark_running:
            return
        try:
            config = self._build_config()
        except ValueError as exc:
            self._set_error(str(exc))
            return

        self._set_error("")
        self._cancel_event.clear()
        total = config.episodes * len(config.agents)
        self._set_running_ui(True, total=total)
        should_save = self.query_one("#bench-save", Checkbox).value
        self._run_worker(config, should_save)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "bench-run":
            self._try_run()
        elif event.button.id == "bench-cancel":
            self._cancel_event.set()
            self.query_one("#progress-label", Label).update("Cancelando após o episódio atual...")
        elif event.button.id == "bench-back":
            if not self._benchmark_running:
                self.app.open_benchmark_menu()  # type: ignore[attr-defined]


class GeneralBenchmarkScreen(_BaseBenchmarkConfigScreen):
    """Tela de configuração do Benchmark Geral (compara todos os motores)."""

    BENCHMARK_MODE = BenchmarkMode.GENERAL
    SCREEN_TITLE = "Benchmark Geral — Todos os Motores"

    def compose_mode_section(self) -> ComposeResult:
        default_fallback = DEFAULT_LOGICAL_FALLBACK
        default_risk = str(DEFAULT_RISK_THRESHOLD)
        include_random = True

        if self._initial is not None:
            include_random = any(spec.agent == RandomAgent.name for spec in self._initial.agents)
            for spec in self._initial.agents:
                if spec.agent == LogicalAgent.name:
                    default_fallback = str(spec.option("fallback", DEFAULT_LOGICAL_FALLBACK))
                elif spec.agent == ProbabilisticAgent.name:
                    default_risk = str(spec.option("risk_threshold", DEFAULT_RISK_THRESHOLD))

        yield Label("Políticas por Família (aplicadas a todos os motores)", classes="section-title")
        with Horizontal(classes="field-row"):
            with Vertical(classes="field-col"):
                yield Label("Fallback dos agentes lógicos:", classes="field-label")
                yield Select(
                    LOGICAL_FALLBACK_OPTIONS,
                    value=default_fallback,
                    allow_blank=False,
                    id="gen-logical-fallback",
                )
            with Vertical(classes="field-col-last"):
                yield Label("Limiar de risco dos probabilísticos (0.0 a 1.0):", classes="field-label")
                yield Input(value=default_risk, id="gen-prob-risk")

        yield Checkbox(
            "Incluir Agente Aleatório (baseline)",
            value=include_random,
            id="gen-include-random",
        )
        yield Static("", id="gen-models-preview", classes="hint-text")

    def on_mount(self) -> None:
        super().on_mount()
        self._refresh_preview()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "gen-include-random":
            self._refresh_preview()

    def _refresh_preview(self) -> None:
        include_random = self.query_one("#gen-include-random", Checkbox).value
        logical_names = ", ".join(cls.name for cls in LOGICAL_ENGINES.values())
        prob_names = ", ".join(cls.name for cls in PROBABILISTIC_ENGINES.values())
        total = len(LOGICAL_ENGINES) + len(PROBABILISTIC_ENGINES) + (1 if include_random else 0)
        extra = " + Agente Aleatório" if include_random else ""
        self.query_one("#gen-models-preview", Static).update(
            f"Modelos ({total}): Lógicos [{logical_names}] · Probabilísticos [{prob_names}]{extra}"
        )

    def build_agents(self) -> tuple[AgentSpec, ...]:
        fallback = str(self.query_one("#gen-logical-fallback", Select).value)
        risk = _parse_float(
            self.query_one("#gen-prob-risk", Input).value,
            "Limiar de risco dos probabilísticos",
            min_value=0.0,
            max_value=1.0,
        )
        include_random = self.query_one("#gen-include-random", Checkbox).value

        specs: list[AgentSpec] = []
        if include_random:
            specs.append(AgentSpec(RandomAgent.name))
        for engine_id in LOGICAL_ENGINES:
            specs.append(
                AgentSpec(
                    LogicalAgent.name,
                    engine_id,
                    options=(("fallback", fallback),),
                )
            )
        for engine_id in PROBABILISTIC_ENGINES:
            specs.append(
                AgentSpec(
                    ProbabilisticAgent.name,
                    engine_id,
                    options=(("risk_threshold", risk),),
                )
            )
        return tuple(specs)


class DuelBenchmarkScreen(_BaseBenchmarkConfigScreen):
    """Tela de configuração do Embate (1v1) entre dois modelos específicos."""

    BENCHMARK_MODE = BenchmarkMode.DUEL
    SCREEN_TITLE = "Embate (1v1) — Comparação Direta"

    def _default_spec(self, index: int) -> AgentSpec:
        if self._initial is not None and len(self._initial.agents) == 2:
            return self._initial.agents[index]
        if index == 0:
            return AgentSpec(
                LogicalAgent.name,
                DEFAULT_LOGICAL_ENGINE,
                options=(("fallback", DEFAULT_LOGICAL_FALLBACK),),
            )
        return AgentSpec(
            ProbabilisticAgent.name,
            DEFAULT_PROBABILISTIC_ENGINE,
            options=(("risk_threshold", DEFAULT_RISK_THRESHOLD),),
        )

    def _compose_model_card(self, side: str, title: str, spec: AgentSpec, last: bool) -> ComposeResult:
        default_agent = spec.agent
        default_logical_engine = (
            spec.engine
            if spec.agent == LogicalAgent.name and spec.engine in LOGICAL_ENGINES
            else DEFAULT_LOGICAL_ENGINE
        )
        default_fallback = str(spec.option("fallback", DEFAULT_LOGICAL_FALLBACK))
        default_prob_engine = (
            spec.engine
            if spec.agent == ProbabilisticAgent.name and spec.engine in PROBABILISTIC_ENGINES
            else DEFAULT_PROBABILISTIC_ENGINE
        )
        default_risk = str(spec.option("risk_threshold", DEFAULT_RISK_THRESHOLD))

        card_class = "duel-card-last" if last else "duel-card"
        with Vertical(classes=card_class):
            yield Label(title, classes="card-title")
            yield Label("Agente:", classes="field-label")
            yield Select(
                BENCHMARK_AGENT_OPTIONS,
                value=default_agent,
                allow_blank=False,
                id=f"duel-{side}-agent",
            )
            with Vertical(id=f"duel-{side}-logical-box"):
                yield Label("Motor lógico:", classes="field-label")
                yield Select(
                    LOGICAL_ENGINE_OPTIONS,
                    value=default_logical_engine,
                    allow_blank=False,
                    id=f"duel-{side}-logical-engine",
                )
                yield Label("Fallback:", classes="field-label")
                yield Select(
                    LOGICAL_FALLBACK_OPTIONS,
                    value=default_fallback,
                    allow_blank=False,
                    id=f"duel-{side}-fallback",
                )
            with Vertical(id=f"duel-{side}-prob-box"):
                yield Label("Motor probabilístico:", classes="field-label")
                yield Select(
                    PROB_ENGINE_OPTIONS,
                    value=default_prob_engine,
                    allow_blank=False,
                    id=f"duel-{side}-prob-engine",
                )
                yield Label("Risco máximo (0.0 a 1.0):", classes="field-label")
                yield Input(value=default_risk, id=f"duel-{side}-risk")

    def compose_mode_section(self) -> ComposeResult:
        yield Label("Escolha os Dois Modelos do Embate", classes="section-title")
        with Horizontal(classes="duel-row"):
            yield from self._compose_model_card("a", "Modelo A", self._default_spec(0), last=False)
            yield from self._compose_model_card("b", "Modelo B", self._default_spec(1), last=True)

    def on_mount(self) -> None:
        super().on_mount()
        self._sync_side_visibility("a")
        self._sync_side_visibility("b")

    def _sync_side_visibility(self, side: str) -> None:
        agent = str(self.query_one(f"#duel-{side}-agent", Select).value)
        self.query_one(f"#duel-{side}-logical-box").display = agent == LogicalAgent.name
        self.query_one(f"#duel-{side}-prob-box").display = agent == ProbabilisticAgent.name

    def on_select_changed(self, event: Select.Changed) -> None:
        super().on_select_changed(event)
        if event.select.id == "duel-a-agent":
            self._sync_side_visibility("a")
        elif event.select.id == "duel-b-agent":
            self._sync_side_visibility("b")

    def _build_side_spec(self, side: str, side_label: str) -> AgentSpec:
        agent = str(self.query_one(f"#duel-{side}-agent", Select).value)
        if agent == RandomAgent.name:
            return AgentSpec(RandomAgent.name)
        if agent == LogicalAgent.name:
            engine = str(self.query_one(f"#duel-{side}-logical-engine", Select).value)
            fallback = str(self.query_one(f"#duel-{side}-fallback", Select).value)
            return AgentSpec(LogicalAgent.name, engine, options=(("fallback", fallback),))
        if agent == ProbabilisticAgent.name:
            engine = str(self.query_one(f"#duel-{side}-prob-engine", Select).value)
            risk = _parse_float(
                self.query_one(f"#duel-{side}-risk", Input).value,
                f"Risco máximo ({side_label})",
                min_value=0.0,
                max_value=1.0,
            )
            return AgentSpec(ProbabilisticAgent.name, engine, options=(("risk_threshold", risk),))
        raise ValueError(f"Agente inválido para {side_label}: {agent}")

    def build_agents(self) -> tuple[AgentSpec, ...]:
        spec_a = self._build_side_spec("a", "Modelo A")
        spec_b = self._build_side_spec("b", "Modelo B")
        if spec_a.label == spec_b.label:
            raise ValueError(
                "Escolha dois modelos ou políticas diferentes para o Embate (1v1)."
            )
        return (spec_a, spec_b)
