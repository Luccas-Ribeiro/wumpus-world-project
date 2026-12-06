
"""Tela de configuração da partida (Task 2.2)."""

import math

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Label, Select

from src.agents.probabilistic_agent import DEFAULT_RISK_THRESHOLD
from src.core.config import (
    DEFAULT_PIT_RATIO,
    MAX_SIZE,
    MIN_SIZE,
    WorldConfig,
    random_seed,
)
from src.gui.state import (
    ACTUATOR_LABELS,
    DEFAULT_LOGICAL_ENGINE,
    DEFAULT_LOGICAL_FALLBACK,
    ActuatorType,
    GameSessionConfig,
    PitMode,
)
from src.inference.logical import LOGICAL_ENGINES
from src.inference.probabilistic import (
    DEFAULT_PROBABILISTIC_ENGINE,
    PROBABILISTIC_ENGINES,
)

PIT_MODE_OPTIONS: list[tuple[str, str]] = [
    ("Proporção (0.0 a 1.0)", PitMode.RATIO.value),
    ("Quantidade fixa", PitMode.COUNT.value),
]

ACTUATOR_OPTIONS: list[tuple[str, str]] = [
    (ACTUATOR_LABELS[actuator], actuator.value)
    for actuator in ActuatorType
]

PROB_ENGINE_OPTIONS: list[tuple[str, str]] = [
    (engine_class.name, engine_id)
    for engine_id, engine_class in PROBABILISTIC_ENGINES.items()
]

LOGICAL_ENGINE_OPTIONS: list[tuple[str, str]] = [
    (engine_class.name, engine_id)
    for engine_id, engine_class in LOGICAL_ENGINES.items()
]

LOGICAL_FALLBACK_OPTIONS: list[tuple[str, str]] = [
    ("Conservador (somente células seguras)", "conservative"),
    ("Arriscado (permite explorar células desconhecidas)", "risky"),
]


