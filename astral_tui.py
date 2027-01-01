"""Interface moderna do Astral Vision em Textual: árvore de perfis, abas interativas e modais."""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
import time

from rich.text import Text
from textual import on
from textual.app import App, ComposeResult, SystemCommand
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.theme import Theme
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Input,
    OptionList,
    Select,
    SelectionList,
    Static,
    Switch,
    TabbedContent,
    TabPane,
    Tabs,
    Tree,
)
from textual.widgets.selection_list import Selection

import astral_vision as core
import dlss5_neural
import dlss_profiles
import dlss_swapper
import fsr_swapper
import ngx_overlay_reader
import nvidia_drs
import sibling_ini
import updater
import windows_optimizer

INK, MUTED = "#E2E8F0", "#8FA3BF"
TEAL, PURPLE, PINK = "#5EEAD4", "#C084FC", "#F472B6"
GREEN, YELLOW, RED = "#34D399", "#FBBF24", "#F87171"

ASTRAL_THEME = Theme(
    name="astral",
    primary=TEAL,
    secondary=PURPLE,
    accent=PINK,
    foreground=INK,
    background="#0B1424",
    surface="#0F1B30",
    panel="#16243D",
    success=GREEN,
    warning=YELLOW,
    error=RED,
    dark=True,
)

DLSS_MODE_CHOICES = [(label, key) for key, label in dlss_profiles.MODE_LABELS.items()]
DLSS_MODEL_CHOICES = [(f"{label} ({code})" if code else label, code) for code, label in dlss_profiles.MODELS.items()]
DLSS_FG_CHOICES = [(label, key) for key, label in dlss_profiles.FG_PROVIDERS.items()]
DLSS_FRAME_CHOICES = [("Desligado", 0), *((f"{n + 1}x ({n} extra)", n) for n in range(1, 6))]
DLSS_SWAP_BASE_CHOICES = [
    ("Manter atual (não trocar DLL)", "keep"),
    ("Mais recente (manifesto oficial)", "latest"),
]
DLSS_SWAP_SCOPE_CHOICES = [
    ("Upscaler + Frame Generation", "all"),
    ("Somente Upscaler (nvngx_dlss / dlssd)", "sr"),
    ("Somente Frame Generation (nvngx_dlssg)", "fg"),
]
FSR_SWAP_CHOICES = [(label, tag) for tag, label in fsr_swapper.SDK_RELEASES]
DRV_SR_CHOICES = [(label, code) for code, label in nvidia_drs.SR_PRESET_LABELS.items()]
DRV_FG_CHOICES = [(label, code) for code, label in nvidia_drs.FG_PRESET_LABELS.items()]
DLSS5_NEURAL_PRESET_CHOICES = [(spec.label, key) for key, spec in dlss5_neural.NEURAL_PRESETS.items()]
DLSS5_NEURAL_METHOD_CHOICES = [(label, key) for key, label in dlss5_neural.APPLICATION_METHODS.items()]
DLSS_DIST_CHOICES = [("Sem override", -1), *((f"{d}x", d) for d in dlss_profiles.DISTANCES if d is not None)]

# Presets exibidos por padrão (sem duplicatas _fg / fsr_dlssfg_2x..6x; Frame Gen é escolhido separado).
# Presets antigos salvos no estado continuam funcionando e aparecem se estiverem ativos.
DLSS_UI_PRESET_KEYS = (
    "dlss45_recommended",
    "dlss310_quality_k",
    "ultra_dlss",
    "dlss310_dlaa",
    "dlss310_balanced_m",
    "dlss310_perf_m",
    "dlss310_ultra_l",
    "dlss_cnn_quality",
    "dlss_cnn_dlaa",
    "pvp",
    "balanced",
    "pve",
    "mass",
    "high_mass",
    "fsr4_quality",
    "fsr4_native",
    "fsr4_balanced",
    "fsr4_perf",
    "fsr_quality",
    "fsr_native",
)
# Opções duplicadas de F2 ou experimentais ocultas por padrão (exibidas se ativas ou com o switch ligado).
ADVANCED_OPTION_KEYS = frozenset({"G", "F", "DL", "Y", "Z", "M"})
OPTION_FRIENDLY_HELP = {
    "A": "Melhora contraste e qualidade geral da iluminação com baixo impacto.",
    "L": "Reduz atraso de resposta entre mouse/teclado e imagem na tela.",
    "S": "Pré-carrega shaders de forma segura para reduzir engasgos ao entrar em novas áreas.",
    "@C": "Ativa gráficos no nível máximo de cinema (Lumen, sombras, vegetação). Muito pesado.",
    "CPU": "Corta trabalho desnecessário do processador mantendo jogadores e mobs visíveis de longe.",
    "H": "Mantém o Lumen ligado gastando menos GPU (pouca diferença visual).",
    "J": "Simplifica reflexos em folhas e arbustos para ganhar FPS.",
    "K": "Reduz sombras distantes em multidões para aliviar FPS em eventos/PvP.",
    "O": "Aumenta bastante o alcance de visão (10x). Pesado em PCs fracos.",
    "T": "Diminui o alcance de visão para ganhar FPS (pode esconder detalhes ao longe).",
    "X": "Usa mais memória de vídeo (recomendado 8 GB+) para diminuir travadas.",
    "G": "Substituída pelo seletor de Frame Generation na aba DLSS / FSR [F2].",
    "F": "Substituída automaticamente pelos presets da aba DLSS / FSR [F2].",
    "DL": "Substituída pelo preset DLSS Quality (modelo M) na aba DLSS / FSR [F2].",
    "Y": "Opção avançada de teste A/B para shaders/Lumen. Pode piorar em algumas placas.",
    "Z": "Compilação agressiva de shaders. Pode elevar bastante o uso de CPU e RAM.",
    "M": "Ajustes experimentais de latência/movimento. Efeito em skills não verificado.",
}
DLSS_PRESET_CHOICES = [(dlss_profiles.PRESETS[k], k) for k in DLSS_UI_PRESET_KEYS if k in dlss_profiles.PRESETS]


PROFILE_GROUPS = (
    ("Desempenho & PvP", ("0", "PT", "W", "LI")),
    ("Qualidade & Realismo", ("6", "7", "R5")),
    ("Perfis Clássicos (1-5)", ("1", "2", "3", "4", "5")),
)


def _shorten_left(text: str, width: int) -> str:
    return text if len(text) <= width else "..." + text[-(width - 3):]


def _describe_node(name: str, rel: str | None) -> str:
    if rel is None:
        return "Grupo de perfis. Selecione um perfil abaixo e clique em Instalar [I]."
    if "/" not in rel:
        return core.LEVEL_INFO.get(name.split("-", 1)[0], "")
    low = name.lower()
    return next((text for key, text in core.VARIANT_INFO.items() if low.startswith(key)), "")


def _describe_option(opt: core.Option) -> Text:
    summary = OPTION_FRIENDLY_HELP.get(opt.key, "")
    tech_parts: list[str] = []
    if opt.main_lines:
        tech_parts.append(f"{len(opt.main_lines)} ajuste(s) no Engine.ini")
    if opt.extra:
        tech_parts.append("Extras: " + ", ".join(opt.extra.keys()))
    body = Text.assemble((f"{opt.label}\n\n", f"bold {TEAL}"))
    if summary:
        body.append(summary + "\n\n", style=INK)
    if tech_parts:
        body.append("Detalhes técnicos: " + " | ".join(tech_parts), style=MUTED)
    return body


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [Binding("escape", "cancel", "Cancelar")]

    def __init__(self, heading: str, text: str, confirm: str = "Confirmar",
                 cancel: str = "Cancelar", danger: bool = False) -> None:
        super().__init__()
        self.heading = heading
        self.text = text
        self.confirm_label = confirm
        self.cancel_label = cancel
        self.danger = danger

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(Text(self.heading, style=f"bold {TEAL}"), id="dialog-heading")
            yield Static(Text(self.text, style=INK), id="dialog-text")
            with Horizontal(id="dialog-buttons"):
                yield Button(self.confirm_label, id="yes", variant="error" if self.danger else "primary")
                yield Button(self.cancel_label, id="no")

    def on_mount(self) -> None:
        self.query_one("#no" if self.danger else "#yes", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

    def action_cancel(self) -> None:
        self.dismiss(False)


class InputScreen(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "cancel", "Cancelar")]

    def __init__(self, heading: str, prompt: str, initial: str = "") -> None:
        super().__init__()
        self.heading = heading
        self.prompt = prompt
        self.initial = initial

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(Text(self.heading, style=f"bold {TEAL}"), id="dialog-heading")
            yield Static(Text(self.prompt, style=MUTED), id="dialog-text")
            yield Input(value=self.initial, id="modal-input")
            with Horizontal(id="dialog-buttons"):
                yield Button("Confirmar", id="ok", variant="primary")
                yield Button("Cancelar", id="cancel")

    def on_mount(self) -> None:
        self.query_one("#modal-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        value = event.value.strip()
        self.dismiss(value if value else None)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok":
            value = self.query_one("#modal-input", Input).value.strip()
            self.dismiss(value if value else None)
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ChoiceScreen(ModalScreen[int | None]):
    BINDINGS = [Binding("escape", "cancel", "Cancelar")]

    def __init__(self, heading: str, items: list[str]) -> None:
        super().__init__()
        self.heading = heading
        self.items = items

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(Text(self.heading, style=f"bold {TEAL}"), id="dialog-heading")
            yield OptionList(*self.items, id="choice-list")
            with Horizontal(id="dialog-buttons"):
                yield Button("Cancelar", id="cancel")

    def on_mount(self) -> None:
        self.query_one("#choice-list", OptionList).focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option_index)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


def _format_progress_bar(pct: int, width: int = 38) -> Text:
    clamped = max(0, min(100, int(pct)))
    filled = (clamped * width) // 100
    full_ch, empty_ch = ("█", "░") if core.console_has_full_unicode() else ("#", "-")
    return Text.assemble(
        (full_ch * filled, f"bold {TEAL}"),
        (empty_ch * (width - filled), MUTED),
        (f"  {clamped:3d}%", f"bold {INK}"),
    )


class UpdateProgressScreen(ModalScreen[None]):
    """Modal com barra de progresso ao vivo para o download/validação da atualização OTA."""

    def __init__(self, tag: str) -> None:
        super().__init__()
        self.tag = tag

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(Text(f"Atualizando para {self.tag}", style=f"bold {TEAL}"), id="dialog-heading")
            yield Static(_format_progress_bar(0), id="ota-bar")
            yield Static(Text("Iniciando atualização OTA...", style=MUTED), id="ota-status")

    def set_progress(self, pct: int, message: str) -> None:
        self.query_one("#ota-bar", Static).update(_format_progress_bar(pct))
        self.query_one("#ota-status", Static).update(Text(message, style=INK))


