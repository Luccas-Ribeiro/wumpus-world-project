"""Widgets puros em Textual/Rich para visualização de resultados de benchmark."""

from dataclasses import dataclass

from rich.text import Text
from textual.widgets import Static

from src.simulation.stats import AgentSummary, DuelComparison

BAR_FULL = "█"
BAR_EMPTY = "░"


def _truncate(text: str, width: int) -> str:
    if len(text) <= width:
        return text.ljust(width)
    return text[: max(1, width - 1)] + "…"


@dataclass(frozen=True)
class BarItem:
    """Uma barra horizontal em um gráfico comparativo."""

    label: str
    value: float
    value_text: str
    color: str = "green"


class HorizontalBarChart(Static):
    """Gráfico de barras horizontais proporcional ao maior valor (ou teto fixo)."""

    DEFAULT_CSS = """
    HorizontalBarChart {
        width: 100%;
        height: auto;
        padding: 1 2;
        margin-bottom: 1;
        border: round $secondary;
        background: $panel;
    }
    """

    def __init__(
        self,
        title: str,
        items: list[BarItem],
        *,
        max_value: float | None = None,
        bar_width: int = 30,
        label_width: int = 34,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._title = title
        self._items = items
        self._max_value = max_value
        self._bar_width = bar_width
        self._label_width = label_width

    def on_mount(self) -> None:
        self.update(self._render_chart())

    def _render_chart(self) -> Text:
        out = Text()
        out.append(f"{self._title}\n", style="bold cyan")
        if not self._items:
            out.append("Sem dados disponíveis.", style="dim")
            return out

        ceiling = (
            self._max_value
            if self._max_value is not None and self._max_value > 0
            else max((abs(item.value) for item in self._items), default=1.0)
        )
        if ceiling <= 0:
            ceiling = 1.0

        for idx, item in enumerate(self._items):
            ratio = max(0.0, min(1.0, item.value / ceiling))
            filled = round(ratio * self._bar_width)
            if item.value > 0 and filled == 0:
                filled = 1
            empty = self._bar_width - filled

            out.append(_truncate(item.label, self._label_width), style="white")
            out.append("  ")
            out.append(BAR_FULL * filled, style=item.color)
            out.append(BAR_EMPTY * empty, style="dim")
            out.append(f"  {item.value_text}", style="bold")
            if idx < len(self._items) - 1:
                out.append("\n")
        return out


class SignedBarChart(Static):
    """Gráfico de barras bidirecionais centradas em 0 (ideal para pontuação média)."""

    DEFAULT_CSS = """
    SignedBarChart {
        width: 100%;
        height: auto;
        padding: 1 2;
        margin-bottom: 1;
        border: round $secondary;
        background: $panel;
    }
    """

    def __init__(
        self,
        title: str,
        items: list[BarItem],
        *,
        half_width: int = 16,
        label_width: int = 34,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._title = title
        self._items = items
        self._half_width = half_width
        self._label_width = label_width

    def on_mount(self) -> None:
        self.update(self._render_chart())

    def _render_chart(self) -> Text:
        out = Text()
        out.append(f"{self._title}\n", style="bold cyan")
        if not self._items:
            out.append("Sem dados disponíveis.", style="dim")
            return out

        max_abs = max((abs(item.value) for item in self._items), default=1.0)
        if max_abs <= 0:
            max_abs = 1.0

        for idx, item in enumerate(self._items):
            mag = min(1.0, abs(item.value) / max_abs)
            cells = round(mag * self._half_width)
            if item.value != 0 and cells == 0:
                cells = 1

            out.append(_truncate(item.label, self._label_width), style="white")
            out.append("  ")
            if item.value < 0:
                out.append(" " * (self._half_width - cells))
                out.append(BAR_FULL * cells, style="red")
                out.append("│", style="dim")
                out.append(" " * self._half_width)
            else:
                out.append(" " * self._half_width)
                out.append("│", style="dim")
                out.append(BAR_FULL * cells, style="green")
                out.append(" " * (self._half_width - cells))

            val_style = "bold green" if item.value >= 0 else "bold red"
            out.append(f"  {item.value_text}", style=val_style)
            if idx < len(self._items) - 1:
                out.append("\n")
        return out


class OutcomeStackedChart(Static):
    """Barra empilhada 100% dos desfechos por agente, com legenda colorida."""

    DEFAULT_CSS = """
    OutcomeStackedChart {
        width: 100%;
        height: auto;
        padding: 1 2;
        margin-bottom: 1;
        border: round $secondary;
        background: $panel;
    }
    """

    SEGMENTS: tuple[tuple[str, str, str], ...] = (
        ("win_rate", "Vitória", "green"),
        ("left_without_gold_rate", "Saiu s/ ouro", "cyan"),
        ("pit_death_rate", "Poço", "yellow"),
        ("wumpus_death_rate", "Wumpus", "red"),
        ("step_limit_rate", "Limite passos", "magenta"),
        ("timeout_rate", "Timeout", "bright_black"),
    )

    def __init__(
        self,
        title: str,
        summaries: list[AgentSummary],
        *,
        bar_width: int = 36,
        label_width: int = 34,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._title = title
        self._summaries = summaries
        self._bar_width = bar_width
        self._label_width = label_width

    def on_mount(self) -> None:
        self.update(self._render_chart())

    def _segment_widths(self, summary: AgentSummary) -> list[int]:
        raw = [getattr(summary, attr) * self._bar_width for attr, _, _ in self.SEGMENTS]
        widths = [int(value) for value in raw]
        remainder = self._bar_width - sum(widths)
        order = sorted(
            range(len(raw)),
            key=lambda i: (raw[i] - widths[i], raw[i]),
            reverse=True,
        )
        for i in order[: max(0, remainder)]:
            widths[i] += 1
        return widths

    def _render_chart(self) -> Text:
        out = Text()
        out.append(f"{self._title}\n", style="bold cyan")

        # Legenda
        for idx, (_attr, label, color) in enumerate(self.SEGMENTS):
            out.append(BAR_FULL * 2, style=color)
            out.append(f" {label}", style="dim")
            if idx < len(self.SEGMENTS) - 1:
                out.append("   ")
        out.append("\n\n")

        for idx, summary in enumerate(self._summaries):
            widths = self._segment_widths(summary)
            out.append(_truncate(summary.agent, self._label_width), style="white")
            out.append("  ")
            for width, (_attr, _label, color) in zip(widths, self.SEGMENTS):
                if width > 0:
                    out.append(BAR_FULL * width, style=color)
            out.append(
                f"  Vit {summary.win_rate:.0%} · Sobrev {summary.survival_rate:.0%}",
                style="bold",
            )
            if idx < len(self._summaries) - 1:
                out.append("\n")
        return out


class DuelComparisonCard(Static):
    """Cartão de placar e resumo cabeça a cabeça para o modo Embate (1v1)."""

    DEFAULT_CSS = """
    DuelComparisonCard {
        width: 100%;
        height: auto;
        padding: 1 2;
        margin-bottom: 1;
        border: round $accent;
        background: $panel;
    }
    """

    def __init__(self, duel: DuelComparison, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._duel = duel

    def on_mount(self) -> None:
        self.update(self._render_card())

    def _winner_banner(self) -> tuple[str, str]:
        a = self._duel.summary_a
        b = self._duel.summary_b
        if a.win_rate > b.win_rate:
            return (f"Vencedor em taxa de vitória: {a.agent}", "bold green")
        if b.win_rate > a.win_rate:
            return (f"Vencedor em taxa de vitória: {b.agent}", "bold green")
        if a.mean_score > b.mean_score:
            return (f"Empate em vitórias · Melhor pontuação média: {a.agent}", "bold cyan")
        if b.mean_score > a.mean_score:
            return (f"Empate em vitórias · Melhor pontuação média: {b.agent}", "bold cyan")
        return ("Empate técnico em vitórias e pontuação média", "bold yellow")

    def _render_card(self) -> Text:
        d = self._duel
        a = d.summary_a
        b = d.summary_b
        banner_text, banner_style = self._winner_banner()

        out = Text()
        out.append("EMBATE (1v1)\n", style="bold cyan")
        out.append(f"  [A] {a.agent}", style="bold white")
        out.append("   vs   ", style="bold yellow")
        out.append(f"[B] {b.agent}\n", style="bold white")
        out.append(f"  {banner_text}\n\n", style=banner_style)

        out.append("  Resumo rápido:\n", style="bold")
        out.append(
            f"   • [A] Vitórias: {a.wins}/{a.episodes} ({a.win_rate:.1%})  |  "
            f"Pontuação: {a.mean_score:.1f} ± {a.std_score:.1f}  |  "
            f"Tempo: {a.mean_decision_seconds * 1000:.2f} ms/decisão\n"
        )
        out.append(
            f"   • [B] Vitórias: {b.wins}/{b.episodes} ({b.win_rate:.1%})  |  "
            f"Pontuação: {b.mean_score:.1f} ± {b.std_score:.1f}  |  "
            f"Tempo: {b.mean_decision_seconds * 1000:.2f} ms/decisão\n\n"
        )

        out.append(f"  Comparação pareada ({d.common_seeds} seeds em comum):\n", style="bold cyan")
        out.append(
            f"   • Vitórias:  Ambos = {d.both_won}  |  Só A = {d.only_a_won}  |  "
            f"Só B = {d.only_b_won}  |  Nenhum = {d.neither_won}\n"
        )
        diff_sign = "+" if d.mean_score_diff >= 0 else ""
        out.append(
            f"   • Pontuação: A maior = {d.a_higher_score}  |  Empate = {d.tied_score}  |  "
            f"B maior = {d.b_higher_score}  |  Média (A - B) = {diff_sign}{d.mean_score_diff:.1f}"
        )
        return out