class ConfigurationScreen(Screen[None]):
    """Tela inicial para configurar parâmetros do mundo e do atuador."""

    DEFAULT_CSS = """
    ConfigurationScreen {
        align: center middle;
    }

    #config-scroll {
        width: 74;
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

    .field-group {
        height: auto;
        margin-bottom: 1;
    }

    .field-label {
        margin-bottom: 0;
        color: $text;
    }

    .inline-row {
        height: auto;
        align: left middle;
    }

    .inline-row Input {
        width: 1fr;
    }

    .inline-row Button {
        margin-left: 1;
    }

    #config-error {
        color: $error;
        text-style: bold;
        height: auto;
    }

    .actions-row {
        height: auto;
        align: center middle;
        margin-top: 1;
    }

    .actions-row Button {
        margin: 0 1;
    }
    """

    def __init__(self, initial_config: GameSessionConfig | None = None) -> None:
        super().__init__()
        self._initial = initial_config

    def compose(self) -> ComposeResult:
        initial = self._initial

        default_size = str(initial.world.size) if initial else str(MIN_SIZE)
        default_pit_mode = (
            initial.pit_mode.value if initial else PitMode.RATIO.value
        )

        if initial is None:
            default_pit_value = str(DEFAULT_PIT_RATIO)
        elif (
            initial.pit_mode is PitMode.COUNT
            and initial.world.pit_count is not None
        ):
            default_pit_value = str(initial.world.pit_count)
        else:
            ratio = (
                initial.pit_ratio
                if initial.pit_ratio is not None
                else DEFAULT_PIT_RATIO
            )
            default_pit_value = str(ratio)

        default_k = (
            str(initial.world.wumpus_move_every) if initial else "1"
        )
        default_seed = str(initial.world.seed) if initial else ""
        default_actuator = (
            initial.actuator.value
            if initial
            else ActuatorType.HUMAN.value
        )
        default_speed = (
            str(initial.step_delay)
            if initial and initial.step_delay is not None
            else ""
        )

        default_engine = (
            initial.prob_engine
            if initial
            else DEFAULT_PROBABILISTIC_ENGINE
        )
        default_risk = str(
            initial.risk_threshold
            if initial
            else DEFAULT_RISK_THRESHOLD
        )

        default_logical_engine = (
            initial.logical_engine
            if initial
            else DEFAULT_LOGICAL_ENGINE
        )
        default_logical_fallback = (
            initial.logical_fallback
            if initial
            else DEFAULT_LOGICAL_FALLBACK
        )

        yield Header()

        with VerticalScroll(id="config-scroll"):
            yield Label("Configuração", classes="stage-title")

            with Horizontal(classes="field-row"):
                with Vertical(classes="field-col"):
                    yield Label(
                        f"Grade ({MIN_SIZE} a {MAX_SIZE}):",
                        classes="field-label",
                    )
                    yield Input(
                        value=default_size,
                        placeholder=f"{MIN_SIZE}..{MAX_SIZE}",
                        id="size-input",
                    )

                with Vertical(classes="field-col-last"):
                    yield Label(
                        "Mover Wumpus a cada k turnos:",
                        classes="field-label",
                    )
                    yield Input(
                        value=default_k,
                        placeholder="1",
                        id="wumpus-k-input",
                    )

            with Horizontal(classes="field-row"):
                with Vertical(classes="field-col"):
                    yield Label(
                        "Modo de poços:",
                        classes="field-label",
                    )
                    yield Select(
                        PIT_MODE_OPTIONS,
                        value=default_pit_mode,
                        allow_blank=False,
                        id="pit-mode-select",
                    )

                with Vertical(classes="field-col-last"):
                    pit_label = (
                        "Proporção de poços (ex.: 0.2):"
                        if default_pit_mode == PitMode.RATIO.value
                        else "Quantidade fixa de poços:"
                    )
                    yield Label(
                        pit_label,
                        id="pit-value-label",
                        classes="field-label",
                    )
                    yield Input(
                        value=default_pit_value,
                        id="pit-value-input",
                    )

            with Vertical(classes="field-group"):
                yield Label(
                    "Seed (vazio = aleatória):",
                    classes="field-label",
                )
                with Horizontal(classes="inline-row"):
                    yield Input(
                        value=default_seed,
                        placeholder="Aleatória",
                        id="seed-input",
                    )
                    yield Button(
                        "Sortear",
                        id="randomize-seed",
                        variant="default",
                    )

            with Horizontal(classes="field-row"):
                with Vertical(classes="field-col"):
                    yield Label(
                        "Atuador:",
                        classes="field-label",
                    )
                    yield Select(
                        ACTUATOR_OPTIONS,
                        value=default_actuator,
                        allow_blank=False,
                        id="actuator-select",
                    )

                with Vertical(classes="field-col-last"):
                    yield Label(
                        "Velocidade (s/passo, vazio = manual):",
                        classes="field-label",
                    )
                    yield Input(
                        value=default_speed,
                        placeholder="Passo a passo",
                        id="speed-input",
                    )

            with Horizontal(classes="field-row", id="prob-row"):
                with Vertical(classes="field-col"):
                    yield Label(
                        "Motor probabilístico:",
                        classes="field-label",
                    )
                    yield Select(
                        PROB_ENGINE_OPTIONS,
                        value=default_engine,
                        allow_blank=False,
                        id="prob-engine-select",
                    )

                with Vertical(classes="field-col-last"):
                    yield Label(
                        "Risco máximo aceito (0.0 a 1.0):",
                        classes="field-label",
                    )
                    yield Input(
                        value=default_risk,
                        placeholder=str(DEFAULT_RISK_THRESHOLD),
                        id="risk-threshold-input",
                    )

            with Horizontal(classes="field-row", id="logical-row"):
                with Vertical(classes="field-col"):
                    yield Label(
                        "Motor de inferência lógica:",
                        classes="field-label",
                    )
                    yield Select(
                        LOGICAL_ENGINE_OPTIONS,
                        value=default_logical_engine,
                        allow_blank=False,
                        id="logical-engine-select",
                    )

                with Vertical(classes="field-col-last"):
                    yield Label(
                        "Estratégia de fallback:",
                        classes="field-label",
                    )
                    yield Select(
                        LOGICAL_FALLBACK_OPTIONS,
                        value=default_logical_fallback,
                        allow_blank=False,
                        id="logical-fallback-select",
                    )

            yield Label("", id="config-error")

            with Horizontal(classes="actions-row"):
                yield Button(
                    "Voltar",
                    id="back-home",
                    variant="default",
                )
                yield Button(
                    "Iniciar",
                    id="start-game",
                    variant="primary",
                )

        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#start-game", Button).focus()

        actuator = self.query_one("#actuator-select", Select).value
        self._show_actuator_options(str(actuator))

    def _show_actuator_options(self, actuator_value: str) -> None:
        """Exibe somente as opções correspondentes ao agente selecionado."""

        self.query_one("#prob-row").display = (
            actuator_value
            == ActuatorType.AGENT_PROBABILISTIC.value
        )

        self.query_one("#logical-row").display = (
            actuator_value
            == ActuatorType.AGENT_LOGICAL.value
        )

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "actuator-select":
            self._show_actuator_options(str(event.value))
            return

        if event.select.id != "pit-mode-select":
            return

        label = self.query_one("#pit-value-label", Label)
        pit_input = self.query_one("#pit-value-input", Input)

        if event.value == PitMode.COUNT.value:
            label.update("Quantidade fixa de poços:")
            pit_input.placeholder = "ex.: 3"

            if "." in pit_input.value or "," in pit_input.value:
                pit_input.value = "3"
        else:
            label.update("Proporção de poços (ex.: 0.2):")
            pit_input.placeholder = str(DEFAULT_PIT_RATIO)

            if pit_input.value.isdigit():
                pit_input.value = str(DEFAULT_PIT_RATIO)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "randomize-seed":
            self.query_one("#seed-input", Input).value = str(
                random_seed()
            )
            self._set_error("")

        elif event.button.id == "start-game":
            self._try_start()

        elif event.button.id == "back-home":
            self.app.open_home()  # type: ignore[attr-defined]

    def on_input_submitted(self, _event: Input.Submitted) -> None:
        self._try_start()

    def _set_error(self, message: str) -> None:
        self.query_one("#config-error", Label).update(message)

    def _build_session(self) -> GameSessionConfig:
        size_raw = self.query_one("#size-input", Input).value.strip()

        try:
            size = int(size_raw)
        except ValueError as exc:
            raise ValueError(
                "Tamanho da grade deve ser um número inteiro."
            ) from exc

        k_raw = self.query_one("#wumpus-k-input", Input).value.strip()

        try:
            wumpus_k = int(k_raw)
        except ValueError as exc:
            raise ValueError(
                "Intervalo de movimento do Wumpus deve ser "
                "um inteiro >= 1."
            ) from exc

        seed_raw = self.query_one("#seed-input", Input).value.strip()

        if not seed_raw:
            seed = random_seed()
        else:
            try:
                seed = int(seed_raw)
            except ValueError as exc:
                raise ValueError(
                    "Seed deve ser um número inteiro "
                    "(ou vazio para aleatória)."
                ) from exc

        pit_mode_val = self.query_one(
            "#pit-mode-select",
            Select,
        ).value

        pit_mode = PitMode(str(pit_mode_val))
        pit_raw = self.query_one(
            "#pit-value-input",
            Input,
        ).value.strip()

        pit_count: int | None
        pit_ratio: float | None = None

        if pit_mode is PitMode.RATIO:
            if not pit_raw:
                pit_ratio = DEFAULT_PIT_RATIO
                pit_count = None
            else:
                try:
                    pit_ratio = float(
                        pit_raw.replace(",", ".")
                    )
                except ValueError as exc:
                    raise ValueError(
                        "Proporção de poços deve ser um número "
                        "decimal (ex.: 0.2)."
                    ) from exc

                if (
                    not math.isfinite(pit_ratio)
                    or not 0.0 <= pit_ratio <= 1.0
                ):
                    raise ValueError(
                        "Proporção de poços deve estar entre 0.0 e 1.0."
                    )

                if abs(pit_ratio - DEFAULT_PIT_RATIO) < 1e-9:
                    pit_count = None
                else:
                    free_cells = size * size - 1
                    pit_count = round(pit_ratio * free_cells)

        else:
            try:
                pit_count = int(pit_raw)
            except ValueError as exc:
                raise ValueError(
                    "Quantidade de poços deve ser um número inteiro."
                ) from exc

        world = WorldConfig(
            size=size,
            seed=seed,
            pit_count=pit_count,
            wumpus_move_every=wumpus_k,
        )

        actuator_val = self.query_one(
            "#actuator-select",
            Select,
        ).value

        actuator = ActuatorType(str(actuator_val))

        speed_raw = self.query_one(
            "#speed-input",
            Input,
        ).value.strip()

        step_delay: float | None = None

        if speed_raw:
            try:
                step_delay = float(
                    speed_raw.replace(",", ".")
                )
            except ValueError as exc:
                raise ValueError(
                    "Velocidade deve ser um número em segundos "
                    "(ex.: 0.5) ou vazio para passo a passo."
                ) from exc

            if not math.isfinite(step_delay) or step_delay <= 0:
                raise ValueError(
                    "Velocidade deve ser um número finito "
                    "maior que zero (ex.: 0.25)."
                )

        prob_engine = str(
            self.query_one(
                "#prob-engine-select",
                Select,
            ).value
        )

        risk_threshold = DEFAULT_RISK_THRESHOLD

        if actuator is ActuatorType.AGENT_PROBABILISTIC:
            risk_raw = self.query_one(
                "#risk-threshold-input",
                Input,
            ).value.strip()

            if risk_raw:
                try:
                    risk_threshold = float(
                        risk_raw.replace(",", ".")
                    )
                except ValueError as exc:
                    raise ValueError(
                        "Risco máximo deve ser um número decimal "
                        "(ex.: 0.35)."
                    ) from exc

            if (
                not math.isfinite(risk_threshold)
                or not 0.0 <= risk_threshold <= 1.0
            ):
                raise ValueError(
                    "Risco máximo deve estar entre 0.0 e 1.0."
                )

        logical_engine = str(
            self.query_one(
                "#logical-engine-select",
                Select,
            ).value
        )

        logical_fallback = str(
            self.query_one(
                "#logical-fallback-select",
                Select,
            ).value
        )

        if actuator is ActuatorType.AGENT_LOGICAL:
            if logical_engine not in LOGICAL_ENGINES:
                raise ValueError(
                    "Selecione um motor de inferência lógica válido."
                )

            if logical_fallback not in {
                "conservative",
                "risky",
            }:
                raise ValueError(
                    "Selecione uma estratégia de fallback válida."
                )

        return GameSessionConfig(
            world=world,
            actuator=actuator,
            pit_mode=pit_mode,
            pit_ratio=pit_ratio,
            step_delay=step_delay,
            prob_engine=prob_engine,
            risk_threshold=risk_threshold,
            logical_engine=logical_engine,
            logical_fallback=logical_fallback,
        )

    def _try_start(self) -> None:
        try:
            session = self._build_session()
        except ValueError as exc:
            self._set_error(str(exc))
            return

        self._set_error("")
        self.app.start_game(session)  # type: ignore[attr-defined]