class AstralApp(App[None]):
    TITLE = core.APP
    AUTO_FOCUS = "#profiles"
    CSS = """
    Screen { background: $background; }
    #header-bar { height: 1; padding: 0 1; background: $surface; }
    #brand { width: auto; }
    #gpu-bar { width: 1fr; text-align: right; color: $foreground-muted; }
    #chips { height: 1; padding: 0 1; margin-top: 1; }
    .chip { width: auto; padding: 0 1; margin-right: 1; }
    .chip.ok { background: $success-muted; color: $text-success; }
    .chip.bad { background: $error; color: $background; text-style: bold; }
    .chip.warn { background: $warning-muted; color: $text-warning; }
    .chip.off { background: $panel; color: $foreground-muted; }
    #ini-path { width: 1fr; color: $foreground-muted; text-align: right; }

    #body { height: 1fr; margin-top: 1; padding: 0 1; }
    #sidebar { width: 34%; min-width: 28; max-width: 46; height: 100%; margin-right: 1; }
    #profiles {
        height: 1fr; background: $surface; padding: 0 1;
        border: solid $secondary 50%; border-title-color: $secondary;
    }
    #profiles:focus { border: solid $secondary; }
    #profile-help { height: auto; min-height: 2; max-height: 4; padding: 0 1; color: $foreground-muted; background: $surface; }

    #main { width: 1fr; height: 100%; }
    #current {
        height: auto; padding: 0 1; margin-bottom: 1; background: $surface;
        border: solid $secondary 50%; border-title-color: $secondary;
    }
    #current-actions { height: auto; margin-top: 1; }
    #current-actions Button { margin-right: 1; }

    #tabs { height: 1fr; background: $surface; border: solid $panel; }
    #options-pane { height: 1fr; }
    #options { width: 58%; height: 100%; }
    #option-help-box { width: 42%; height: 100%; padding: 0 1; border-left: solid $panel; }

    TabPane { padding: 0 1; }
    .toolbar { height: auto; padding: 1 0; }
    .toolbar Button { margin-right: 1; }
    .dlss-row { height: auto; margin-bottom: 0; }
    .dlss-col { width: 1fr; height: auto; margin-right: 1; }
    .dlss-col Label, .field-label { color: $foreground-muted; margin-bottom: 0; }
    #tab-dlss .toolbar { padding: 0; }
    #tab-dlss #dlss-info { margin-top: 1; }
    .tab-hint { color: $foreground-muted; margin: 0 0 1 0; }
    .section-heading { color: $primary; text-style: bold; margin-top: 0; }
    #drv-heading { margin-top: 1; color: $success; text-style: bold; }
    #drv-status { color: $foreground-muted; margin-top: 0; }
    #dlss-swap-heading, #fsr-swap-heading { margin-top: 1; color: $warning; text-style: bold; }
    #dlss-swap-status, #fsr-swap-status { color: $foreground-muted; margin-top: 0; }
    #dlss-swap-box {
        height: auto; padding: 0 1; margin-top: 1;
        border: solid $warning 50%;
    }
    #dlss-swap-hint { color: $foreground-muted; margin-bottom: 1; }
    #fsr-swap-box { height: auto; display: none; }
    #box-dlss5-neural {
        height: auto; padding: 0 1; margin-top: 1;
        border: solid $secondary 50%;
    }
    #dlss5-neural-heading { margin-top: 0; color: $secondary; text-style: bold; }
    #dlss5-neural-desc, #dlss5-neural-compat { color: $foreground-muted; margin-top: 0; }
    #dlss5-neural-method-hint { margin-top: 0; margin-bottom: 0; }
    #dlss5-neural-result { margin-top: 0; }
    #upscaler-family-bar { height: auto; padding: 0; margin-bottom: 0; }
    #upscaler-family-bar Button { margin-right: 1; }
    #box-engine-upscaler, #box-drv-dlss45 { height: auto; }
    #live-ngx-box {
        height: auto; padding: 0 1; margin-bottom: 1;
        border: solid $primary 50%;
    }
    #options-toolbar { height: auto; align: left middle; padding: 0; margin-bottom: 0; }
    #options-toolbar Switch { margin-right: 1; }
    #other-select { width: 1fr; margin-right: 1; }
    .switch-row { height: auto; padding: 1 0; align: left middle; }
    .switch-row Switch { margin-right: 1; }

    #tips-pane { height: 1fr; }
    #tips-list { width: 34%; height: 100%; border-right: solid $panel; }
    #tips-right { width: 1fr; height: 100%; padding: 0 1; }
    #tips-steam-bar { height: auto; margin-bottom: 1; }
    #steam-preset-select { width: 1fr; margin-right: 1; }
    #tips-doc-bar { height: auto; margin-bottom: 1; }
    #tips-body-box { width: 100%; height: 1fr; }

    DataTable { height: 1fr; }

    ModalScreen { align: center middle; background: $background 75%; }
    #dialog {
        width: 72; max-width: 90%; height: auto; max-height: 85%;
        background: $surface; padding: 1 2; border: solid $primary;
    }
    #dialog-heading { margin-bottom: 1; }
    #dialog-text { margin-bottom: 1; }
    #dialog-buttons { height: auto; align: right middle; margin-top: 1; }
    #dialog-buttons Button { margin-left: 1; }
    #choice-list { height: auto; max-height: 14; margin-bottom: 1; }
    """

    BINDINGS = [
        Binding("f1", "tab('tab-options')", "Opções"),
        Binding("f2", "tab('tab-dlss')", "DLSS/FSR"),
        Binding("f3", "tab('tab-diag')", "Diagnóstico"),
        Binding("f4", "tab('tab-other')", "Outros INIs"),
        Binding("f5", "tab('tab-backups')", "Backups"),
        Binding("f6", "tab('tab-tips')", "Dicas"),
        Binding("f7", "tab('tab-windows')", "Windows"),
        Binding("f8", "tab('tab-live')", "Live"),
        Binding("i", "install_selected", "Instalar"),
        Binding("p", "toggle_readonly", "Leitura"),
        Binding("b", "create_backup", "Backup"),
        Binding("r", "restore_backup", "Restaurar"),
        Binding("u", "uninstall_all", "Desinstalar"),
        Binding("q", "quit", "Sair"),
    ]

    def __init__(self, manager: core.Manager, message: str = "", *, start_live: bool = False) -> None:
        super().__init__()
        self.start_live = start_live
        self.mgr = manager
        self.first_message = message
        self.register_theme(ASTRAL_THEME)
        self.theme = ASTRAL_THEME.name
        self.selected_profile: str | None = None
        self.selected_is_leaf = False
        self.backup_rows: list[Path] = []
        self.other_files: list[Path] = []
        self.other_rows: list[tuple[str, str, str]] = []
        self.other_snapshot: bytes = b""
        self.signature: core.ExeSignature | None = None
        self.selected_tip_title: str = ""
        self._backups_dirty: bool = True
        self._other_dirty: bool = True
        self._win_dirty: bool = True
        self._sig_loaded: bool = False
        self._swap_manifest = None
        self._swap_scanned: bool = False
        self._swap_busy: bool = False
        self._available_update: updater.ReleaseInfo | None = None
        self._update_busy: bool = False
        self._show_advanced_options: bool = False
        self._upscaler_family: str = "all"
        self._live_pending: tuple[str, str | dict] | None = None
        self._cpu_sample: tuple[int, int] | None = None
        self._colors: windows_optimizer.DesktopColor | None = None
        self._live_keys = None
        self._key_timer = None
        self._ini_stamp = None
        self._live_slot = "A"
        self._live_other = None
        self._disk_values = None
        self._profile_source = None
        self._profile_change = None
        self._profile_dest = None
        self._driver_refresh_at = 0.0
        self._last_f2 = None
        self._live_drv_state: dict[str, int] | None = None
        self._last_ngx_reading: ngx_overlay_reader.NgxOverlayReading | None = None
        self._ngx_reading_stale: bool = False
        self._ngx_scan_busy: bool = False
        self._live_samples = {}
        self._measuring = False
        self._neural_env: dlss5_neural.NeuralEnvironment | None = None
        self._neural_busy: bool = False

    def compose(self) -> ComposeResult:
        brand = Text.assemble((core.APP, f"bold {TEAL}"), ("  AION 2 Global (Steam) - UE 5.3", MUTED))
        with Horizontal(id="header-bar"):
            yield Static(brand, id="brand")
            yield Static(id="gpu-bar")
        with Horizontal(id="chips"):
            yield Static(id="chip-game", classes="chip")
            yield Static(id="chip-ro", classes="chip")
            yield Static(id="chip-dlss", classes="chip")
            yield Static(id="chip-boost", classes="chip")
            yield Static(Text(_shorten_left(str(self.mgr.ini), 48)), id="ini-path")
        with Horizontal(id="body"):
            with Vertical(id="sidebar"):
                tree: Tree[str] = Tree("Perfis", id="profiles")
                if not core.console_has_full_unicode():
                    tree.ICON_NODE = "+ "
                    tree.ICON_NODE_EXPANDED = "- "
                tree.border_title = "Perfis"
                yield tree
                yield Static(id="profile-help")
            with Vertical(id="main"):
                with Vertical(id="current") as box:
                    box.border_title = "Estado atual"
                    yield Static(id="current-text")
                    with Horizontal(id="current-actions"):
                        yield Button("Instalar [I]", id="install", compact=True, variant="primary", disabled=True)
                        yield Button("Somente leitura [P]", id="btn-ro", compact=True)
                        yield Button("Backup [B]", id="btn-backup", compact=True)
                        yield Button("Atualizar", id="btn-update", compact=True)
                        yield Button("Desinstalar [U]", id="uninstall", compact=True, variant="error")
                with TabbedContent(initial="tab-options", id="tabs"):
                    with TabPane("Opções [F1]", id="tab-options"):
                        with Horizontal(id="options-toolbar"):
                            yield Switch(value=False, id="opt-advanced-switch")
                            yield Static("Mostrar opções duplicadas / experimentais", classes="field-label")
                        with Horizontal(id="options-pane"):
                            yield SelectionList[str](id="options")
                            with VerticalScroll(id="option-help-box"):
                                yield Static(id="option-help")
                    with TabPane("DLSS / DLSS 4.5 / FSR [F2]", id="tab-dlss"):
                        with VerticalScroll():
                            with Horizontal(id="upscaler-family-bar"):
                                yield Button("Todos", id="fam-all", compact=True, variant="primary")
                                yield Button("DLSS 4.5", id="fam-dlss45", compact=True)
                                yield Button("DLSS", id="fam-dlss", compact=True)
                                yield Button("FSR", id="fam-fsr", compact=True)
                                yield Button("DLSS 5 Neural", id="fam-dlss5-neural", compact=True)
                            with Vertical(id="box-engine-upscaler"):
                                yield Static("1. Upscaler & Frame Generation no Jogo (Engine.ini / UE 5.3; sem injeção)", id="engine-upscaler-heading", classes="section-heading")
                                with Horizontal(classes="dlss-row"):
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Preset (separado por família)", classes="field-label")
                                        yield Select(DLSS_PRESET_CHOICES, value="balanced", id="dlss-preset", allow_blank=False)
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Qualidade / Escala", classes="field-label")
                                        yield Select(DLSS_MODE_CHOICES, value="balanced", id="dlss-mode", allow_blank=False)
                                with Horizontal(classes="dlss-row"):
                                    with Vertical(classes="dlss-col", id="dlss-model-col"):
                                        yield Static("Modelo DLSS (CNN A–F / Transformer J–M)", classes="field-label")
                                        yield Select(DLSS_MODEL_CHOICES, value=13, id="dlss-model", allow_blank=False)
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Distância de visão", classes="field-label")
                                        yield Select(DLSS_DIST_CHOICES, value=-1, id="dlss-distance", allow_blank=False)
                                with Horizontal(classes="dlss-row"):
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Frame Generation (separado: Off / DLSS FG / FSR FI)", classes="field-label")
                                        yield Select(DLSS_FG_CHOICES, value="dlss", id="dlss-fg-provider", allow_blank=False)
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Multiplicador (DLSS FG 2x–6x)", classes="field-label")
                                        yield Select(DLSS_FRAME_CHOICES, value=1, id="dlss-frames", allow_blank=False)
                                with Horizontal(classes="toolbar"):
                                    yield Button("Aplicar INI", id="dlss-apply", compact=True, variant="primary")
                                    yield Button("No Driver NVIDIA", id="dlss-apply-driver", compact=True, variant="success")
                                    yield Button("In-Game Replace 4.5+", id="dlss-apply-replace", compact=True, variant="warning")
                                    yield Button("Desligar", id="dlss-clear", compact=True, variant="error")
                            yield Static(id="dlss-info")
                            with Vertical(id="box-drv-dlss45"):
                                yield Static("2. Aplicar no Driver NVIDIA (perfil oficial aion2.exe — sem alterar DLLs do jogo)", id="drv-heading")
                                with Horizontal(classes="dlss-row"):
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Modelo Super Resolution (Driver)", classes="field-label")
                                        yield Select(DRV_SR_CHOICES, value=-1, id="drv-sr-preset", allow_blank=False)
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Modelo Frame Generation (A/B/C)", classes="field-label")
                                        yield Select(DRV_FG_CHOICES, value=-1, id="drv-fg-preset", allow_blank=False)
                                with Horizontal(classes="toolbar"):
                                    yield Button("Aplicar no Driver", id="drv-apply", compact=True, variant="primary")
                                    yield Button("Atualizar leitura", id="drv-refresh", compact=True)
                                yield Static(Text("Driver NVIDIA (aion2.exe): abra esta aba para consultar.", style=MUTED), id="drv-status")
                            with Vertical(id="dlss-swap-box"):
                                yield Static("3. DLSS 4.5+ Swapper — In-Game Replace (DLL oficial, com backup)", id="dlss-swap-heading")
                                yield Static(
                                    "Troca somente DLLs oficiais do AION 2. O jogo precisa estar fechado; cada troca cria um backup .dlsss.",
                                    id="dlss-swap-hint",
                                )
                                with Horizontal(classes="dlss-row"):
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Escopo da troca", classes="field-label")
                                        yield Select(DLSS_SWAP_SCOPE_CHOICES, value="all", id="dlss-swap-scope", allow_blank=False)
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Upscaler (nvngx_dlss / dlssd)", classes="field-label")
                                        yield Select(DLSS_SWAP_BASE_CHOICES, value="keep", id="dlss-dll-version", allow_blank=False)
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Frame Gen (nvngx_dlssg)", classes="field-label")
                                        yield Select(DLSS_SWAP_BASE_CHOICES, value="keep", id="dlss-fg-dll-version", allow_blank=False)
                                with Horizontal(classes="toolbar"):
                                    yield Button("Replace última oficial", id="dlss-swap-latest", compact=True, variant="warning")
                                    yield Button("Carregar versões", id="dlss-swap-load", compact=True)
                                    yield Button("Replace selecionado", id="dlss-swap-apply", compact=True, variant="primary")
                                    yield Button("Restaurar .dlsss", id="dlss-swap-restore", compact=True)
                                yield Static(Text("Abra a aba para ler DLLs instaladas; Carregar versões consulta o manifesto oficial.", style=MUTED), id="dlss-swap-status")
                            with Vertical(id="fsr-swap-box"):
                                yield Static("AMD FSR 4.x Swapper oficial (GPUOpen signedbin | cuidado com NCGuard)", id="fsr-swap-heading")
                                yield Select(FSR_SWAP_CHOICES, value="v2.4.0", id="fsr-sdk-version", allow_blank=False)
                                with Horizontal(classes="toolbar"):
                                    yield Button("Atualizar DLLs FSR", id="fsr-swap-apply", compact=True, variant="warning")
                                    yield Button("Restaurar FSR original", id="fsr-swap-restore", compact=True)
                                yield Static(Text("FSR no jogo: abra esta aba para consultar.", style=MUTED), id="fsr-swap-status")
                            with Vertical(id="box-dlss5-neural"):
                                yield Static(
                                    "4. Preset neural DLSS 5 (NGX Feature 18 — separado de Super Resolution A–M, Ray Reconstruction e Frame Generation)",
                                    id="dlss5-neural-heading",
                                )
                                with Horizontal(classes="dlss-row"):
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Preset neural DLSS 5", classes="field-label")
                                        yield Select(
                                            DLSS5_NEURAL_PRESET_CHOICES,
                                            value="auto",
                                            id="dlss5-neural-preset",
                                            allow_blank=False,
                                        )
                                    with Vertical(classes="dlss-col"):
                                        yield Static("Método de aplicação", classes="field-label")
                                        yield Select(
                                            DLSS5_NEURAL_METHOD_CHOICES,
                                            value="driver",
                                            id="dlss5-neural-method",
                                            allow_blank=False,
                                        )
                                yield Static(id="dlss5-neural-desc")
                                yield Static(id="dlss5-neural-method-hint")
                                with Horizontal(classes="toolbar"):
                                    yield Button(
                                        "Aplicar preset neural",
                                        id="dlss5-neural-apply",
                                        compact=True,
                                        variant="primary",
                                        disabled=True,
                                    )
                                    yield Button(
                                        "Restaurar anterior",
                                        id="dlss5-neural-restore",
                                        compact=True,
                                        variant="warning",
                                        disabled=True,
                                    )
                                with Horizontal(classes="toolbar"):
                                    yield Button("Verificar compatibilidade", id="dlss5-neural-refresh", compact=True)
                                    yield Button("Baixar DLL (531 MiB)", id="dlss5-neural-download", compact=True)
                                yield Static(id="dlss5-neural-compat")
                                yield Static(
                                    Text(
                                        "Preset solicitado: nenhum nesta sessão | Estado no jogo: Não verificado",
                                        style=MUTED,
                                    ),
                                    id="dlss5-neural-result",
                                )
                    with TabPane("Diagnóstico [F3]", id="tab-diag"):
                        yield Static("Somente leitura: mostra DLLs carregadas (com o jogo aberto) e busca chaves nos .ini.", classes="tab-hint")
                        with Horizontal(classes="toolbar"):
                            yield Button("Ver DLLs do jogo aberto", id="diag-dlls", compact=True, variant="primary")
                            yield Button("Buscar chaves de combate (.ini)", id="diag-keys", compact=True)
                        yield DataTable(id="diag-table", cursor_type="row", zebra_stripes=True)
                    with TabPane("Avançado [F4]", id="tab-other"):
                        yield Static("Edição manual de outros arquivos .ini do jogo (faz backup automático antes de salvar).", classes="tab-hint")
                        with Horizontal(classes="toolbar"):
                            yield Select([("Selecione um .ini", -1)], value=-1, id="other-select", allow_blank=False)
                            yield Button("Editar chave", id="other-edit", compact=True, variant="primary", disabled=True)
                            yield Button("Restaurar backup", id="other-restore", compact=True, disabled=True)
                        yield DataTable(id="other-table", cursor_type="row", zebra_stripes=True)
                    with TabPane("Backups [F5]", id="tab-backups"):
                        yield Static("Se algo não ficar bom, selecione um backup abaixo e clique em Restaurar [R].", classes="tab-hint")
                        yield DataTable(id="backups-table", cursor_type="row", zebra_stripes=True)
                        with Horizontal(classes="toolbar"):
                            yield Button("Criar backup [B]", id="tab-backup-btn", compact=True, variant="primary")
                            yield Button("Restaurar selecionado [R]", id="tab-restore-btn", compact=True)
                        with Horizontal(classes="switch-row"):
                            yield Switch(id="ro-switch")
                            yield Static("Bloquear edição pelo jogo (somente leitura) [P]")
                    with TabPane("Dicas [F6]", id="tab-tips"):
                        with Horizontal(id="tips-pane"):
                            yield OptionList(*list(core.TIPS), id="tips-list")
                            with Vertical(id="tips-right"):
                                with Horizontal(id="tips-steam-bar"):
                                    yield Select(
                                        [(label, cmd) for _, label, cmd in core.STEAM_LAUNCH_PRESETS],
                                        value=core.STEAM_LAUNCH_PRESETS[0][2],
                                        id="steam-preset-select",
                                        allow_blank=False,
                                        compact=True,
                                    )
                                    yield Button("Copiar", id="tip-copy-steam", compact=True, variant="primary")
                                with Horizontal(id="tips-doc-bar"):
                                    yield Button("Copiar texto da dica", id="tip-copy-all", compact=True)
                                with VerticalScroll(id="tips-body-box"):
                                    yield Static(id="tips-body")
                    with TabPane("Windows [F7]", id="tab-windows"):
                        with Horizontal(classes="switch-row"):
                            yield Switch(id="win-focus-switch")
                            yield Static("Modo Turbo automático quando o AION 2 estiver em foco (energia máx. CPU + GPU)")
                        with Horizontal(classes="switch-row"):
                            yield Switch(value=False, id="win-hvci-switch")
                            yield Static("Desligar Isolamento de Núcleo / HVCI ao aplicar (só vale em CPU antiga sem MBEC; reduz proteção do kernel)")
                        with Horizontal(classes="switch-row"):
                            yield Switch(value=False, id="win-mitigations-switch")
                            yield Static("Desligar mitigações Spectre/Meltdown ao aplicar (+FPS em CPUs antigas)")
                        yield Static(id="win-focus-status")
                        with Horizontal(classes="toolbar"):
                            yield Button("Verificar PC", id="win-refresh", compact=True)
                            yield Button("Aplicar otimizações (com backup)", id="win-apply", compact=True, variant="primary")
                            yield Button("Desfazer (restaurar backup)", id="win-revert", compact=True, variant="error")
                        yield DataTable(id="win-table", cursor_type="row", zebra_stripes=True)
                    with TabPane("Live [F8]", id="tab-live"):
                        with Horizontal(classes="toolbar"):
                            yield Button("Configurar • F2", id="live-open-f2", compact=True)
                            yield Button("Controles", id="live-controls-toggle", compact=True)
                            yield Button("Recarregar INIs", id="live-reload", compact=True)
                        with VerticalScroll(id="live-dashboard"):
                            yield Static("Monitorando...", id="live-stats", classes="section-heading")
                            yield Static(id="live-f2")
                            with Vertical(id="live-ngx-box"):
                                yield Static("Tela do AION 2 (NGX ao vivo): aguardando leitura...", id="live-ngx-screen")
                            yield Static(id="live-summary")
                            yield Static(id="live-profile-status")
                            yield Static(id="live-result")
                            yield Static(id="live-detected")
                        with VerticalScroll(id="live-controls"):
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="live-focus")
                                yield Static("Turbo por foco CPU/GPU • mesmo serviço da F7, inicia com o Windows")
                            yield Static("Cores ao vivo • todas as telas do Windows", classes="section-heading")
                            with Horizontal(classes="dlss-row"):
                                for key, title, base in (("contrast", "Contraste", 100),
                                                         ("saturation", "Saturação", 100),
                                                         ("brightness", "Brilho", 0)):
                                    with Vertical(classes="dlss-col"):
                                        yield Static(title, classes="field-label")
                                        yield Select([(f"{base+i}%", base+i) for i in range(-20, 21, 5)],
                                                     value=base, allow_blank=False, id=f"live-{key}")
                            with Horizontal(classes="toolbar"):
                                yield Button("Aplicar cores", id="live-preview", compact=True, variant="primary")
                                yield Button("A/B • original", id="live-original", compact=True, disabled=True)
                                yield Button("Salvar cores", id="live-save", compact=True)
                            yield Static("CPU fraca / baixo IPC • próxima inicialização", classes="section-heading")
                            yield Static("Reduz carga gráfica ou ajusta streaming. Não altera o IPC físico da CPU.")
                            yield Select([
                                ("CPU fraca • Batata (menor detalhe)", "PT- Potato Mode/Potato Mode (Reddit)"),
                                ("Baixo IPC • Xeon/X99 (visão de jogadores mantida)", "LI- CPU Low IPC Tunning"),
                                ("Perfil selecionado na árvore", "tree"),
                                ("DLSS/FSR configurado na F2 (somente INI)", "f2"),
                            ], value="PT- Potato Mode/Potato Mode (Reddit)", allow_blank=False, id="live-target")
                            with Horizontal(classes="toolbar"):
                                yield Button("Aplicar ou agendar", id="live-apply", compact=True, variant="primary")
                                yield Button("Cancelar fila", id="live-cancel", compact=True, disabled=True)
                            yield Static("DLSS • INI na próxima abertura / driver pode exigir reinício", classes="section-heading")
                            config = self.mgr.state["dlss"] or {}
                            if "cpu" not in config:
                                config = dlss_profiles.defaults("dlss45_recommended")
                            rows = (
                                (("mode", "Resolução", DLSS_MODE_CHOICES, config["mode"]),
                                 ("model", "Modelo SR • INI e driver", DLSS_MODEL_CHOICES, config["model"])),
                                (("frames", "Multiplicador • INI", DLSS_FRAME_CHOICES, config["frames"]),
                                 ("fg", "Modelo FG • driver", DRV_FG_CHOICES, -1)),
                                (("reflex", "Reflex • INI", [("Off", 0), ("On", 1), ("On + Boost", 3)], config.get("reflex", 1)),
                                 ("sharpness", "Nitidez • INI", [(f"{n}%", n) for n in range(0, 101, 5)], config.get("sharpness", 50))),
                                (("cpu", "Carga CPU • INI", [("Normal", "normal"), ("Econômico", "eco"),
                                                           ("Extremo", "extreme")], config.get("cpu", "normal")),
                                 ("nr", "DLSS 5 Neural • driver", [("Manter", "keep"), *DLSS5_NEURAL_PRESET_CHOICES], "keep")),
                            )
                            for row in rows:
                                with Horizontal(classes="dlss-row"):
                                    for key, title, choices, value in row:
                                        with Vertical(classes="dlss-col"):
                                            yield Static(title, classes="field-label")
                                            yield Select(choices, value=value, id=f"live-{key}", allow_blank=False)
                            with Horizontal(classes="toolbar"):
                                yield Button("Aplicar INI F8", id="live-ini", compact=True, variant="primary")
                                yield Button("Driver NVIDIA", id="live-driver", compact=True)
                                yield Button("A → B", id="live-ab", compact=True)
                            with Horizontal(classes="toolbar"):
                                yield Button("Restaurar INI", id="live-undo", compact=True)
                                yield Button("Restaurar driver", id="live-undo-driver", compact=True)
                            yield Static("Troca rápida no Driver NVIDIA (ao vivo, 1 clique • alterne DLSS no jogo para ativar):", classes="field-label")
                            with Horizontal(classes="toolbar"):
                                yield Button("SR K", id="live-sr-k", compact=True)
                                yield Button("SR M", id="live-sr-m", compact=True)
                                yield Button("SR L", id="live-sr-l", compact=True)
                                yield Button("SR Rec.", id="live-sr-latest", compact=True)
                                yield Button("Pelo jogo", id="live-sr-app", compact=True)
                            yield Static("FG 2x–6x depende do hardware, driver e jogo. A/B alterna escolhas sem gravar.", id="live-feedback")
                            yield Static("Menu do AION 2 • Configurações → Gráficos → Otimizar", classes="section-heading")
                            yield Static("Para testar SR, grave o modelo no driver e alterne DLSS → outro upscaler → DLSS no jogo. Confira Alt+R. Para CPU, ajuste distância e combate em massa no menu.")
                            with Horizontal(classes="toolbar"):
                                yield Button("Liberar menu (INI)", id="live-native", compact=True)
                                yield Button("Medir CPU A/B", id="live-measure", compact=True)
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="live-dlss-hud")
                                yield Static("Indicador DLSS na tela (NVIDIA NGX • mostra preset K/M/L e resolução interna)")
                            yield Static(id="live-compare")
                            with Horizontal(classes="switch-row"):
                                yield Switch(value=True, id="live-auto")
                                yield Static("Auto Reload • sincronizar INIs e controles da F8")
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="live-watch-profile")
                                yield Static("Reaplicar perfil ativo ao editar a origem • com backup, só com jogo fechado")
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="live-keys")
                                yield Static("Ctrl+Alt: B cores • R reler INIs • T seleção A/B")
                            yield Button("Reaplicar perfil", id="live-reapply", compact=True)
                            yield Static(id="live-files")
                    if core.own_exe() is not None:
                        with TabPane("Segurança", id="tab-signature"):
                            yield Static(id="signature-text")
                            with Horizontal(classes="toolbar"):
                                yield Button("Instalar certificado", id="cert-install", compact=True, variant="primary")
                                yield Button("Remover certificado", id="cert-remove", compact=True, variant="error")
        yield Footer()

    def on_mount(self) -> None:
        diag = self.query_one("#diag-table", DataTable)
        diag.add_columns("Item / Arquivo", "Detalhes")
        other = self.query_one("#other-table", DataTable)
        other.add_columns("Seção", "Chave", "Valor")
        backups = self.query_one("#backups-table", DataTable)
        backups.add_columns("Arquivo", "Data / Hora", "Tipo")
        win_table = self.query_one("#win-table", DataTable)
        win_table.add_columns("Recurso Windows / Energia", "Estado atual")

        saved = self.mgr.state.get("live_colors")
        if isinstance(saved, dict):
            for key, base in (("contrast", 100), ("saturation", 100), ("brightness", 0)):
                if saved.get(key) in range(base - 20, base + 21, 5):
                    self.query_one(f"#live-{key}", Select).value = saved[key]
        self.query_one("#live-controls").display = False
        self._populate_tree()
        self._populate_options()
        self._populate_tips()
        self._sync_dlss_controls(self.mgr.state["dlss"] or dlss_profiles.defaults("balanced"))
        self._refresh_neural_ui()
        self._update_focus_boost_ui()
        self.set_interval(2.0, self._update_focus_boost_ui)
        self._refresh(refresh_heavy=True)
        if self.start_live:
            self.action_tab("tab-live")
            self._sync_live_dlss_hud()
            self._refresh_live_driver_state()
            self.call_after_refresh(self.query_one("#live-dashboard").focus)
        if self.first_message:
            self.notify(self.first_message)
        for problem in self.mgr.problems:
            self.notify(problem, severity="warning")
        self._start_signature_worker(prompt_first_run=True)
        self._start_update_check(silent=True)

    def _update_focus_boost_ui(self) -> None:
        if not self.is_running:
            return
        st = windows_optimizer.focus_boost_service_status()
        chip = self.query_one("#chip-boost", Static)
        if st["boost_active"]:
            chip.set_classes(["chip", "ok"])
            chip.update("Foco AION 2: BOOST ATIVO")
        elif st["running"]:
            chip.set_classes(["chip", "warn"])
            chip.update("Foco AION 2: ON (2º plano)")
        elif st["installed"]:
            chip.set_classes(["chip", "warn"])
            chip.update("Foco AION 2: Startup")
        else:
            chip.set_classes(["chip", "off"])
            chip.update("Foco AION 2: OFF")
        for selector in ("#win-focus-switch", "#live-focus"):
            sw = self.query_one(selector, Switch)
            with sw.prevent(Switch.Changed):
                sw.value = bool(st["running"] or st["installed"])
        self._live_tick()
        detail = st["status"]
        if st["running"]:
            detail = f"{detail} | PID {st['pid']} | Startup: {'Sim' if st['installed'] else 'Não'}"
        elif st["installed"]:
            detail = "Registrado no Startup, mas o processo em 2º plano está parado (desligue e ligue para iniciar)."
        self.query_one("#win-focus-status", Static).update(
            Text(f"Monitor de Foco: {detail}",
                 style=GREEN if st["boost_active"] else (TEAL if st["running"] else MUTED))
        )

    def _refresh_windows_diag(self) -> None:
        table = self.query_one("#win-table", DataTable)
        table.clear()
        table.add_row("Verificando...", "Consultando planos de energia, GPU NVIDIA e Windows...")

        def work() -> None:
            try:
                rows = windows_optimizer.inspect_windows()
            except Exception as error:
                rows = [("Erro", str(error))]
            self.call_from_thread(self._apply_windows_diag, rows)

        self.run_worker(work, thread=True, exclusive=True)

    def _apply_windows_diag(self, rows: list[tuple[str, str]]) -> None:
        if not self.is_running:
            return
        table = self.query_one("#win-table", DataTable)
        table.clear()
        for item, value in rows:
            table.add_row(item, value)
        self._win_dirty = False

    def _populate_tree(self) -> None:
        tree = self.query_one("#profiles", Tree)
        tree.root.expand()
        tree.show_root = False
        levels = {core.level_key(d): d for d in core.level_dirs(self.mgr.root)}

        def add_dir(parent, folder: Path) -> None:
            rel = folder.relative_to(self.mgr.root).as_posix()
            if core.find_engine_ini(folder) is not None:
                parent.add_leaf(folder.name, data=rel)
                return
            node = parent.add(folder.name, data=rel, expand=False)
            for child in core.subdirs(folder):
                add_dir(node, child)

        for group_title, keys in PROFILE_GROUPS:
            group_levels = [levels[k] for k in keys if k in levels]
            if not group_levels:
                continue
            expand = not group_title.startswith("Perfis Clássicos")
            group_node = tree.root.add(group_title, data=None, expand=expand)
            for level in group_levels:
                add_dir(group_node, level)

    def _show_tip(self, title: str) -> None:
        self.selected_tip_title = title
        self.query_one("#tips-body", Static).update(
            Text.assemble((title + "\n\n", f"bold {TEAL}"), (core.TIPS[title], INK)))
        self.query_one("#tips-steam-bar").display = (title == "Steam Launch Options")

    def _populate_tips(self) -> None:
        titles = list(core.TIPS)
        if titles:
            self.query_one("#tips-list", OptionList).highlighted = 0
            self._show_tip(titles[0])

    def _copy_text(self, text: str, label: str) -> None:
        if not text:
            return
        self.copy_to_clipboard(text)
        native_ok = core.copy_to_clipboard(text)
        where = "área de transferência" if native_ok else "terminal"
        self.notify(f"{label} copiado para a {where}: {_shorten_left(text, 56)}")

    def _visible_options(self) -> list[core.Option]:
        active = set(self.mgr.state["options"])
        if self._show_advanced_options:
            return list(self.mgr.options)
        return [opt for opt in self.mgr.options if opt.key not in ADVANCED_OPTION_KEYS or opt.key in active]

    def _populate_options(self) -> None:
        opt_list = self.query_one("#options", SelectionList)
        active = set(self.mgr.state["options"])
        visible = self._visible_options()
        with opt_list.prevent(SelectionList.SelectedChanged, SelectionList.SelectionHighlighted):
            opt_list.clear_options()
            for opt in visible:
                opt_list.add_option(Selection(f"[{opt.key}] {opt.label}", opt.key, opt.key in active))
            if visible:
                opt_list.highlighted = 0
                self.query_one("#option-help", Static).update(_describe_option(visible[0]))

    @on(Switch.Changed, "#opt-advanced-switch")
    def on_opt_advanced_toggled(self, event: Switch.Changed) -> None:
        self._show_advanced_options = bool(event.value)
        self._populate_options()
        self._apply_family_visibility()

    def _apply_family_visibility(self) -> None:
        fam = self._upscaler_family
        only_neural = (fam == "dlss5_neural")
        show_dlss_tools = fam in ("all", "dlss45", "dlss")
        show_fsr_swap = self._show_advanced_options and fam in ("all", "fsr")
        show_neural_box = fam in ("all", "dlss5_neural")
        self.query_one("#box-engine-upscaler").display = not only_neural
        self.query_one("#dlss-info").display = not only_neural
        self.query_one("#dlss-model-col").display = fam not in ("fsr", "dlss5_neural")
        self.query_one("#dlss-apply-driver").display = fam not in ("fsr", "dlss5_neural")
        self.query_one("#dlss-apply-replace").display = fam not in ("fsr", "dlss5_neural")
        self.query_one("#box-drv-dlss45").display = show_dlss_tools
        self.query_one("#dlss-swap-box").display = show_dlss_tools
        self.query_one("#fsr-swap-box").display = show_fsr_swap
        self.query_one("#box-dlss5-neural").display = show_neural_box
        headings = {
            "all": "1. Upscaler & Frame Generation no Jogo (Engine.ini / UE 5.3; sem injeção)",
            "dlss45": "DLSS 4.5 — Recomendado: K em DLAA/Quality/Balanced, M em Performance, L em Ultra Performance",
            "dlss": "DLSS Clássico / CNN (Modelos A–F & Perfis do Jogo)",
            "fsr": "AMD FSR 3.1 & FSR 4.x (FidelityFX + FI 2x ou Híbrido DLSS FG)",
        }
        if fam in headings:
            self.query_one("#engine-upscaler-heading", Static).update(headings[fam])
        for key, btn_id in (
            ("all", "#fam-all"),
            ("dlss45", "#fam-dlss45"),
            ("dlss", "#fam-dlss"),
            ("fsr", "#fam-fsr"),
            ("dlss5_neural", "#fam-dlss5-neural"),
        ):
            btn = self.query_one(btn_id, Button)
            btn.variant = "primary" if fam == key else "default"

    def _set_upscaler_family(self, family: str) -> None:
        self._upscaler_family = family
        self._apply_family_visibility()
        if family in ("dlss", "dlss45", "fsr"):
            allowed = dlss_profiles.FAMILY_PRESET_KEYS[family]
            cur_preset = self.query_one("#dlss-preset", Select).value
            target_preset = cur_preset if cur_preset in allowed else allowed[0]
            cfg = dict(self.mgr.state["dlss"]) if (
                isinstance(self.mgr.state["dlss"], dict)
                and self.mgr.state["dlss"].get("profile") == target_preset
            ) else dlss_profiles.defaults(target_preset)
            self._sync_dlss_controls(cfg)
        elif family == "all":
            cur_cfg = self.mgr.state["dlss"] if isinstance(self.mgr.state["dlss"], dict) else dlss_profiles.defaults(
                str(self.query_one("#dlss-preset", Select).value)
            )
            self._sync_dlss_controls(cur_cfg)

    @on(Button.Pressed, "#fam-all")
    def on_fam_all(self) -> None:
        self._set_upscaler_family("all")

    @on(Button.Pressed, "#fam-dlss45")
    def on_fam_dlss45(self) -> None:
        self._set_upscaler_family("dlss45")

    @on(Button.Pressed, "#fam-dlss")
    def on_fam_dlss(self) -> None:
        self._set_upscaler_family("dlss")

    @on(Button.Pressed, "#fam-fsr")
    def on_fam_fsr(self) -> None:
        self._set_upscaler_family("fsr")

    @on(Button.Pressed, "#fam-dlss5-neural")
    def on_fam_dlss5_neural(self) -> None:
        self._set_upscaler_family("dlss5_neural")

    def _sync_options(self, opts: list[str]) -> None:
        opt_list = self.query_one("#options", SelectionList)
        target = set(opts)
        shown_keys = {opt.key for opt in self._visible_options()}
        current = set(opt_list.selected)
        if not target.issubset({opt.key for opt in self.mgr.options if opt.key in shown_keys}):
            self._populate_options()
            return
        if target == current:
            return
        with opt_list.prevent(SelectionList.SelectedChanged):
            for key in current - target:
                opt_list.deselect(key)
            for key in target - current:
                opt_list.select(key)

    def _sync_dlss_controls(self, config: dict) -> None:
        fg = dlss_profiles.resolve_fg(config)
        preset_sel = self.query_one("#dlss-preset", Select)
        fam = self._upscaler_family
        if fam in ("dlss", "dlss45", "fsr"):
            preset_keys = list(dlss_profiles.FAMILY_PRESET_KEYS[fam])
        else:
            preset_keys = list(DLSS_UI_PRESET_KEYS)
        if config["profile"] in dlss_profiles.PRESETS and config["profile"] not in preset_keys:
            preset_keys.append(config["profile"])
        preset_choices = [(dlss_profiles.PRESETS[k], k) for k in preset_keys]
        with preset_sel.prevent(Select.Changed):
            preset_sel.set_options(preset_choices)

        model_sel = self.query_one("#dlss-model", Select)
        if fam == "dlss":
            model_codes = list(dlss_profiles.CNN_MODEL_CODES)
        elif fam == "dlss45":
            model_codes = list(dlss_profiles.TRANSFORMER_MODEL_CODES)
        else:
            model_codes = list(dlss_profiles.MODELS.keys())
        if config["model"] in dlss_profiles.MODELS and config["model"] not in model_codes:
            model_codes.append(config["model"])
        model_choices = [
            (f"{dlss_profiles.MODELS[c]} ({c})" if c > 0 else dlss_profiles.MODELS[c], c)
            for c in model_codes
        ]
        with model_sel.prevent(Select.Changed):
            model_sel.set_options(model_choices)

        pairs = (
            ("#dlss-preset", config["profile"]),
            ("#dlss-mode", config["mode"]),
            ("#dlss-model", config["model"]),
            ("#dlss-fg-provider", fg),
            ("#dlss-frames", config["frames"]),
            ("#dlss-distance", -1 if config["distance"] is None else config["distance"]),
        )
        for selector, value in pairs:
            sel = self.query_one(selector, Select)
            with sel.prevent(Select.Changed):
                sel.value = value
        self.query_one("#dlss-frames", Select).disabled = (fg != "dlss")
        self.query_one("#dlss-model", Select).disabled = (config["profile"] in dlss_profiles.FSR_DEFAULTS)

    def _refresh_backups(self) -> None:
        table = self.query_one("#backups-table", DataTable)
        table.clear()
        self.backup_rows = self.mgr.list_backups()
        for path in self.backup_rows:
            when = datetime.fromtimestamp(path.stat().st_mtime).strftime("%d/%m/%Y %H:%M:%S")
            kind = "ORIGINAL" if path == self.mgr.original else ("auto" if "-auto" in path.name else "manual")
            table.add_row(path.name, when, kind)
        self._backups_dirty = False

    def _refresh(self, *, refresh_heavy: bool = True) -> None:
        # Header chips & GPU
        try:
            game = core.running_game_process()
            game_err = None
        except OSError as error:
            game, game_err = None, str(error)
        chip_game = self.query_one("#chip-game", Static)
        chip_game.set_classes(["chip", "bad" if (game or game_err) else "ok"])
        chip_game.update(f"Jogo: ABERTO ({game})" if game else ("Jogo: erro ao verificar" if game_err else "Jogo: fechado"))

        chip_ro = self.query_one("#chip-ro", Static)
        chip_ro.set_classes(["chip", "warn" if self.mgr.readonly else "off"])
        chip_ro.update("Somente leitura: ON" if self.mgr.readonly else "Somente leitura: OFF")
        ro_switch = self.query_one("#ro-switch", Switch)
        with ro_switch.prevent(Switch.Changed):
            ro_switch.value = self.mgr.readonly

        dlss = self.mgr.state["dlss"]
        chip_dlss = self.query_one("#chip-dlss", Static)
        chip_dlss.set_classes(["chip", "ok" if dlss else "off"])
        dlss_label = dlss_profiles.PRESETS.get(dlss["profile"], "ativo") if isinstance(dlss, dict) else "desligado"
        chip_dlss.update(f"Upscaler: {dlss_label.split(':', 1)[0]}")

        gpu_text = ("Memória: original (N)" if "N" in self.mgr.state["options"]
                    else f"{self.mgr.gpu.name} ({self.mgr.gpu.memory_mb / 1024:.0f} GB)"
                    if self.mgr.gpu else f"VRAM teto {core.MAX_GPU_MEMORY_PERCENT}%")
        self.query_one("#gpu-bar", Static).update(gpu_text)

        # Current status card
        profile_name = core.pretty_profile(self.mgr.state["profile"])
        opts = self.mgr.state["options"]
        warnings = []
        if self.mgr.changed_outside:
            warnings.append("Engine.ini mudou fora do programa.")
        if (self.mgr.state["profile"] or "").startswith(("7-", "W-")) and "T" in opts:
            warnings.append("T reduz a distância do perfil ativo.")
        summary = Text.assemble(
            ("Perfil instalado: ", MUTED),
            (profile_name, f"bold {GREEN}" if self.mgr.state["profile"] else MUTED),
            ("\nOpções extras: ", MUTED),
            (", ".join(opts) if opts else "nenhuma", TEAL if opts else MUTED),
        )
        if warnings:
            summary.append("\n" + " ".join(warnings), style=YELLOW)
        self.query_one("#current-text", Static).update(summary)

        self._sync_options(opts)
        if isinstance(dlss, dict):
            fg_key = dlss_profiles.resolve_fg(dlss)
            fg_txt = ("desligado" if fg_key == "none"
                      else "FSR FI 2x" if fg_key == "fsr"
                      else f"DLSS FG {dlss.get('frames', 1) + 1}x")
            info_text = Text(
                f"Configurado: {dlss_label}  |  FG: {fg_txt}\n"
                "Reconstrução de raios: Não compatível no AION 2  |  Modelo FG (A/B/C): NVIDIA App",
                style=TEAL,
            )
        else:
            info_text = Text(
                "Camada DLSS / FSR + FG: desligada\n"
                "Reconstrução de raios: Não compatível no AION 2  |  Modelo FG (A/B/C): NVIDIA App",
                style=MUTED,
            )
        self.query_one("#dlss-info", Static).update(info_text)

        if refresh_heavy:
            self._backups_dirty = True
            self._other_dirty = True
        active = self.query_one("#tabs", TabbedContent).active
        if active == "tab-backups" and self._backups_dirty:
            self._refresh_backups()
        elif active == "tab-other" and self._other_dirty:
            self._refresh_other_files()

    def _refresh_other_files(self) -> None:
        self.other_files = sibling_ini.list_files(self.mgr.ini)
        sel = self.query_one("#other-select", Select)
        options = [(p.name, i) for i, p in enumerate(self.other_files)] if self.other_files else [("Nenhum outro .ini", -1)]
        with sel.prevent(Select.Changed):
            sel.set_options(options)
            sel.value = 0 if self.other_files else -1
        self._load_other_entries()
        self._other_dirty = False

    def _load_other_entries(self) -> None:
        idx = self.query_one("#other-select", Select).value
        table = self.query_one("#other-table", DataTable)
        table.clear()
        self.other_rows = []
        valid = isinstance(idx, int) and 0 <= idx < len(self.other_files)
        self.query_one("#other-edit", Button).disabled = not valid
        self.query_one("#other-restore", Button).disabled = not valid
        if not valid:
            return
        path = self.other_files[idx]
        try:
            self.other_snapshot = path.read_bytes()
            self.other_rows = sibling_ini.entries(self.mgr.ini, path)
            for section, key, value in self.other_rows:
                table.add_row(section, key, value)
        except (OSError, ValueError) as error:
            self.notify(str(error), severity="error")

    def _start_signature_worker(self, *, prompt_first_run: bool = False) -> None:
        exe = core.own_exe()
        if exe is None:
            return
        self.query_one("#signature-text", Static).update(Text("Verificando assinatura...", style=MUTED))

        def work() -> None:
            try:
                sig = core.read_signature(exe)
                err = None
            except OSError as error:
                sig, err = None, str(error)
            self.call_from_thread(self._apply_signature_result, exe, sig, err, prompt_first_run)

        self.run_worker(work, thread=True, exclusive=True)

    def _apply_signature_result(self, exe: Path, sig: core.ExeSignature | None, err: str | None,
                                prompt_first_run: bool) -> None:
        self._sig_loaded = True
        if err is not None or sig is None:
            self.query_one("#signature-text", Static).update(Text(f"Erro: {err}", style=RED))
            return
        self.signature = sig
        lines = [
            f"Assinatura: {sig.status}",
            f"Assinante: {sig.subject}",
            f"Carimbo DigiCert: {'sim' if sig.timestamped else 'não'}",
        ]
        self.query_one("#signature-text", Static).update(Text("\n".join(lines), style=INK))
        if prompt_first_run and sig.status not in ("Valid", "NotSigned", "HashMismatch"):
            exe_hash = core.sha256(exe)
            if self.mgr.state["sign_asked"] != exe_hash:
                def on_confirm(install: bool | None) -> None:
                    self.mgr.state["sign_asked"] = exe_hash
                    self.mgr.save_state()
                    if install:
                        try:
                            core.change_trust(exe, "install")
                            self.notify("Certificado instalado neste usuário.")
                            self._start_signature_worker(prompt_first_run=False)
                        except OSError as error:
                            self.notify(str(error), severity="error")

                self.push_screen(
                    ConfirmScreen("Assinatura do executável",
                                  f"Assinante: {sig.subject}\nInstalar certificado confiável neste usuário?",
                                  "Instalar", "Mais tarde"),
                    on_confirm,
                )

    def _run_action(self, fn) -> None:
        try:
            msg = fn()
            if msg:
                self.notify(msg)
        except (OSError, ValueError, RuntimeError, core.GameRunning) as error:
            self.notify(str(error), severity="error")
        finally:
            self._refresh()

    # -- eventos e ações
    def get_system_commands(self, screen: Screen) -> Iterable[SystemCommand]:
        yield SystemCommand("Theme", "Alterar tema da interface", self.action_change_theme)
        yield SystemCommand("Atualizar (OTA)", "Verificar e baixar a última release do GitHub", self.action_check_update)
        yield SystemCommand("Quit", "Sair do Astral Vision", self.action_quit)
        if screen.maximized is not None:
            yield SystemCommand("Minimize", "Restaurar tamanho do painel", screen.action_minimize)
        elif screen.focused is not None and screen.focused.allow_maximize:
            yield SystemCommand("Maximize", "Maximizar painel focado", screen.action_maximize)
        yield SystemCommand("Screenshot", "Salvar captura SVG da tela atual",
                            lambda: self.set_timer(0.1, self.deliver_screenshot))

    def action_tab(self, tab_id: str) -> None:
        tabs = self.query_one("#tabs", TabbedContent)
        tabs.query_one(Tabs).focus()
        tabs.active = tab_id

    @on(TabbedContent.TabActivated, "#tabs")
    def on_tab_activated(self, event: TabbedContent.TabActivated) -> None:
        if event.pane.id == "tab-dlss" and not self._swap_scanned:
            self._start_swap_scan()
        elif event.pane.id == "tab-backups" and self._backups_dirty:
            self._refresh_backups()
        elif event.pane.id == "tab-other" and self._other_dirty:
            self._refresh_other_files()
        elif event.pane.id == "tab-live":
            self._cpu_sample = None
            self._show_live_panel(False)
            self._sync_live_f2()
            self._sync_live_dlss_hud()
            self._driver_refresh_at = 0.0
            self._reload_live_ini()
            self._live_tick()
        elif event.pane.id == "tab-windows" and self._win_dirty:
            self._refresh_windows_diag()
        elif event.pane.id == "tab-signature" and not self._sig_loaded:
            self._start_signature_worker(prompt_first_run=False)

    @on(Button.Pressed, "#live-open-f2")
    def _open_live_f2(self) -> None:
        self.action_tab("tab-dlss")

    @on(Button.Pressed, "#live-controls-toggle")
    def _toggle_live_panel(self) -> None:
        self._show_live_panel(not self.query_one("#live-controls").display)

    def _show_live_panel(self, controls: bool) -> None:
        self.query_one("#live-controls").display = controls
        self.query_one("#live-dashboard").display = not controls
        self.query_one("#live-controls-toggle", Button).label = "Voltar ao painel" if controls else "Controles"

    def _sync_live_f2(self) -> None:
        cfg = self._collect_dlss_ui_config()
        sr, fg = self._selected_driver_presets()
        nr = self.query_one("#dlss5-neural-preset", Select).value
        selection = (cfg, sr, fg, nr, self._upscaler_family)
        if selection == self._last_f2:
            return
        self._last_f2 = selection
        fsr = cfg["profile"] in dlss_profiles.FSR_DEFAULTS
        model = "FSR" if fsr else dlss_profiles.MODELS[cfg["model"]]
        generation = {"none": "Off", "fsr": "FSR FI", "dlss": f"DLSS {cfg['frames'] + 1}x"}[cfg["fg"]]
        self.query_one("#live-f2", Static).update(Text(
            f"F2 • {dlss_profiles.PRESETS[cfg['profile']]}\n"
            f"{dlss_profiles.MODE_LABELS[cfg['mode']]}  |  SR {model}  |  FG {generation}\n"
            f"Driver selecionado: SR {nvidia_drs.SR_PRESET_LABELS[sr]} • FG {nvidia_drs.FG_PRESET_LABELS[fg]}"
            f" • NR {dlss5_neural.NEURAL_PRESETS[nr].label}"))
        if self._upscaler_family == "dlss5_neural":
            self.query_one("#live-nr", Select).value = nr
        elif not fsr and cfg["fg"] != "fsr":
            for key in ("mode", "model", "frames"):
                self.query_one(f"#live-{key}", Select).value = cfg[key]
            self.query_one("#live-fg", Select).value = fg
        self._show_live_detection()

    def _live_tick(self) -> None:
        visible = self.query_one("#tabs", TabbedContent).active == "tab-live"
        if self.query_one("#live-auto", Switch).value and self._ini_stamp is not None:
            self._reload_live_ini(auto=True)
        if not visible and self._measuring:
            self._stop_measure()
        watching = self.query_one("#live-watch-profile", Switch).value
        if not visible and not self._live_pending and not watching:
            return
        try:
            game = core.running_game_process()
        except OSError as error:
            if self._measuring:
                self._stop_measure()
            self.query_one("#live-stats", Static).update(Text(f"Estado do jogo desconhecido: {error}"))
            return
        if visible:
            if time.monotonic() >= self._driver_refresh_at:
                self._driver_refresh_at = time.monotonic() + 5
                try:
                    self._refresh_live_driver_state()
                except (OSError, RuntimeError, ValueError):
                    self._live_drv_state = None
            load = "medindo..."
            try:
                idle, total = windows_optimizer.cpu_times()
                if self._cpu_sample and total > self._cpu_sample[1]:
                    ratio = (idle - self._cpu_sample[0]) / (total - self._cpu_sample[1])
                    load = f"{100 * (1 - ratio):.0f}%"
                    if game and self._measuring:
                        samples = self._live_samples[self._live_slot]
                        samples.append(100 * (1 - ratio))
                        self._show_live_samples()
                        if len(samples) == 5:
                            self._stop_measure()
                self._cpu_sample = idle, total
            except OSError:
                load = "indisponível"
                if self._measuring:
                    self._stop_measure()
            self.query_one("#live-stats", Static).update(Text(
                f"AION 2: {game or 'fechado'}   |   CPU do sistema: {load}   |   Atualização: 2 s"))
            if game:
                self._start_ngx_screen_read(game)
            else:
                self._last_ngx_reading = None
                self._ngx_reading_stale = False
                self._update_ngx_screen_panel(None)
        elif not game:
            self._last_ngx_reading = None
            self._ngx_reading_stale = False
        if self._measuring and not game:
            self._stop_measure()
        if watching and not self._live_pending and not isinstance(self.screen, ModalScreen):
            self._check_profile_source(game)
        if not game and self._live_pending and not isinstance(self.screen, ModalScreen):
            label, target = self._live_pending
            self._live_pending = None
            self.query_one("#live-cancel", Button).disabled = True
            try:
                core.require_game_closed()
                self.mgr.ensure_original()
                self.mgr.backup_now("-live")
                if isinstance(target, dict):
                    self.mgr.set_dlss(target)
                    self._sync_dlss_controls(target)
                    self._sync_live_f2()
                else:
                    self.mgr.apply(target, list(self.mgr.state["options"]), clean_ultra=True)
            except (OSError, ValueError, RuntimeError, core.GameRunning) as error:
                message = f"Não aplicado: {error}"
                self.notify(message, severity="error")
            else:
                message = f"Gravado: {label}. Abra o jogo para testar."
                self.notify(message)
            self.query_one("#live-result", Static).update(Text(message))
            self.query_one("#live-feedback", Static).update(Text(message))
            self._refresh()
            self._profile_source = None
            self._reload_live_ini()

    @on(Button.Pressed, "#live-reapply")
    def _reapply_profile(self) -> None:
        profile = self.mgr.state["profile"]
        if not profile:
            self.notify("Instale um perfil na árvore primeiro.", severity="warning")
            return
        self._confirm_live(core.pretty_profile(profile), profile, "Relê os arquivos de origem do perfil ativo e gera os INIs com backup.")

    @on(Switch.Changed, "#live-watch-profile")
    def _watch_profile(self, event: Switch.Changed) -> None:
        self._profile_source = self._profile_change = None
        if event.value:
            self._live_tick()
        else:
            self.query_one("#live-profile-status", Static).update("Monitor de perfil desligado.")

    def _check_profile_source(self, game: str | None) -> None:
        status = self.query_one("#live-profile-status", Static)
        profile = self.mgr.state["profile"]
        if not profile:
            self._profile_source = None
            status.update("Sem perfil instalado. Selecione uma variante na árvore.")
            return
        folder = self.mgr.root / profile
        names = (core.INI_NAME, *core.profile_bundle.FILES)
        try:
            source = (profile, *(core.sha256(folder / name) for name in names))
            if not source[1] or not (folder / core.INI_NAME).stat().st_size:
                raise ValueError("Engine.ini do perfil ausente ou vazio.")
            if not self._profile_source or self._profile_source[0] != profile:
                self._profile_dest = tuple(core.sha256(self.mgr.dir / name) for name in names)
                self._profile_source = source
                self._profile_change = None
                status.update(Text(f"Monitorando: {folder}"))
                return
            if source == self._profile_source:
                if self._profile_change:
                    status.update(Text(f"Monitorando: {folder}"))
                self._profile_change = None
                return
            if source != self._profile_change:
                self._profile_change = source
                status.update("Perfil alterado. Aguardando a gravação terminar…")
                return
            if game:
                status.update("Perfil alterado. Aguardando o AION 2 fechar. Desligue o monitor para cancelar.")
                return
            if any(old and not new for old, new in zip(self._profile_source[2:], source[2:])):
                raise ValueError("INI complementar removido. Confira a origem.")
            if not any(core.line_key(line) for line in core.read_text(folder / core.INI_NAME).splitlines()):
                raise ValueError("Perfil sem configurações válidas.")
            dest = tuple(core.sha256(self.mgr.dir / name) for name in names)
            if dest != self._profile_dest or dest[0] != self.mgr.state["last_sha"]:
                raise ValueError("Os INIs de destino mudaram. Confira antes de usar Reaplicar perfil.")
            core.require_game_closed()
            self.mgr.backup_now("-live")
            self.mgr.apply(profile, list(self.mgr.state["options"]), preserve_upscaler=True)
            self._profile_source = source
            self._profile_change = None
            self._profile_dest = tuple(core.sha256(self.mgr.dir / name) for name in names)
            status.update(Text(f"Perfil reaplicado às {datetime.now():%H:%M:%S}: {profile}"))
            self._reload_live_ini()
            self._refresh()
        except (OSError, ValueError, RuntimeError, core.GameRunning) as error:
            self._profile_change = None
            status.update(Text(f"Recarga suspensa: {error}", style=YELLOW))
            with self.query_one("#live-watch-profile", Switch).prevent(Switch.Changed):
                self.query_one("#live-watch-profile", Switch).value = False

    def _sync_live_disk(self, detected, force) -> None:
        previous = self._disk_values or {}
        def controls(values):
            engine = {k: v for (file, k), v in values.items() if file == self.mgr.ini.name}
            result = {}
            for key, field, allowed in (
                ("r.ngx.dlss.preset", "model", range(16)),
                ("t.streamline.reflex.mode", "reflex", (0, 1, 3)),
                ("r.streamline.dlssg.framestogenerate", "frames", range(1, 6)),
            ):
                if key in engine and engine[key] in map(str, allowed):
                    result[field] = int(engine[key])
            if engine.get("r.streamline.dlssg.enable") == "0":
                result["frames"] = 0
            scale = engine.get("r.screenpercentage") or values.get(("GameUserSettings.ini", "sg.resolutionquality"))
            try:
                for mode, value in dlss_profiles.MODE_SCALES.items():
                    if abs(float(scale or 0) - float(value)) < 0.01:
                        result["mode"] = mode
                sharp = float(engine.get("r.tonemapper.sharpen", "-1")) * 100
                if 0 <= sharp <= 100 and round(sharp) % 5 == 0:
                    result["sharpness"] = round(sharp)
            except ValueError:
                pass
            for cpu, lines in dlss_profiles.LIVE_CPU.items():
                if lines and all(engine.get(core.line_key(line)) == line.partition("=")[2] for line in lines):
                    result["cpu"] = cpu
            return result

        old = controls(previous)
        current = controls(detected)
        defaults = dict(model=-1, mode="game", frames=0, reflex=1, sharpness=0, cpu="normal")
        for field in old.keys() | current.keys():
            control = self.query_one(f"#live-{field}", Select)
            if force or (old.get(field) != current.get(field) and
                         (field not in old or control.value == old[field])):
                control.value = current.get(field, defaults[field])

    @on(Button.Pressed, "#live-reload")
    def _manual_reload(self) -> None:
        self._reload_live_ini(force=True)

    def _reload_live_ini(self, *, auto=False, force=False) -> None:
        files = (self.mgr.ini, self.mgr.dir / "GameUserSettings.ini", self.mgr.dir / "Scalability.ini")
        panel = self.query_one("#live-files", Static)
        try:
            stamp = []
            for path in files:
                try:
                    stat = path.stat()
                    stamp.append((stat.st_mtime_ns, stat.st_size))
                except FileNotFoundError:
                    stamp.append(None)
            if auto and stamp == self._ini_stamp:
                return
            lines = []
            detected = {}
            for path, info in zip(files, stamp):
                if info is None:
                    lines.append(f"{path.name}: ausente")
                    continue
                values = {}
                for section in core.parse_ini(core.read_text(path)):
                    if (section.name or "").lower() == "defaultscalabilitygroups":
                        continue
                    for line in section.lines:
                        key = core.line_key(line)
                        if key and (key.startswith("sg.") or key in dlss_profiles.NATIVE_KEYS
                                    or key in dlss_profiles.NATIVE_PRESETS or key in {
                                        "r.tonemapper.sharpen", "frameratelimit", "resolutionsizex",
                                        "resolutionsizey", "busedynamicresolution", "fullscreenmode",
                                    }):
                            values[key] = line.strip()[:90]
                            detected[path.name, key] = line.partition("=")[2].strip()[:60]
                lines.append(f"{path.name} ({info[1]} B): " + " | ".join(values.values()))
            if self._disk_values is not None and detected != self._disk_values:
                changes = [
                    f"{file}: {key} {self._disk_values.get((file, key), '—')} → {detected.get((file, key), '—')}"
                    for file, key in sorted(detected.keys() | self._disk_values.keys())
                    if detected.get((file, key)) != self._disk_values.get((file, key))
                ]
                self.query_one("#live-detected", Static).update(Text("Alterações no disco:\n" + "\n".join(changes)))
            self._sync_live_disk(detected, force or self._disk_values is None)
            self._disk_values = detected
            self._show_live_detection()
            self._ini_stamp = stamp
            self._other_dirty = True
            panel.update(Text(datetime.now().strftime("Disco %H:%M:%S • não confirma execução\n") + "\n".join(lines)))
        except (OSError, UnicodeError) as error:
            panel.update(Text(f"Falha na leitura: {error}", style=RED))
            self.query_one("#live-summary", Static).update("Leitura indisponível. Últimos dados podem estar desatualizados.")

    def _sync_live_dlss_hud(self) -> None:
        sw = self.query_one("#live-dlss-hud", Switch)
        with sw.prevent(Switch.Changed):
            sw.value = nvidia_drs.get_dlss_indicator()

    def _refresh_live_driver_state(self) -> None:
        app_name = self._neural_env.drs_app if self._neural_env else "aion2.exe"
        self._live_drv_state = nvidia_drs.get_aion2_dlss_profile(app_name=app_name)
        self._driver_refresh_at = time.monotonic() + 5
        self._show_live_detection()

    @on(Switch.Changed, "#live-dlss-hud")
    def _toggle_live_dlss_hud(self, event: Switch.Changed) -> None:
        want = bool(event.value)
        try:
            nvidia_drs.set_dlss_indicator(want)
        except PermissionError as error:
            with event.switch.prevent(Switch.Changed):
                event.switch.value = not want
            self.notify(f"Requer Administrador para alterar o indicador DLSS: {error}", severity="error")
            return
        except (OSError, RuntimeError) as error:
            with event.switch.prevent(Switch.Changed):
                event.switch.value = not want
            self.notify(f"Erro ao alterar indicador DLSS: {error}", severity="error")
            return
        self._show_live_detection()
        self._live_tick()
        state_lbl = "ligado" if want else "desligado"
        self.notify(
            f"Indicador DLSS {state_lbl}. Alterne DLSS no menu do jogo (ou reinicie) para atualizar na tela."
        )

    def _update_ngx_screen_panel(self, game_running: str | None) -> None:
        hud_on = bool(self.query_one("#live-dlss-hud", Switch).value)
        text = ngx_overlay_reader.format_live_box(
            self._last_ngx_reading,
            game_running=game_running,
            hud_enabled=hud_on,
            stale=self._ngx_reading_stale,
        )
        style = (
            TEAL if (self._last_ngx_reading and not self._ngx_reading_stale)
            else YELLOW if self._last_ngx_reading
            else MUTED
        )
        self.query_one("#live-ngx-screen", Static).update(Text(text, style=style))

    def _start_ngx_screen_read(self, game_running: str) -> None:
        if self._ngx_scan_busy:
            return
        hud_on = bool(self.query_one("#live-dlss-hud", Switch).value)
        if not hud_on:
            self._last_ngx_reading = None
            self._ngx_reading_stale = False
            self._update_ngx_screen_panel(game_running)
            return
        self._ngx_scan_busy = True

        def work() -> None:
            try:
                reading = ngx_overlay_reader.read_live_overlay()
            except OSError:
                reading = None
            if self.is_running:
                self.call_from_thread(self._finish_ngx_screen_read, reading, game_running)

        self.run_worker(work, thread=True)

    def _finish_ngx_screen_read(
        self,
        reading: ngx_overlay_reader.NgxOverlayReading | None,
        game_running: str,
    ) -> None:
        self._ngx_scan_busy = False
        if reading is not None:
            self._last_ngx_reading = reading
            self._ngx_reading_stale = False
        elif self._last_ngx_reading is not None:
            self._ngx_reading_stale = True
        self._update_ngx_screen_panel(game_running)
        self._show_live_detection()

    def _show_live_detection(self) -> None:
        if self._disk_values is None:
            return
        values = self._disk_values
        game = "GameUserSettings.ini"
        width = values.get((game, "resolutionsizex"), "?")
        height = values.get((game, "resolutionsizey"), "?")
        scale = values.get(("Engine.ini", "r.screenpercentage")) or values.get((game, "sg.resolutionquality"))
        internal = "não determinada"
        try:
            if scale and 0 < float(scale) <= 200 and int(width) > 0 and int(height) > 0:
                internal = f"{round(int(width)*float(scale)/100)}×{round(int(height)*float(scale)/100)} estimada"
        except ValueError:
            pass
        config = self._live_settings()
        code = dlss_profiles.resolve_sr_model(config)
        requested = dlss_profiles.MODELS[code]
        overrides = [f"{key}={v}" for (file, key), v in values.items()
                     if file == "Engine.ini" and key in dlss_profiles.NATIVE_PRESETS | {"r.ngx.dlss.preset"}]
        drv_line = (
            nvidia_drs.format_profile(self._live_drv_state)
            if self._live_drv_state is not None
            else "Driver NVIDIA (aion2.exe): abra F8/F2 para consultar."
        )
        hud_state = "ON" if self.query_one("#live-dlss-hud", Switch).value else "OFF"
        if self._last_ngx_reading is not None:
            tag = f"última {self._last_ngx_reading.captured_at}" if self._ngx_reading_stale else f"ao vivo {self._last_ngx_reading.captured_at}"
            exec_line = f"Modelo em execução (tela NGX {tag}): {self._last_ngx_reading.short_summary()}"
            letter = dlss_profiles.preset_letter(code)
            if not self._ngx_reading_stale and letter and self._last_ngx_reading.preset:
                if letter != self._last_ngx_reading.preset:
                    exec_line += f"\nSR {letter} não detectado. Alterne o upscaler no menu do jogo e confira de novo."
                else:
                    exec_line += "\nSR coincide com a seleção da F8."
        else:
            exec_line = "Modelo em execução: não verificado."
        self.query_one("#live-summary", Static).update(Text(
            f"F8 {self._live_slot}: SR {requested} • {config['mode']} • CPU {config['cpu']}\n"
            f"{drv_line} • Indicador NGX: {hud_state}\n"
            f"Detectado no disco: {width}×{height} • interna {internal}\n"
            f"Perfil: {core.pretty_profile(self.mgr.state['profile'])} • INI SR: {', '.join(overrides) or 'sem override'}\n"
            f"{exec_line}"))

    @on(Select.Changed, "#live-mode")
    @on(Select.Changed, "#live-model")
    @on(Select.Changed, "#live-cpu")
    def _live_selection_changed(self) -> None:
        self._show_live_detection()

    @on(Button.Pressed, "#live-native")
    def _release_menu(self) -> None:
        config = dict(dlss_profiles.defaults("dlss45_recommended"), native_menu=True,
                      mode="game", model=-1, frames=0, fg="none")
        self._confirm_live("Menu nativo", config,
            "Recompõe o perfil com backup, remove overrides de escala, SR, FG, Reflex e distância do Engine.ini. "
            "Não remove overrides NVIDIA. Com o jogo aberto, aguarda o encerramento.")

    @on(Button.Pressed, "#live-measure")
    def _measure_cpu(self) -> None:
        self._cpu_sample = None
        self._live_samples[self._live_slot] = []
        self._measuring = True
        self.query_one("#live-measure", Button).disabled = True
        self._show_live_samples()

    def _stop_measure(self) -> None:
        self._measuring = False
        self.query_one("#live-measure", Button).disabled = False
        self._show_live_samples()

    def _show_live_samples(self) -> None:
        parts = []
        for slot, samples in self._live_samples.items():
            mean = f"{sum(samples)/len(samples):.1f}%" if samples else "—"
            parts.append(f"{slot}: {mean} ({len(samples)}/5)")
        self.query_one("#live-compare", Static).update(Text(
            "CPU total • " + " | ".join(parts) + (" • medindo" if self._measuring else " • não mede FPS")))

    @on(Switch.Changed, "#live-keys")
    def _toggle_live_keys(self, event: Switch.Changed) -> None:
        if event.value:
            try:
                self._live_keys = windows_optimizer.LiveHotkeys()
            except OSError as error:
                event.switch.value = False
                self.notify(str(error), severity="error")
                return
            self._key_timer = self.set_interval(0.15, self._dispatch_live_keys)
        elif self._live_keys:
            self._key_timer.stop()
            self._live_keys.close()
            self._live_keys = None

    def _dispatch_live_keys(self) -> None:
        if not self.is_running or not self._live_keys:
            return
        for key in self._live_keys.pending():
            if key == 0x52:
                self._manual_reload()
            elif key == 0x54:
                self._swap_live_slot()
            else:
                self._set_live_colors(not self.query_one("#live-original", Button).disabled)

    def _live_settings(self) -> dict:
        return {key: self.query_one(f"#live-{key}", Select).value for key in
                ("mode", "model", "frames", "fg", "nr", "cpu", "reflex", "sharpness")}

    @on(Button.Pressed, "#live-ab")
    def _swap_live_slot(self) -> None:
        if self._measuring:
            self._stop_measure()
        current = self._live_settings()
        if self._live_other:
            for key, value in self._live_other.items():
                self.query_one(f"#live-{key}", Select).value = value
        self._live_other = current
        other = self._live_slot
        self._live_slot = "B" if other == "A" else "A"
        self._show_live_detection()
        self.query_one("#live-ab", Button).label = f"{self._live_slot} → {other}"
        self.query_one("#live-feedback", Static).update(f"Seleção {self._live_slot} • edite e aplique para gravar.")

    @on(Button.Pressed, "#live-ini")
    def _apply_live_ini(self) -> None:
        config = self._live_settings()
        config.pop("nr")
        config.update(profile="dlss45_recommended", distance=None, fg="dlss" if config["frames"] else "none")
        try:
            dlss_profiles.lines(config)
        except ValueError as error:
            self.query_one("#live-feedback", Static).update(Text(str(error), style=RED))
            return
        label = f"F8 {self._live_slot} • {config['mode']} / SR {dlss_profiles.MODELS[config['model']]} / CPU {config['cpu']}"
        fg = f"{config['frames'] + 1}x" if config["frames"] else "Off"
        self._confirm_live(label, config, f"FG {fg} • Reflex {config['reflex']} • nitidez {config['sharpness']}%."
                           "\nSubstitui DLSS/FSR no INI. O jogo pode ignorar modos incompatíveis. Não altera o driver.")

    @on(Button.Pressed, "#live-undo")
    def _undo_live_ini(self) -> None:
        backup = next((p for p in self.mgr.list_backups() if "-live-" in p.name), None)
        if not backup:
            self.notify("Sem backup F8. Consulte a F5.", severity="warning")
            return
        def restore(ok):
            if ok:
                self._live_cancel()
                self._run_action(lambda: self.mgr.restore(backup))
                self._reload_live_ini()
        self.push_screen(ConfirmScreen("Restaurar Engine.ini?", f"{backup.name}\nFeche o jogo. Remove as camadas atuais e cancela a fila."), restore)

    @on(Button.Pressed, "#live-driver")
    @on(Button.Pressed, "#live-undo-driver")
    def _live_driver(self, event: Button.Pressed) -> None:
        restore = event.button.id == "live-undo-driver"
        selected = self._live_settings()
        nr = selected["nr"]
        sr = (selected["model"] if selected["model"] in nvidia_drs.SR_PRESET_LABELS
              else dlss_profiles.resolve_sr_model(selected))
        if not restore and selected["model"] == dlss_profiles.RECOMMENDED_MODEL and sr == nvidia_drs.KEEP_VALUE:
            sr = nvidia_drs.PRESET_LATEST
        fg = selected["fg"]
        if not restore and sr == nvidia_drs.KEEP_VALUE and fg == nvidia_drs.KEEP_VALUE and nr == "keep":
            self.notify("Escolha SR, FG ou Neural antes de aplicar no driver.", severity="warning")
            return
        feedback = self.query_one("#live-feedback", Static)

        def apply():
            env = self._inspect_neural_env_sync()
            backup = self.mgr.state.get("live_drs")
            if backup is not None and (not isinstance(backup, dict) or backup.get("app") != env.drs_app
                                       or not isinstance(backup.get("settings"), dict)):
                raise ValueError("Backup F8 inválido ou de outro perfil NVIDIA.")
            if restore:
                if not backup:
                    raise ValueError("Não há backup de driver da F8.")
                nvidia_drs.set_aion2_dlss_profile(app_name=env.drs_app, restore=backup["settings"])
                del self.mgr.state["live_drs"]
                self.mgr.save_state()
                self._live_drv_state = nvidia_drs.get_aion2_dlss_profile(app_name=env.drs_app)
                self._driver_refresh_at = time.monotonic() + 5
                self._set_drv_status(nvidia_drs.format_profile(self._live_drv_state), TEAL if self._live_drv_state else MUTED)
                self._show_live_detection()
                feedback.update("Perfil NVIDIA restaurado. Alterne DLSS no jogo ou reinicie.")
                return
            nr_value = None
            if nr != "keep":
                ok, reason = dlss5_neural.evaluate_method_support(nr, "driver", env)
                if not ok:
                    raise ValueError(reason)
                nr_value = dlss5_neural.NEURAL_PRESETS[nr].drs_value

            def save_prior(settings):
                if backup:
                    settings.update(backup["settings"])
                self.mgr.state["live_drs"] = {"app": env.drs_app, "settings": settings}
                self.mgr.save_state()

            result = nvidia_drs.set_aion2_dlss_profile(sr_preset=sr, fg_preset=fg, nr_preset=nr_value,
                                                       app_name=env.drs_app, save_prior=save_prior)
            self._live_drv_state = result
            self._driver_refresh_at = time.monotonic() + 5
            drv_summary = nvidia_drs.format_profile(result)
            self._set_drv_status(drv_summary, GREEN)
            self._show_live_detection()
            feedback.update(Text(f"Gravado: {drv_summary} • NR: {nr}. Execução não verificada."))

        def confirm(ok):
            if ok:
                self._run_action(apply)
        title = "Restaurar driver?" if restore else "Gravar no perfil NVIDIA?"
        detail = "Recupera o estado anterior à primeira aplicação F8." if restore else (
            f"SR: {nvidia_drs.SR_PRESET_LABELS[sr]} / FG: {nvidia_drs.FG_PRESET_LABELS[fg]} / Neural: {nr}")
        self.push_screen(ConfirmScreen(title, detail + "\nPode exigir reinício. Não altera INIs nem DLLs."), confirm)

    @on(Button.Pressed, "#live-sr-k")
    @on(Button.Pressed, "#live-sr-m")
    @on(Button.Pressed, "#live-sr-l")
    @on(Button.Pressed, "#live-sr-latest")
    @on(Button.Pressed, "#live-sr-app")
    def _apply_live_sr_quick(self, event: Button.Pressed) -> None:
        presets = {
            "live-sr-k": (11, 11),
            "live-sr-m": (13, 13),
            "live-sr-l": (12, 12),
            "live-sr-latest": (nvidia_drs.PRESET_LATEST, dlss_profiles.RECOMMENDED_MODEL),
            "live-sr-app": (nvidia_drs.PRESET_APP_DEFAULT, -1),
        }
        sr_code, ui_model = presets[event.button.id]
        feedback = self.query_one("#live-feedback", Static)

        def apply() -> str:
            env = self._inspect_neural_env_sync()
            backup = self.mgr.state.get("live_drs")
            if backup is not None and (not isinstance(backup, dict) or backup.get("app") != env.drs_app
                                       or not isinstance(backup.get("settings"), dict)):
                raise ValueError("Backup F8 inválido ou de outro perfil NVIDIA.")

            def save_prior(settings):
                if backup:
                    settings.update(backup["settings"])
                self.mgr.state["live_drs"] = {"app": env.drs_app, "settings": settings}
                self.mgr.save_state()

            result = nvidia_drs.set_aion2_dlss_profile(
                sr_preset=sr_code, app_name=env.drs_app, save_prior=save_prior
            )
            model_sel = self.query_one("#live-model", Select)
            with model_sel.prevent(Select.Changed):
                model_sel.value = ui_model
            self._live_drv_state = result
            self._driver_refresh_at = time.monotonic() + 5
            self.query_one("#drv-sr-preset", Select).value = sr_code
            self._sync_live_f2()
            model_sel.value = ui_model
            drv_summary = nvidia_drs.format_profile(result)
            self._set_drv_status(drv_summary, GREEN)
            self._show_live_detection()
            feedback.update(Text(
                f"Driver ao vivo: {drv_summary} • No AION 2, alterne DLSS → outro → DLSS e confira Alt+R / NGX."
            ))
            return (
                f"Driver NVIDIA atualizado: SR={nvidia_drs.SR_PRESET_LABELS[sr_code]}. "
                "Alterne DLSS no jogo para ativar na tela."
            )

        self._run_action(apply)

    @on(Button.Pressed, "#live-apply")
    def _live_schedule(self) -> None:
        target = self.query_one("#live-target", Select).value
        if target == "tree":
            if not self.selected_is_leaf:
                self.notify("Selecione uma variante na árvore de perfis.", severity="warning")
                return
            target = self.selected_profile
        if target == "f2":
            target = self._collect_dlss_ui_config()
            label = dlss_profiles.PRESETS[target["profile"]] + " / " + target["mode"]
            detail = "Grava apenas os INIs. Não altera o perfil NVIDIA nem troca DLLs."
        else:
            label = core.pretty_profile(target)
            detail = (core.LOW_IPC_CONFIRM if target.startswith("LI-") else
                      core.RTX5070_CONFIRM if target.startswith("R5-") else
                      "Substitui o perfil atual com backup. Pode alterar os três INIs e remover opções incompatíveis.")

        self._confirm_live(label, target, detail)

    def _confirm_live(self, label, target, detail):
        def confirm(ok):
            if ok:
                self._live_pending = label, target
                self.query_one("#live-feedback", Static).update(Text(f"Na fila: {label}. Deixe o Astral aberto."))
                self.query_one("#live-cancel", Button).disabled = False
                self.query_one("#live-result", Static).update(Text(f"Na fila: {label}. Deixe o Astral aberto."))
                self._live_tick()

        self.push_screen(ConfirmScreen(f"Aplicar {label}?", detail +
            "\nAplica agora se o jogo estiver fechado ou ao sair dele. Substitui a fila anterior."), confirm)

    @on(Button.Pressed, "#live-cancel")
    def _live_cancel(self) -> None:
        self._live_pending = None
        self.query_one("#live-cancel", Button).disabled = True
        self.query_one("#live-result", Static).update("Fila cancelada.")
        self.query_one("#live-feedback", Static).update("Fila cancelada.")

    def _live_values(self) -> dict[str, int]:
        return {key: self.query_one(f"#live-{key}", Select).value
                for key in ("contrast", "saturation", "brightness")}

    @on(Button.Pressed, "#live-save")
    def _save_live_colors(self) -> None:
        self.mgr.state["live_colors"] = self._live_values()
        self._run_action(lambda: self.mgr.save_state() or "Cores salvas. A prévia não é ativada ao abrir.")

    @on(Button.Pressed, "#live-preview")
    @on(Button.Pressed, "#live-original")
    def _preview_colors(self, event: Button.Pressed) -> None:
        self._set_live_colors(event.button.id == "live-original")

    def _set_live_colors(self, original: bool) -> None:
        try:
            if self._colors is None:
                self._colors = windows_optimizer.DesktopColor()
            self._colors.apply(self._colors.original if original else self._colors.matrix(**self._live_values()))
            self.query_one("#live-original", Button).disabled = original
        except OSError as error:
            self.notify(str(error), severity="error")

    def on_unmount(self) -> None:
        if self._live_keys:
            self._live_keys.close()
        if self._colors:
            try:
                self._colors.close()
            except OSError as error:
                self.log.warning(str(error))

    def _select_tree_node(self, node) -> None:
        rel = node.data
        self.selected_profile = rel
        self.selected_is_leaf = bool(rel and not node.allow_expand)
        self.query_one("#install", Button).disabled = not self.selected_is_leaf
        desc = _describe_node(str(node.label), rel)
        hint = "Pressione [I] ou clique em Instalar para aplicar." if self.selected_is_leaf else "Selecione uma variante para instalar."
        self.query_one("#profile-help", Static).update(
            Text(desc or hint, style=INK if self.selected_is_leaf else MUTED))

    @on(Tree.NodeHighlighted, "#profiles")
    def on_profile_highlighted(self, event: Tree.NodeHighlighted) -> None:
        self._select_tree_node(event.node)

    @on(Tree.NodeSelected, "#profiles")
    def on_profile_selected(self, event: Tree.NodeSelected) -> None:
        self._select_tree_node(event.node)

    def action_install_selected(self) -> None:
        if not self.selected_is_leaf or not self.selected_profile:
            return
        rel = self.selected_profile
        options = list(self.mgr.state["options"])
        ultra = rel.split("/", 1)[0].startswith("7-")
        mass_pvp = rel.split("/", 1)[0].startswith("W-")
        if ultra or mass_pvp or rel.startswith(("LI-", "R5-")):
            text = ("Altera Engine.ini, GameUserSettings.ini e Scalability.ini (TSR + FG 3x, limpa A/G/H/J/K/T e DLSS 8)."
                    if ultra else
                    "Altera Engine.ini, GameUserSettings.ini e Scalability.ini (visão 10x, players máx., limpa T).")
            if rel.startswith("LI-"):
                text = core.LOW_IPC_CONFIRM
            elif rel.startswith("R5-"):
                text = core.RTX5070_CONFIRM
            self.push_screen(
                ConfirmScreen(f"Aplicar {core.pretty_profile(rel)}?", text, "Aplicar com backup", "Cancelar"),
                lambda ok: ok and self._run_action(lambda: self.mgr.apply(rel, options, clean_ultra=True)),
            )
        else:
            self._run_action(lambda: self.mgr.apply(rel, options))

    @on(Button.Pressed, "#install")
    def _btn_install(self) -> None:
        self.action_install_selected()

    @on(SelectionList.SelectedChanged, "#options")
    def on_options_changed(self, event: SelectionList.SelectedChanged) -> None:
        selected = list(event.selection_list.selected)
        self._run_action(lambda: self.mgr.apply(self.mgr.state["profile"], selected))

    @on(SelectionList.SelectionHighlighted, "#options")
    def on_option_highlighted(self, event: SelectionList.SelectionHighlighted) -> None:
        key = event.selection.value
        opt = next((o for o in self.mgr.options if o.key == key), None)
        if opt:
            self.query_one("#option-help", Static).update(_describe_option(opt))

    @on(Select.Changed, "#dlss-preset")
    def on_dlss_preset_changed(self, event: Select.Changed) -> None:
        if isinstance(event.value, str):
            self._sync_dlss_controls(dlss_profiles.defaults(event.value))

    @on(Select.Changed, "#dlss-fg-provider")
    def on_dlss_fg_provider_changed(self, event: Select.Changed) -> None:
        fg = event.value
        frames_sel = self.query_one("#dlss-frames", Select)
        frames_sel.disabled = (fg != "dlss")
        if fg == "none":
            with frames_sel.prevent(Select.Changed):
                frames_sel.value = 0
        elif fg == "fsr":
            with frames_sel.prevent(Select.Changed):
                frames_sel.value = 1
        elif fg == "dlss" and frames_sel.value == 0:
            with frames_sel.prevent(Select.Changed):
                frames_sel.value = 1

    def _set_swap_status(self, message: str, style: str = MUTED) -> None:
        self.query_one("#dlss-swap-status", Static).update(Text(message, style=style))

    def _set_swap_busy(self, busy: bool) -> None:
        self._swap_busy = busy
        for btn_id in ("#dlss-swap-latest", "#dlss-swap-load", "#dlss-swap-apply", "#dlss-swap-restore"):
            self.query_one(btn_id, Button).disabled = busy

    def _neural_backup_path(self) -> Path:
        return self.mgr.ini.with_name(dlss5_neural.BACKUP_FILENAME)

    def _inspect_neural_env_sync(self) -> dlss5_neural.NeuralEnvironment:
        gpu_name = self.mgr.gpu.name if self.mgr.gpu else None
        return dlss5_neural.inspect_environment(
            gpu_name=gpu_name,
            running_process_fn=core.running_game_process,
            loaded_dlls_fn=core.find_dlss_dlls,
        )

    def _set_neural_env(self, env: dlss5_neural.NeuralEnvironment) -> None:
        self._neural_env = env
        self._refresh_neural_ui()

    def _refresh_neural_ui(self) -> None:
        preset_sel = self.query_one("#dlss5-neural-preset", Select)
        method_sel = self.query_one("#dlss5-neural-method", Select)
        preset_key = str(preset_sel.value) if preset_sel.value in dlss5_neural.NEURAL_PRESETS else "auto"
        method = str(method_sel.value) if method_sel.value in dlss5_neural.APPLICATION_METHODS else "driver"
        spec = dlss5_neural.NEURAL_PRESETS[preset_key]
        self.query_one("#dlss5-neural-desc", Static).update(
            Text(spec.description, style=MUTED)
        )
        restore_btn = self.query_one("#dlss5-neural-restore", Button)
        restore_btn.disabled = self._neural_busy or not dlss5_neural.has_backup(self._neural_backup_path())

        env = self._neural_env
        download = self.query_one("#dlss5-neural-download", Button)
        download.display = bool(env and not env.native_dlssnr_path and not env.win64_dlssnr_path)
        download.disabled = self._neural_busy
        if download.display:
            cached = (dlss_swapper.cache_dir() / dlss5_neural.NR_FILENAME).is_file()
            download.label = "Verificar DLL em cache" if cached else "Baixar DLL (531 MiB)"
        if env is None:
            self.query_one("#dlss5-neural-method-hint", Static).update(
                Text("Compatibilidade dos métodos: Não verificado (consulte ao abrir [F2]).", style=MUTED)
            )
            self.query_one("#dlss5-neural-compat", Static).update(
                Text(
                    "Jogo / Componentes: Não verificado\n"
                    "GPU / Driver: Não verificado\n"
                    "Disponibilidade por preset: Não verificado",
                    style=MUTED,
                )
            )
            self.query_one("#dlss5-neural-apply", Button).disabled = True
            return

        method_choices: list[tuple[str, str]] = []
        for m_key, m_lbl in dlss5_neural.APPLICATION_METHODS.items():
            m_ok, reason = dlss5_neural.evaluate_method_support(preset_key, m_key, env)
            suffix = "" if m_ok else (" (Não verificado)" if "Não verificado" in reason else " (Indisponível)")
            method_choices.append((f"{m_lbl}{suffix}", m_key))
        with method_sel.prevent(Select.Changed):
            method_sel.set_options(method_choices)
            method_sel.value = method

        ok, reason = dlss5_neural.evaluate_method_support(preset_key, method, env)
        self.query_one("#dlss5-neural-method-hint", Static).update(
            Text(reason, style=TEAL if ok else YELLOW)
        )
        self.query_one("#dlss5-neural-apply", Button).disabled = (self._neural_busy or not ok)
        self.query_one("#dlss5-neural-compat", Static).update(
            Text(dlss5_neural.format_compatibility_summary(env), style=INK)
        )

    @on(Select.Changed, "#dlss5-neural-preset")
    def on_dlss5_neural_preset_changed(self) -> None:
        self._refresh_neural_ui()

    @on(Select.Changed, "#dlss5-neural-method")
    def on_dlss5_neural_method_changed(self) -> None:
        self._refresh_neural_ui()

    @on(Button.Pressed, "#dlss5-neural-refresh")
    def on_dlss5_neural_refresh(self) -> None:
        if self._neural_busy:
            return
        self.query_one("#dlss5-neural-compat", Static).update(
            Text("Verificando compatibilidade do jogo, GPU, driver e componentes...", style=YELLOW)
        )

        def work() -> None:
            env = self._inspect_neural_env_sync()
            self.call_from_thread(self._set_neural_env, env)

        self.run_worker(work, thread=True)

    @on(Button.Pressed, "#dlss5-neural-download")
    def on_neural_download(self) -> None:
        if self._neural_busy or self._neural_env is None:
            return
        self._neural_busy = True
        self._refresh_neural_ui()
        self.query_one("#dlss5-neural-result", Static).update(
            Text("Verificando cache ou baixando NVIDIA RTX Remix (531 MiB)...", style=YELLOW)
        )

        def work() -> None:
            env = self._inspect_neural_env_sync()
            try:
                path = dlss5_neural.download_missing_runtime(env)
            except (OSError, ValueError) as error:
                message = f"Falha no download neural: {error}"
                failed = True
            else:
                message = f"DLL NVIDIA 310.9.16.0 verificada: {path}\nSomente cache. Não instalada nem ativada no jogo."
                failed = False
            if self.is_running:
                self.call_from_thread(self._finish_neural_action, env, message, failed)

        self.run_worker(work, thread=True)

    @on(Button.Pressed, "#dlss5-neural-apply")
    def on_dlss5_neural_apply(self) -> None:
        if self._neural_busy or self._neural_env is None:
            return
        preset_key = str(self.query_one("#dlss5-neural-preset", Select).value)
        method = str(self.query_one("#dlss5-neural-method", Select).value)
        ok, reason = dlss5_neural.evaluate_method_support(preset_key, method, self._neural_env)
        if not ok:
            self.notify(reason, severity="warning")
            self._refresh_neural_ui()
            return
        self._neural_busy = True
        self._refresh_neural_ui()
        self.query_one("#dlss5-neural-result", Static).update(
            Text("Aplicando preset neural DLSS 5...", style=YELLOW)
        )

        def work() -> None:
            try:
                res = dlss5_neural.apply_neural_preset(
                    preset_key,
                    method,
                    backup_path=self._neural_backup_path(),
                    env=self._inspect_neural_env_sync(),
                    require_game_closed_fn=core.require_game_closed,
                )
                new_env = self._inspect_neural_env_sync()
                self.call_from_thread(self._finish_neural_action, new_env, res.summary, False)
            except (OSError, ValueError, RuntimeError, core.GameRunning) as error:
                new_env = self._inspect_neural_env_sync()
                self.call_from_thread(
                    self._finish_neural_action,
                    new_env,
                    f"Erro ao aplicar preset neural: {error}",
                    True,
                )

        self.run_worker(work, thread=True)

    @on(Button.Pressed, "#dlss5-neural-restore")
    def on_dlss5_neural_restore(self) -> None:
        if self._neural_busy or not dlss5_neural.has_backup(self._neural_backup_path()):
            return
        self._neural_busy = True
        self._refresh_neural_ui()
        self.query_one("#dlss5-neural-result", Static).update(
            Text("Restaurando configurações anteriores do preset neural DLSS 5...", style=YELLOW)
        )

        def work() -> None:
            try:
                msg = dlss5_neural.restore_previous_settings(
                    backup_path=self._neural_backup_path(),
                    require_game_closed_fn=core.require_game_closed,
                )
                new_env = self._inspect_neural_env_sync()
                _, active_txt = dlss5_neural.confirm_active_in_game(new_env)
                full = f"{msg}\nEstado no jogo: {active_txt}"
                self.call_from_thread(self._finish_neural_action, new_env, full, False)
            except (OSError, ValueError, RuntimeError, core.GameRunning) as error:
                new_env = self._inspect_neural_env_sync()
                self.call_from_thread(
                    self._finish_neural_action,
                    new_env,
                    f"Erro ao restaurar preset neural: {error}",
                    True,
                )

        self.run_worker(work, thread=True)

    def _finish_neural_action(self, env: dlss5_neural.NeuralEnvironment, message: str, is_error: bool) -> None:
        self._neural_busy = False
        self._neural_env = env
        self._refresh_neural_ui()
        self.query_one("#dlss5-neural-result", Static).update(
            Text(message, style=RED if is_error else GREEN)
        )
        self.notify(message.splitlines()[0], severity="error" if is_error else "information")

    def _start_swap_scan(self) -> None:
        self._swap_scanned = True

        def work() -> None:
            installed = dlss_swapper.scan_installed_dlls()
            summary = dlss_swapper.summarize_installed(installed)
            neural_env = self._inspect_neural_env_sync()
            drv_state = nvidia_drs.get_aion2_dlss_profile(app_name=neural_env.drs_app)
            ota_info = nvidia_drs.detect_ngx_ota_versions()
            drv_summary = nvidia_drs.format_profile(drv_state, ota=ota_info)
            fsr_installed = fsr_swapper.scan_installed_dlls()
            fsr_summary = fsr_swapper.summarize_installed(fsr_installed)
            self.call_from_thread(self._set_swap_status, summary, TEAL if installed else MUTED)
            self.call_from_thread(self._set_fsr_swap_status, fsr_summary, TEAL if fsr_installed else MUTED)
            self.call_from_thread(self._set_drv_status, drv_summary, TEAL if drv_state else MUTED)
            self.call_from_thread(self._set_neural_env, neural_env)

        self.run_worker(work, thread=True)

    def _set_drv_status(self, message: str, style: str = MUTED) -> None:
        self.query_one("#drv-status", Static).update(Text(message, style=style))

    def _set_fsr_swap_status(self, message: str, style: str = MUTED) -> None:
        self.query_one("#fsr-swap-status", Static).update(Text(message, style=style))

    @on(Button.Pressed, "#fsr-swap-apply")
    def on_fsr_swap_apply(self) -> None:
        if not self._show_advanced_options or self._swap_busy:
            return
        tag = self.query_one("#fsr-sdk-version", Select).value
        if not isinstance(tag, str):
            return
        warning = (
            f"Baixar e substituir DLLs oficiais do AMD FSR ({tag}):\n"
            "- amd_fidelityfx_upscaler_dx12.dll\n"
            "- amd_fidelityfx_framegeneration_dx12.dll\n"
            "Cria backup .fsrbak e valida assinatura AMD. Em GPU NVIDIA (RTX 5070), o modo ML faz fallback analítico.\n"
            "ATENÇÃO: trocar DLLs na pasta do AION 2 pode ser bloqueado/sinalizado pelo anti-cheat NCGuard."
        )
        self.push_screen(
            ConfirmScreen("AMD FSR Swapper — confirmar troca de DLLs", warning, "Atualizar FSR", "Cancelar"),
            lambda ok: ok and self._start_fsr_swap(tag),
        )

    def _start_fsr_swap(self, tag: str) -> None:
        try:
            core.require_game_closed()
        except (OSError, core.GameRunning) as error:
            self.notify(str(error), severity="error")
            return
        self._set_swap_busy(True)
        self._set_fsr_swap_status(f"Preparando download do AMD FSR SDK {tag}...", YELLOW)

        def work() -> None:
            try:
                notes = fsr_swapper.swap_game_fsr(
                    tag,
                    progress=lambda msg: self.call_from_thread(self._set_fsr_swap_status, msg, YELLOW),
                )
                installed = fsr_swapper.scan_installed_dlls()
                summary = fsr_swapper.summarize_installed(installed)
                detail = "\n".join(notes) or "Nenhuma DLL FSR alterada."
                self.call_from_thread(self._finish_fsr_swap, summary, detail, False)
            except (OSError, ValueError, RuntimeError) as error:
                self.call_from_thread(self._finish_fsr_swap, f"Erro FSR: {error}", str(error), True)

        self.run_worker(work, thread=True, exclusive=True)

    def _finish_fsr_swap(self, status_line: str, detail: str, is_error: bool) -> None:
        self._set_swap_busy(False)
        self._set_fsr_swap_status(status_line, RED if is_error else GREEN)
        self.notify(detail, severity="error" if is_error else "information")

    @on(Button.Pressed, "#fsr-swap-restore")
    def on_fsr_swap_restore(self) -> None:
        if not self._show_advanced_options or self._swap_busy:
            return

        def do_restore(ok: bool | None) -> None:
            if not ok:
                return
            try:
                core.require_game_closed()
            except (OSError, core.GameRunning) as error:
                self.notify(str(error), severity="error")
                return
            self._set_swap_busy(True)
            self._set_fsr_swap_status("Restaurando backups .fsrbak...", YELLOW)

            def work() -> None:
                try:
                    notes = fsr_swapper.restore_all_backups()
                    installed = fsr_swapper.scan_installed_dlls()
                    summary = fsr_swapper.summarize_installed(installed)
                    detail = "\n".join(notes) if notes else "Nenhum backup .fsrbak encontrado."
                    self.call_from_thread(self._finish_fsr_swap, summary, detail, False)
                except (OSError, ValueError, RuntimeError) as error:
                    self.call_from_thread(self._finish_fsr_swap, f"Erro FSR: {error}", str(error), True)

            self.run_worker(work, thread=True, exclusive=True)

        self.push_screen(
            ConfirmScreen("Restaurar FSR original", "Restaurar amd_fidelityfx_*.dll a partir dos backups .fsrbak?", "Restaurar", "Cancelar"),
            do_restore,
        )

    def _selected_driver_presets(self) -> tuple[int, int]:
        sr = self.query_one("#drv-sr-preset", Select).value
        fg = self.query_one("#drv-fg-preset", Select).value
        return (
            int(sr) if isinstance(sr, int) else -1,
            int(fg) if isinstance(fg, int) else -1,
        )

    def _start_driver_apply(self, sr_preset: int, fg_preset: int) -> None:
        if sr_preset == -1 and fg_preset == -1:
            self.notify("Escolha uma predefinição SR e/ou FG para aplicar no driver.", severity="warning")
            return
        self._set_drv_status("Aplicando predefinições no perfil NVIDIA de aion2.exe...", YELLOW)

        def work() -> None:
            try:
                state = nvidia_drs.set_aion2_dlss_profile(
                    sr_preset=sr_preset, fg_preset=fg_preset,
                    app_name=self._neural_env.drs_app if self._neural_env else "aion2.exe",
                )
                ota_info = nvidia_drs.detect_ngx_ota_versions()
                summary = nvidia_drs.format_profile(state, ota=ota_info)
                self.call_from_thread(self._finish_driver_apply, summary, False, state)
            except (OSError, ValueError, RuntimeError) as error:
                self.call_from_thread(self._finish_driver_apply, f"Erro no driver NVIDIA: {error}", True, None)

        self.run_worker(work, thread=True)

    def _finish_driver_apply(self, message: str, is_error: bool,
                             state: dict[str, int] | None = None) -> None:
        if not is_error and state is not None:
            self._live_drv_state = state
            self._driver_refresh_at = time.monotonic() + 5
            self._show_live_detection()
        self._set_drv_status(message, RED if is_error else GREEN)
        self.notify(message, severity="error" if is_error else "information")

    @on(Button.Pressed, "#drv-apply")
    def on_drv_apply(self) -> None:
        sr_preset, fg_preset = self._selected_driver_presets()
        self._start_driver_apply(sr_preset, fg_preset)

    @on(Button.Pressed, "#drv-refresh")
    def on_drv_refresh(self) -> None:
        self._set_drv_status("Lendo perfil NVIDIA de aion2.exe...", YELLOW)

        def work() -> None:
            state = nvidia_drs.get_aion2_dlss_profile(
                app_name=self._neural_env.drs_app if self._neural_env else "aion2.exe"
            )
            ota_info = nvidia_drs.detect_ngx_ota_versions()
            self.call_from_thread(
                self._set_drv_status,
                nvidia_drs.format_profile(state, ota=ota_info),
                TEAL if state else MUTED,
            )

        self.run_worker(work, thread=True)

    def _selected_swap_scope(self) -> str:
        value = self.query_one("#dlss-swap-scope", Select).value
        return value if value in {"all", "sr", "fg"} else "all"

    @staticmethod
    def _swap_scope_label(scope: str) -> str:
        return {
            "all": "Upscaler + Frame Generation",
            "sr": "somente Upscaler",
            "fg": "somente Frame Generation",
        }.get(scope, "Upscaler + Frame Generation")

    def _selected_swap_versions(self) -> dict[str, str]:
        scope = self._selected_swap_scope()
        sr = self.query_one("#dlss-dll-version", Select).value
        fg = self.query_one("#dlss-fg-dll-version", Select).value
        targets: dict[str, str] = {}
        if scope in {"all", "sr"} and isinstance(sr, str) and sr != "keep":
            targets["dlss"] = sr
            targets["dlss_d"] = sr
        if scope in {"all", "fg"} and isinstance(fg, str) and fg != "keep":
            targets["dlss_g"] = fg
        return targets

    @on(Button.Pressed, "#dlss-swap-latest")
    def on_dlss_swap_latest(self) -> None:
        scope = self._selected_swap_scope()
        targets: dict[str, str] = {}
        if scope in {"all", "sr"}:
            with self.query_one("#dlss-dll-version", Select).prevent(Select.Changed):
                self.query_one("#dlss-dll-version", Select).value = "latest"
            targets.update({"dlss": "latest", "dlss_d": "latest"})
        if scope in {"all", "fg"}:
            with self.query_one("#dlss-fg-dll-version", Select).prevent(Select.Changed):
                self.query_one("#dlss-fg-dll-version", Select).value = "latest"
            targets["dlss_g"] = "latest"
        self._confirm_and_swap_dlls(targets, scope)

    def _confirm_and_swap_dlls(self, targets: dict[str, str], scope: str | None = None) -> None:
        if self._swap_busy:
            self.notify("Aguarde a operação do DLSS Swapper terminar.", severity="warning")
            return
        lines: list[str] = []
        if "dlss" in targets:
            v = targets["dlss"]
            lines.append(f"- Upscaler (dlss/dlssd): {'mais recente' if v == 'latest' else f'v{v}'}")
        if "dlss_g" in targets:
            v = targets["dlss_g"]
            lines.append(f"- Frame Gen (dlssg): {'mais recente' if v == 'latest' else f'v{v}'}")
        selected_scope = scope or self._selected_swap_scope()
        warning = (
            f"Escopo: {self._swap_scope_label(selected_scope)}\n"
            "Baixar e substituir:\n" + "\n".join(lines) + "\n"
            "Jogo fechado. Cria backup .dlsss e valida MD5 + assinatura NVIDIA.\n"
            "NCGuard pode bloquear ou sinalizar a troca; nenhuma proteção do Windows é desativada."
        )
        self.push_screen(
            ConfirmScreen("DLSS Swapper — confirmar In-Game Replace", warning, "Baixar e trocar", "Cancelar"),
            lambda ok: ok and self._start_dlss_swap(targets),
        )

    def _start_dlss_swap(self, targets: dict[str, str]) -> None:
        try:
            core.require_game_closed()
        except (OSError, core.GameRunning) as error:
            self.notify(str(error), severity="error")
            return
        self._set_swap_busy(True)
        self._set_swap_status("Preparando download e troca das DLLs...", YELLOW)

        def work() -> None:
            try:
                if "latest" in targets.values():
                    manifest = dlss_swapper.fetch_manifest(force_refresh=True)
                else:
                    manifest = self._swap_manifest or dlss_swapper.fetch_manifest()
                self._swap_manifest = manifest
                notes = dlss_swapper.swap_game_dlss(
                    versions=targets,
                    manifest=manifest,
                    progress=lambda msg: self.call_from_thread(self._set_swap_status, msg, YELLOW),
                )
                installed = dlss_swapper.scan_installed_dlls()
                summary = dlss_swapper.summarize_installed(installed)
                detail = "\n".join(notes) or "Nenhuma alteração necessária."
                self.call_from_thread(self._finish_swap, summary, detail, False)
            except (OSError, ValueError, RuntimeError) as error:
                self.call_from_thread(self._finish_swap, f"Erro: {error}", str(error), True)

        self.run_worker(work, thread=True, exclusive=True)

    def _finish_swap(self, status_line: str, detail: str, is_error: bool) -> None:
        self._set_swap_busy(False)
        self._set_swap_status(status_line, RED if is_error else GREEN)
        self.notify(detail, severity="error" if is_error else "information")

    @on(Button.Pressed, "#dlss-swap-load")
    def on_dlss_swap_load(self) -> None:
        if self._swap_busy:
            return
        self._set_swap_busy(True)
        self._set_swap_status("Consultando pasta Steam e manifesto oficial beeradmoore/dlss-swapper...", YELLOW)

        def work() -> None:
            try:
                installed = dlss_swapper.scan_installed_dlls()
                manifest = dlss_swapper.fetch_manifest(force_refresh=True)
                self._swap_manifest = manifest
                sr_versions = (dlss_swapper.common_versions(manifest, kind="dlss", prefix="310.")
                               or dlss_swapper.common_versions(manifest, kind="dlss", prefix="")[:20])
                fg_versions = (dlss_swapper.common_versions(manifest, kind="dlss_g", prefix="310.")
                               or dlss_swapper.common_versions(manifest, kind="dlss_g", prefix="")[:20])
                summary = dlss_swapper.summarize_installed(installed)
                self.call_from_thread(self._apply_swap_manifest, sr_versions, fg_versions, summary, None)
            except (OSError, ValueError) as error:
                self.call_from_thread(self._apply_swap_manifest, [], [], f"Erro ao carregar manifesto: {error}", str(error))

        self.run_worker(work, thread=True, exclusive=True)

    def _apply_swap_manifest(self, sr_versions: list[str], fg_versions: list[str],
                             status_line: str, err: str | None) -> None:
        self._set_swap_busy(False)
        self._swap_scanned = True
        if err is not None:
            self._set_swap_status(status_line, RED)
            self.notify(err, severity="error")
            return
        for selector, versions in (("#dlss-dll-version", sr_versions), ("#dlss-fg-dll-version", fg_versions)):
            sel = self.query_one(selector, Select)
            current = sel.value
            choices = [*DLSS_SWAP_BASE_CHOICES, *((f"v{v}", v) for v in versions)]
            with sel.prevent(Select.Changed):
                sel.set_options(choices)
                valid_vals = {val for _, val in choices}
                sel.value = current if current in valid_vals else "keep"
        self._set_swap_status(f"{status_line} | SR: {len(sr_versions)} | FG: {len(fg_versions)} versões 310.x.", GREEN)
        self.notify(f"Manifesto carregado (Upscaler: {len(sr_versions)}, Frame Gen: {len(fg_versions)}).")

    @on(Button.Pressed, "#dlss-swap-apply")
    def on_dlss_swap_apply(self) -> None:
        scope = self._selected_swap_scope()
        targets = self._selected_swap_versions()
        if not targets:
            self.notify(
                f"Escolha a versão do escopo «{self._swap_scope_label(scope)}» antes de trocar.",
                severity="warning",
            )
            return
        self._confirm_and_swap_dlls(targets, scope)

    @on(Button.Pressed, "#dlss-swap-restore")
    def on_dlss_swap_restore(self) -> None:
        if self._swap_busy:
            return

        def do_restore(ok: bool | None) -> None:
            if not ok:
                return
            try:
                core.require_game_closed()
            except (OSError, core.GameRunning) as error:
                self.notify(str(error), severity="error")
                return
            self._set_swap_busy(True)
            self._set_swap_status("Restaurando backups .dlsss...", YELLOW)

            def work() -> None:
                try:
                    notes = dlss_swapper.restore_all_backups()
                    installed = dlss_swapper.scan_installed_dlls()
                    summary = dlss_swapper.summarize_installed(installed)
                    detail = "\n".join(notes) if notes else "Nenhum backup .dlsss encontrado para restaurar."
                    self.call_from_thread(self._finish_swap, summary, detail, False)
                except (OSError, ValueError) as error:
                    self.call_from_thread(self._finish_swap, f"Erro: {error}", str(error), True)

            self.run_worker(work, thread=True, exclusive=True)

        self.push_screen(
            ConfirmScreen("Restaurar DLLs originais",
                          "Restaurar nvngx_dlss/dlssd/dlssg.dll a partir dos backups .dlsss?",
                          "Restaurar", "Cancelar"),
            do_restore,
        )

    def _collect_dlss_ui_config(self) -> dict:
        dist = self.query_one("#dlss-distance", Select).value
        fg = self.query_one("#dlss-fg-provider", Select).value
        raw_frames = self.query_one("#dlss-frames", Select).value
        frames = 0 if fg == "none" else (1 if fg == "fsr" else int(raw_frames or 1))
        return {
            "profile": self.query_one("#dlss-preset", Select).value,
            "mode": self.query_one("#dlss-mode", Select).value,
            "model": self.query_one("#dlss-model", Select).value,
            "fg": fg,
            "frames": frames,
            "distance": None if dist == -1 else dist,
        }

    def _apply_dlss_ini_config(self, config: dict) -> bool:
        applied = False

        def _do_apply() -> str:
            nonlocal applied
            res = self.mgr.set_dlss(config)
            applied = True
            return res

        self._run_action(_do_apply)
        return applied

    @on(Button.Pressed, "#dlss-apply")
    def on_dlss_apply(self) -> None:
        config = self._collect_dlss_ui_config()
        applied = self._apply_dlss_ini_config(config)
        sr_drv, fg_drv = self._selected_driver_presets()
        if applied and (sr_drv != -1 or fg_drv != -1):
            self._start_driver_apply(sr_drv, fg_drv)
        targets = self._selected_swap_versions()
        if applied and targets:
            self._confirm_and_swap_dlls(targets)

    @on(Button.Pressed, "#dlss-apply-driver")
    def on_dlss_apply_driver(self) -> None:
        config = self._collect_dlss_ui_config()
        if config["profile"] in dlss_profiles.FSR_DEFAULTS:
            self.notify("Escolha um preset DLSS / DLSS 4.5 para aplicar no Driver NVIDIA.", severity="warning")
            return
        sr_drv, fg_drv = self._selected_driver_presets()
        if sr_drv == nvidia_drs.KEEP_VALUE:
            model = dlss_profiles.resolve_sr_model(config)
            sr_drv = model if (model > 0 and model in nvidia_drs.SR_PRESET_LABELS) else nvidia_drs.PRESET_LATEST
        elif sr_drv > 0 and sr_drv in dlss_profiles.MODELS:
            config["model"] = sr_drv
        elif sr_drv == nvidia_drs.PRESET_LATEST and config["model"] != dlss_profiles.RECOMMENDED_MODEL:
            # O valor DRS "Latest" (0x00FFFFFF) não é um índice de modelo do plugin Unreal.
            config["model"] = -1
        try:
            core.require_game_closed()
            game_blocked = False
        except core.GameRunning:
            game_blocked = True
        except OSError:
            game_blocked = False
        if game_blocked:
            if fg_drv == -1 and config["fg"] == "dlss":
                fg_drv = nvidia_drs.PRESET_LATEST
            self._start_driver_apply(sr_drv, fg_drv)
            self.notify(
                "AION 2 aberto: aplicado só no Driver NVIDIA (Engine.ini preservado). "
                "Alterne DLSS → outro → DLSS no menu do jogo para ativar agora."
            )
            return
        if not self._apply_dlss_ini_config(config):
            return
        if fg_drv == -1 and config["fg"] == "dlss":
            fg_drv = nvidia_drs.PRESET_LATEST
        self._start_driver_apply(sr_drv, fg_drv)

    @on(Button.Pressed, "#dlss-apply-replace")
    def on_dlss_apply_replace(self) -> None:
        config = self._collect_dlss_ui_config()
        if config["profile"] in dlss_profiles.FSR_DEFAULTS:
            self.notify("Escolha um preset DLSS / DLSS 4.5 para substituir as DLLs NVIDIA.", severity="warning")
            return
        if not self._apply_dlss_ini_config(config):
            return
        targets = self._selected_swap_versions()
        if not targets:
            targets = {"dlss": "latest", "dlss_d": "latest", "dlss_g": "latest"}
        self._confirm_and_swap_dlls(targets)

    @on(Button.Pressed, "#dlss-clear")
    def on_dlss_clear(self) -> None:
        self._run_action(lambda: self.mgr.set_dlss(None))

    @on(Button.Pressed, "#diag-dlls")
    def on_diag_dlls(self) -> None:
        table = self.query_one("#diag-table", DataTable)
        table.clear()
        try:
            found = [line for line in core.find_dlss_dlls() if line.strip()]
        except OSError as error:
            table.add_row("Aviso", str(error))
            return
        if not found:
            table.add_row("Nenhuma DLL encontrada", "Abra o AION 2 Steam ou confira a pasta do jogo.")
            return
        for row in found:
            parts = row.split("  |  ", 1)
            table.add_row(parts[0].strip(), parts[1].strip() if len(parts) > 1 else "")

    @on(Button.Pressed, "#diag-keys")
    def on_diag_keys(self) -> None:
        table = self.query_one("#diag-table", DataTable)
        table.clear()
        try:
            found = core.find_combat_keys(self.mgr.ini)
        except OSError as error:
            table.add_row("Erro", str(error))
            return
        if not found:
            table.add_row("Nenhuma chave encontrada", f"Pasta: {self.mgr.dir}")
            return
        for row in found:
            loc, _, setting = row.partition(" ")
            table.add_row(loc, setting)

    @on(Select.Changed, "#other-select")
    def on_other_file_changed(self) -> None:
        self._load_other_entries()

    @on(Button.Pressed, "#other-edit")
    def on_other_edit(self) -> None:
        idx = self.query_one("#other-select", Select).value
        table = self.query_one("#other-table", DataTable)
        row = table.cursor_row
        if not isinstance(idx, int) or idx < 0 or row < 0 or row >= len(self.other_rows):
            self.notify("Selecione uma chave na tabela primeiro.", severity="warning")
            return
        path = self.other_files[idx]
        section, key, current = self.other_rows[row]
        snapshot = self.other_snapshot

        def on_value(value: str | None) -> None:
            if not value:
                return
            self.push_screen(
                ConfirmScreen(f"Gravar em {path.name}?", f"[{section}] {key}={value}", "Gravar", "Cancelar"),
                lambda ok: ok and self._run_action(
                    lambda: f"{path.name} salvo. Backup: {sibling_ini.update(self.mgr.ini, path, section, key, value, expected=snapshot).name}"),
            )

        self.push_screen(InputScreen(f"Editar {path.name}", f"[{section}] {key} (atual: {current})", current), on_value)

    @on(Button.Pressed, "#other-restore")
    def on_other_restore(self) -> None:
        idx = self.query_one("#other-select", Select).value
        if not isinstance(idx, int) or idx < 0:
            return
        path = self.other_files[idx]
        try:
            backups = sibling_ini.backups(self.mgr.ini, path)
        except (OSError, ValueError) as error:
            self.notify(str(error), severity="error")
            return
        if not backups:
            self.notify(f"{path.name}: nenhum backup encontrado.", severity="warning")
            return

        def on_pick(choice: int | None) -> None:
            if choice is None:
                return
            self.push_screen(
                ConfirmScreen(f"Restaurar {path.name}?", backups[choice].name, "Restaurar", "Cancelar"),
                lambda ok: ok and self._run_action(
                    lambda: f"{path.name} restaurado. Backup: {sibling_ini.restore(self.mgr.ini, path, backups[choice]).name}"),
            )

        self.push_screen(ChoiceScreen(f"Backups de {path.name}", [b.name for b in backups]), on_pick)

    @on(Button.Pressed, "#btn-update")
    def _btn_update(self) -> None:
        self.action_check_update()

    def action_check_update(self) -> None:
        if self._update_busy:
            self.notify("Aguarde a verificação/atualização em andamento.", severity="warning")
            return
        if self._available_update is not None:
            self._confirm_ota_update(self._available_update)
            return
        self._start_update_check(silent=False)

    def _start_update_check(self, *, silent: bool) -> None:
        self._update_busy = True
        btn = self.query_one("#btn-update", Button)
        if not silent:
            btn.disabled = True
            self.notify("Verificando atualizações no GitHub...")

        def work() -> None:
            try:
                has_update, cur, info = updater.check_for_update(timeout=8 if silent else updater.HTTP_TIMEOUT)
                self.call_from_thread(self._finish_update_check, has_update, cur, info, None, silent)
            except (OSError, ValueError) as error:
                self.call_from_thread(self._finish_update_check, False, (), None, str(error), silent)

        self.run_worker(work, thread=True)

    def _finish_update_check(self, has_update: bool, cur: tuple[int, ...],
                             info: updater.ReleaseInfo | None, err: str | None, silent: bool) -> None:
        self._update_busy = False
        btn = self.query_one("#btn-update", Button)
        btn.disabled = False
        if err is not None:
            if not silent:
                self.notify(f"Falha ao verificar atualização: {err}", severity="error")
            return
        if has_update and info is not None:
            self._available_update = info
            btn.label = f"Atualizar {info.tag}"
            btn.variant = "success"
            if silent:
                self.notify(f"Nova versão disponível: {info.tag} (clique em Atualizar).", timeout=8)
            else:
                self._confirm_ota_update(info)
        elif not silent:
            cur_txt = ".".join(str(n) for n in cur)
            self.notify(f"Você já está na última versão (v{cur_txt}).")

    def _confirm_ota_update(self, info: updater.ReleaseInfo) -> None:
        if updater.real_exe_path() is None:
            self.notify(
                f"Nova release {info.tag} disponível em {info.html_url} (OTA requer executável compilado).",
                severity="warning",
            )
            return
        size_mb = f"{info.asset_size / 1048576:.1f} MB" if info.asset_size else "?"
        sha_line = f"\nSHA-256: {info.sha256[:16]}..." if info.sha256 else ""
        notes_preview = ("\n\n" + info.notes[:280]) if info.notes else ""
        package = "ZIP portátil (cópia para pasta estável)" if info.asset_name.lower().endswith(".zip") else "executável assinado"
        body = (
            f"Baixar e aplicar {info.tag} ({size_mb}) como {package}?\n"
            "Verifica a assinatura oficial e o SHA-256 quando disponível antes de reiniciar."
            f"{sha_line}{notes_preview}"
        )
        self.push_screen(
            ConfirmScreen(f"Atualização OTA — {info.tag}", body, "Atualizar agora", "Depois"),
            lambda ok: ok and self._start_ota_download(info),
        )

    def _start_ota_download(self, info: updater.ReleaseInfo) -> None:
        self._update_busy = True
        btn = self.query_one("#btn-update", Button)
        btn.disabled = True
        modal = UpdateProgressScreen(info.tag)
        self.push_screen(modal)

        def on_progress(pct: int, msg: str) -> None:
            self.call_from_thread(self._update_ota_modal, modal, pct, msg)

        def work() -> None:
            try:
                downloaded = updater.download_release_exe(info, progress=on_progress)
                on_progress(100, "Substituindo executável e reabrindo...")
                updater.schedule_ota_replace(downloaded, relaunch=True)
                time.sleep(0.45)
                self.call_from_thread(self._finish_ota_ready, modal, info.tag, None)
            except (OSError, ValueError, RuntimeError) as error:
                self.call_from_thread(self._finish_ota_ready, modal, info.tag, str(error))

        self.run_worker(work, thread=True, exclusive=True)

    def _update_ota_modal(self, modal: UpdateProgressScreen, pct: int, msg: str) -> None:
        if modal.is_mounted:
            modal.set_progress(pct, msg)

    def _finish_ota_ready(self, modal: UpdateProgressScreen, tag: str, err: str | None) -> None:
        self._update_busy = False
        btn = self.query_one("#btn-update", Button)
        btn.disabled = False
        if err is not None:
            if modal.is_mounted:
                modal.dismiss()
            self.notify(f"Erro na atualização OTA: {err}", severity="error")
            return
        if modal.is_mounted:
            modal.set_progress(100, f"{tag} pronta! Reiniciando agora...")
        self.exit()

    def action_toggle_readonly(self) -> None:
        self._run_action(self.mgr.toggle_readonly)

    @on(Button.Pressed, "#btn-ro")
    def _btn_ro(self) -> None:
        self.action_toggle_readonly()

    @on(Switch.Changed, "#ro-switch")
    def _switch_ro(self, event: Switch.Changed) -> None:
        if event.value != self.mgr.readonly:
            self.action_toggle_readonly()

    def action_create_backup(self) -> None:
        self._run_action(lambda: (b := self.mgr.backup_now()) and f"Backup criado: {b.name}" or "Engine.ini não existe.")

    @on(Button.Pressed, "#btn-backup")
    @on(Button.Pressed, "#tab-backup-btn")
    def _btn_backup(self) -> None:
        self.action_create_backup()

    def action_restore_backup(self) -> None:
        table = self.query_one("#backups-table", DataTable)
        row = table.cursor_row
        if row < 0 or row >= len(self.backup_rows):
            self.notify("Nenhum backup selecionado na aba Backups.", severity="warning")
            return
        backup = self.backup_rows[row]
        self.push_screen(
            ConfirmScreen("Restaurar backup?", f"Restaurar Engine.ini de {backup.name}?", "Restaurar", "Cancelar"),
            lambda ok: ok and self._run_action(lambda: self.mgr.restore(backup)),
        )

    @on(Button.Pressed, "#tab-restore-btn")
    def _btn_restore(self) -> None:
        self.action_restore_backup()

    def action_uninstall_all(self) -> None:
        self.push_screen(
            ConfirmScreen("Desinstalar tudo?", "Restaurar Engine.ini original e retirar overrides dos INIs complementares?",
                          "Desinstalar", "Cancelar", danger=True),
            lambda ok: ok and self._run_action(self.mgr.uninstall),
        )

    @on(Button.Pressed, "#uninstall")
    def _btn_uninstall(self) -> None:
        self.action_uninstall_all()

    @on(OptionList.OptionHighlighted, "#tips-list")
    @on(OptionList.OptionSelected, "#tips-list")
    def on_tip_selected(self, event: OptionList.OptionHighlighted) -> None:
        titles = list(core.TIPS)
        if 0 <= event.option_index < len(titles):
            self._show_tip(titles[event.option_index])

    @on(Button.Pressed, "#tip-copy-steam")
    def on_tip_copy_steam(self) -> None:
        value = self.query_one("#steam-preset-select", Select).value
        if isinstance(value, str):
            self._copy_text(value, "Preset Steam")

    @on(Button.Pressed, "#tip-copy-all")
    def on_tip_copy_all(self) -> None:
        if self.selected_tip_title in core.TIPS:
            self._copy_text(core.TIPS[self.selected_tip_title], "Dica")

    @on(Switch.Changed, "#live-focus")
    @on(Switch.Changed, "#win-focus-switch")
    def on_win_focus_switch(self, event: Switch.Changed) -> None:
        try:
            if event.value:
                msg = windows_optimizer.install_focus_boost_service()
            else:
                msg = windows_optimizer.uninstall_focus_boost_service()
            self.mgr.state["focus_boost"] = bool(event.value)
            try:
                self.mgr.save_state()
            except OSError:
                pass
            self.notify(msg)
            self._win_dirty = True
            if self.query_one("#tabs", TabbedContent).active == "tab-windows":
                self._refresh_windows_diag()
        except (OSError, ValueError, RuntimeError) as error:
            self.notify(str(error), severity="error")
        self._update_focus_boost_ui()

    @on(Button.Pressed, "#win-refresh")
    def on_win_refresh(self) -> None:
        self._refresh_windows_diag()

    @on(Button.Pressed, "#win-apply")
    def on_win_apply(self) -> None:
        disable_hvci = bool(self.query_one("#win-hvci-switch", Switch).value)
        disable_mitigations = bool(self.query_one("#win-mitigations-switch", Switch).value)
        notes = []
        if not disable_hvci:
            notes.append("Isolamento de Núcleo (HVCI) será MANTIDO ligado.")
        if not disable_mitigations:
            notes.append("Mitigações Spectre/Meltdown serão MANTIDAS ligadas.")
        text = windows_optimizer.WIN_OPTIMIZE_CONFIRM + ("\n" + " ".join(notes) if notes else "")

        def do_apply() -> str:
            msg = core.apply_windows_low_ipc(
                disable_hvci=disable_hvci, disable_mitigations=disable_mitigations
            )
            self._win_dirty = True
            self._refresh_windows_diag()
            return msg

        self.push_screen(
            ConfirmScreen("Aplicar otimizações do Windows?", text, "Aplicar (UAC + backup)", "Cancelar"),
            lambda ok: ok and self._run_action(do_apply),
        )

    @on(Button.Pressed, "#win-revert")
    def on_win_revert(self) -> None:
        def do_revert() -> str:
            msg = core.revert_windows_low_ipc()
            self._win_dirty = True
            self._refresh_windows_diag()
            return msg

        self.push_screen(
            ConfirmScreen(
                "Reverter otimizações do Windows?",
                "Restaura plano de energia, modo de energia NVIDIA, HAGS, MMCSS, HPET e HVCI do backup JSON.",
                "Reverter (UAC)", "Cancelar", danger=True,
            ),
            lambda ok: ok and self._run_action(do_revert),
        )

    @on(Button.Pressed, "#cert-install")
    def _cert_install(self) -> None:
        self._run_action(lambda: (core.change_trust(core.own_exe(), "install") or "Certificado instalado."))
        self._start_signature_worker(prompt_first_run=False)

    @on(Button.Pressed, "#cert-remove")
    def _cert_remove(self) -> None:
        self._run_action(lambda: (core.change_trust(core.own_exe(), "remove") or "Certificado removido."))
        self._start_signature_worker(prompt_first_run=False)


def run(manager: core.Manager, message: str = "", *, start_live: bool = False) -> int:
    AstralApp(manager, message, start_live=start_live).run()
    return 0
