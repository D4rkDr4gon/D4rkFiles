#!/usr/bin/env python3
"""
settings_tui.py — Settings del entorno (Mod+Shift+Space, logo de waybar).

Reemplazó al viejo menú de rofi. A la izquierda el perfil (logo de
waybar + USER_DISPLAY_NAME de user.conf, o el nombre de la cuenta) y el menú
de secciones; a la derecha la sección elegida. Modes, Webapps, Shortcuts,
VPN, Clipboard y AI Agents son las mismas vistas que las TUIs sueltas
(tools/*_tui.py), montadas acá; Displays corre hyprmon en la misma ventana y
Update corre dotfiles-update.sh igual.

Nada de lo que se cambia acá toca archivos versionados: los overrides van a
~/.config/dotfiles (ver sections/common.py).

Teclas: el menú cambia la sección al moverse; enter/tab entra a la sección,
esc vuelve al menú (en el menú, sale), q sale.

`--section <id>` abre directo en una sección (lo usa el reinicio después de
aplicar un tema, para releer los colores nuevos).

Estilo común de las TUIs: tools/dtui.py. Textos visibles en inglés.
"""

from __future__ import annotations

import functools
import html
import importlib
import json
import re
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))                                    # dtui y las TUIs sueltas
sys.path.insert(0, str(Path(__file__).resolve().parent / "sections"))   # secciones en archivos propios
from dtui import (THEME, ConfirmModal, DApp, DView, bindings_of, Field, FormModal, ImagePreview, KeyHints, bar, charge10, meter10,  # noqa: E402
                  Panel, PickModal, Table, TextModal, css, load_theme, swatches)
from dtui import enable_images  # noqa: E402
enable_images()   # textual-image para ImagePreview: tiene que cargarse antes de que arranque la app

from battery import BatteryView  # noqa: E402
from common import unsafe_gate  # noqa: E402
from common import (CURRENT_THEME, DOTFILES, HYPRLAND, THEME_SWITCH, active_theme_dir, current_theme,  # noqa: E402
                    detach, display_name, editable_theme_dir, is_user_theme, resolve_wallpaper, run, theme_dirs,
                    tilde, user_conf, wallpaper_dirs)
from colorpicker import ColorPickerView  # noqa: E402
from displays import DisplaysView  # noqa: E402
from etckeeper import EtckeeperView  # noqa: E402
from defaultapps import DefaultAppsView  # noqa: E402
from deskwidgets import DeskWidgetsView  # noqa: E402
from firewall import FirewallView  # noqa: E402
from fonts import FontsView  # noqa: E402
from inputdev import InputView  # noqa: E402
from logs import LogsView  # noqa: E402
from maintenance import MaintenanceView  # noqa: E402
from nettools import NetToolsView  # noqa: E402
from phone import PhoneView  # noqa: E402
from screenshots import ScreenshotsView  # noqa: E402
from snapshots import SnapshotsView  # noqa: E402
from startup import StartupView  # noqa: E402
from power import PowerView  # noqa: E402
from storage import StorageView  # noqa: E402
from update import UpdateView  # noqa: E402
from usbguard import UsbGuardView  # noqa: E402
from netsec import NetSecView  # noqa: E402
from repos import ReposView  # noqa: E402
from system import SystemView  # noqa: E402
from workspaces import WorkspacesView  # noqa: E402
from themeeditor import ThemeEditorView  # noqa: E402
import ntfy_conf  # noqa: E402
from rich.text import Text  # noqa: E402
from textual import work  # noqa: E402
from textual.app import ComposeResult  # noqa: E402
from textual.binding import Binding  # noqa: E402
from textual.containers import Horizontal, Vertical  # noqa: E402
from textual.widgets import ContentSwitcher, DataTable, Static  # noqa: E402

# Perfil: el mismo logo que waybar; el nombre, de user.conf (o la cuenta)
LOGO = DOTFILES / "config" / "waybar" / "logo.png"
WALLPAPER_SET = DOTFILES / "scripts" / "wallpaper-set.sh"
DND = DOTFILES / "scripts" / "dnd.sh"
FOCUS = DOTFILES / "scripts" / "focus-mode.sh"
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")


def load_view(module: str, attr: str):
    """Importa la vista de una TUI suelta (tools/<module>.py)."""
    return getattr(importlib.import_module(module), attr)


# ── Themes ────────────────────────────────────────────────

THEME_PREVIEW = DOTFILES / "scripts" / "theme-preview.sh"


class ThemesView(DView):
    """Temas (~/.config/dotfiles/themes y themes/ del repo) con preview; enter aplica. Al moverse por la lista se
    previsualiza en vivo lo liviano (borde de Hyprland y colores de kitty, scripts/theme-preview.sh,
    nada a disco); al salir de la sección o cerrar se vuelve al tema aplicado. `v` lo apaga."""

    FOCUS = "#themes"
    BINDINGS = [Binding("v", "toggle_live", "live preview")]
    DEFAULT_CSS = css("""
    #themes-panel { width: 42; }
    #theme-preview-panel { width: 1fr; }
    #theme-preview { height: 1fr; }
    #theme-info { height: auto; margin-top: 1; }
    """)

    live = True                    # vista previa en vivo (tecla v)
    previewing: Optional[str] = None   # tema que está pintado en vivo, si hay
    _pv_timer = None

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Panel(Table(id="themes", show_header=False), title="󰏘  Themes", id="themes-panel")
            yield Panel(ImagePreview(id="theme-preview"), Static(id="theme-info"),
                        title="Preview", id="theme-preview-panel")

    def on_mount(self) -> None:
        t = self.query_one("#themes", Table)
        t.add_column("Theme", key="name", width=36)
        self.themes = [(d, load_theme(d / "theme.json") | json.loads((d / "theme.json").read_text()))
                       for d in theme_dirs()]
        self.reload()

    def reload(self) -> None:
        t = self.query_one("#themes", Table)
        act = active_theme_dir()
        active = current_theme().get("name")
        row = t.cursor_row or 0
        t.clear()
        for i, (d, th) in enumerate(self.themes):
            label = Text(f"{th.get('icon', '')}  {th.get('name', d.name)}")
            if is_user_theme(d):
                label.append("  · yours", style=THEME["muted"])
            if act is not None and d == act:
                label.append("  ● active", style=THEME["status_ok"])
                row = row or i
            t.add_row(label, key=d.name)
        t.move_cursor(row=row)
        self.query_one("#themes-panel").border_subtitle = f" active: {active} " if active else ""
        self.show_preview()

    def on_data_table_row_highlighted(self, _event) -> None:
        self.show_preview()
        self.schedule_live()

    # ── vista previa en vivo ──

    def schedule_live(self) -> None:
        """Con la lista quieta 0.35 s, pinta el tema resaltado (si no es el aplicado)."""
        if self._pv_timer:
            self._pv_timer.stop()
        self._pv_timer = self.set_timer(0.35, self.live_preview) if self.live else None

    def live_preview(self) -> None:
        sel = self.selected()
        if not sel or not self.live:
            return
        d, th = sel
        if th.get("name") == current_theme().get("name"):
            return self.live_revert()   # volvió al aplicado
        if self.previewing != d.name:
            self.previewing = d.name
            self.run_preview(d.name)
        self.query_one("#themes-panel").border_subtitle = f" previewing {th.get('name', d.name)} · enter applies "

    @work(thread=True, exclusive=True, group="theme-preview")
    def run_preview(self, name: str) -> None:
        subprocess.run(["bash", str(THEME_PREVIEW), name], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=15)

    def live_revert(self) -> None:
        if self._pv_timer:
            self._pv_timer.stop()
            self._pv_timer = None
        if self.previewing:
            self.previewing = None
            self.run_preview_revert()
            active = current_theme().get("name")
            self.query_one("#themes-panel").border_subtitle = f" active: {active} " if active else ""

    @work(thread=True, exclusive=True, group="theme-preview")
    def run_preview_revert(self) -> None:
        subprocess.run(["bash", str(THEME_PREVIEW), "--revert"], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=15)

    def action_toggle_live(self) -> None:
        self.live = not self.live
        if self.live:
            self.schedule_live()
        else:
            self.live_revert()
        self.app.notify_ok("Live preview on" if self.live else "Live preview off")

    def on_hide(self) -> None:
        self.live_revert()

    def on_unmount(self) -> None:
        # El hilo del worker no sobrevive al cierre: se revierte en sincrónico
        if self.previewing:
            subprocess.run(["bash", str(THEME_PREVIEW), "--revert"], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=15)

    def selected(self):
        key = self.query_one("#themes", Table).selected_key()
        return next(((d, th) for d, th in self.themes if d.name == key), None)

    def show_preview(self) -> None:
        sel = self.selected()
        if not sel:
            return
        d, th = sel
        preview = d / "preview.png"
        self.query_one(ImagePreview).set_image(preview if preview.exists() else None)
        info = Text()
        info.append(f"{th.get('name', d.name)}\n", style=f"bold {th['primary']}")
        info.append_text(swatches(th))
        if not preview.exists():
            info.append("\nno preview image", style=THEME["muted"])
        self.query_one("#theme-info", Static).update(info)

    def hints(self) -> list[tuple[str, str]]:
        return [("enter", "apply"), ("v", "live preview " + ("on" if self.live else "off")), ("q", "quit")]

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "themes" and (sel := self.selected()):
            self.previewing = None   # theme-switch repinta todo; no hace falta revertir
            self.query_one("#themes-panel").border_subtitle = f" applying {sel[1].get('name')}… "
            self.apply(sel[0].name)

    @work(thread=True, exclusive=True)
    def apply(self, theme_dir: str) -> None:
        subprocess.run(["bash", str(THEME_SWITCH), theme_dir], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, start_new_session=True)
        # Settings se reabre para tomar los colores nuevos (THEME se lee al importar)
        self.app.call_from_thread(self.app.restart, "themes")


# ── Backgrounds ───────────────────────────────────────────

class BackgroundsView(DView):
    """Wallpapers de las carpetas de WALLPAPER_DIRS (EXTRA_WALLPAPER_DIRS de
    user.conf, ~/.local/share/backgrounds y assets/wallpapers) con preview."""

    FOCUS = "#walls"
    DEFAULT_CSS = css("""
    #walls-panel { width: 42; }
    #wall-preview-panel { width: 1fr; }
    #wall-preview { height: 1fr; }
    """)

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Panel(Table(id="walls", show_header=False), title="  Backgrounds", id="walls-panel")
            yield Panel(ImagePreview(id="wall-preview"), title="Preview", id="wall-preview-panel")

    def on_mount(self) -> None:
        t = self.query_one("#walls", Table)
        t.add_column("Wallpaper", key="name", width=36)
        seen, self.walls = set(), []
        for d in wallpaper_dirs():
            for p in sorted(d.iterdir()) if d.is_dir() else []:
                if p.suffix.lower() in IMAGE_EXT and p.name not in seen:
                    seen.add(p.name)
                    self.walls.append(p)
        self.reload()

    def reload(self) -> None:
        t = self.query_one("#walls", Table)
        cur = resolve_wallpaper(current_theme().get("wallpaper", "") or "")
        active = str(cur.resolve()) if cur else ""
        t.clear()
        row = 0
        for i, p in enumerate(self.walls):
            label = Text(p.stem)
            if str(p.resolve()) == active:
                label.append("  ● active", style=THEME["status_ok"])
                row = i
            t.add_row(label, key=str(p))
        t.move_cursor(row=row)
        self.query_one("#walls-panel").border_subtitle = (f" {len(self.walls)} wallpapers " if self.walls else
                                                          " none: add images to ~/.local/share/backgrounds ")
        self.show_preview()

    def on_data_table_row_highlighted(self, _event) -> None:
        self.show_preview()

    def show_preview(self) -> None:
        key = self.query_one("#walls", Table).selected_key()
        if key:
            self.query_one(ImagePreview).set_image(Path(key))
            self.query_one("#wall-preview-panel").border_subtitle = f" {Path(key).name} "

    def hints(self) -> list[tuple[str, str]]:
        return [("enter", "apply"), ("q", "quit")]

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "walls":
            detach(["bash", str(WALLPAPER_SET), event.row_key.value])
            self.app.notify_ok(f"Background: {Path(event.row_key.value).stem}")
            self.set_timer(1.5, self.reload)


# ── Notifications ─────────────────────────────────────────

class NotificationsView(DView):
    """Historial de dunst + No Molestar (scripts/dnd.sh) + cliente de ntfy (tools/ntfy_conf.py)."""

    FOCUS = "#history"
    PANES = ("history", "dnd", "ntfy")
    DEFAULT_CSS = css("""
    #history-panel { height: 1fr; }
    #notif-bottom { height: auto; max-height: 62%%; }
    #dnd-panel, #ntfy-panel { height: auto; max-height: 100%%; width: 1fr; }
    #dnd, #ntfy { height: auto; max-height: 100%%; }
    """)
    BINDINGS = [
        Binding("tab", "switch", show=False),
        Binding("shift+tab", "switch(-1)", show=False),
        Binding("c", "clear", "clear all"),
        Binding("a", "ntfy_add", show=False, description="ntfy: add a topic"),
        Binding("e", "ntfy_edit", show=False, description="ntfy: edit the topic"),
        Binding("d", "ntfy_delete", show=False, description="ntfy: delete the topic"),
        Binding("r", "ntfy_recent", show=False, description="ntfy: recent messages of the topic"),
        Binding("j", "down", show=False),
        Binding("k", "up", show=False),
    ]

    def compose(self) -> ComposeResult:
        yield Panel(Table(id="history"), title="  Notifications", id="history-panel")
        with Horizontal(id="notif-bottom"):
            yield Panel(Table(id="dnd", show_header=False), title="󰂛  Do Not Disturb", id="dnd-panel")
            yield Panel(Table(id="ntfy", show_header=False), title="󰂚  ntfy", id="ntfy-panel")

    def on_mount(self) -> None:
        h = self.query_one("#history", Table)
        h.add_column("App", key="app", width=18)
        h.add_column("Summary", key="summary", width=40)
        h.add_column("Body", key="body", width=50)
        d = self.query_one("#dnd", Table)
        d.add_column("", key="label", width=34)
        d.add_column("", key="extra", width=30)
        nt = self.query_one("#ntfy", Table)
        nt.add_column("", key="label", width=26)
        nt.add_column("", key="extra", width=44)
        self.ntfy: dict = {}
        self.ntfy_health = (False, "checking…")
        self.reload()

    def reload(self) -> None:
        self.items = []
        try:
            data = json.loads(run(["dunstctl", "history"]).stdout or "{}")
            self.items = [{k: n.get(k, {}).get("data", "") for k in ("id", "appname", "summary", "body")}
                          for n in data.get("data", [[]])[0]]
            # dunst guarda el markup tal cual (&lt;b&gt;, <i>…): texto plano para mostrar
            for n in self.items:
                for k in ("summary", "body"):
                    n[k] = re.sub(r"<[^>]+>", "", html.unescape(html.unescape(str(n[k]))))
        except ValueError:
            pass
        h = self.query_one("#history", Table)
        row = h.cursor_row or 0
        h.clear()
        for n in self.items:
            h.add_row(n["appname"], n["summary"], Text(" ".join(n["body"].split()), style=THEME["muted"]),
                      key=str(n["id"]))
        if self.items:
            h.move_cursor(row=min(row, len(self.items) - 1))
        self.query_one("#history-panel").border_subtitle = (f" {len(self.items)} in history " if self.items
                                                            else " history is empty ")
        self.reload_dnd()
        self.reload_ntfy()

    def reload_dnd(self) -> None:
        try:
            st = json.loads(run(["bash", str(DND), "--status"]).stdout)
        except ValueError:
            st = {"active": False, "remaining": "", "apps": []}
        self.dnd = st
        d = self.query_one("#dnd", Table)
        row = d.cursor_row or 0
        d.clear()
        muted, ok = THEME["muted"], THEME["status_ok"]
        if st["active"]:
            d.add_row(Text("●  Do Not Disturb is on", style=f"bold {ok}"),
                      Text(f"turns off in {st['remaining']}" if st["remaining"] else "until turned off",
                           style=muted), key="toggle")
        else:
            d.add_row(Text("○  Do Not Disturb is off", style=muted), Text("enter to turn on", style=muted),
                      key="toggle")
        focus = subprocess.run(["bash", str(FOCUS), "status"], capture_output=True).returncode == 0
        d.add_row(Text("●  Focus mode is on" if focus else "○  Focus mode is off",
                       style=f"bold {ok}" if focus else muted),
                  Text("Do Not Disturb + hides music, weather, phone and money widgets · enter to "
                       + ("turn off" if focus else "turn on"), style=muted), key="focus")
        for key, label in (("t3600", "On for 1 hour"), ("t7200", "On for 2 hours"),
                           ("tmorning", "On until tomorrow 08:00"), ("tcustom", "On for a custom time…")):
            d.add_row(f"⏱  {label}", "", key=key)
        for a in st["apps"]:
            d.add_row(Text(f"{'✓' if a['enabled'] else '○'}  Silence {a['app']}"),
                      Text("silenced" if a["enabled"] else "allowed", style=ok if a["enabled"] else muted),
                      key=f"app:{a['app']}")
        d.add_row(Text("+  Silence an app…", style=THEME["primary"]), "", key="add")
        d.move_cursor(row=min(row, d.row_count - 1))
        self.query_one("#dnd-panel").border_subtitle = " on " if st["active"] else " off "

    def pane(self) -> str:
        f = self.app.focused
        return f.id if isinstance(f, Table) and f.id in self.PANES else "history"

    def in_dnd(self) -> bool:
        return self.pane() == "dnd"

    def hints(self) -> list[tuple[str, str]]:
        if self.pane() == "dnd":
            return [("enter", "select"), ("tab", "ntfy"), ("q", "quit")]
        if self.pane() == "ntfy":
            key = self.query_one("#ntfy", Table).selected_key() or ""
            if key.startswith("t:"):
                return [("enter", "on/off"), ("e", "edit"), ("r", "recent"), ("d", "delete"), ("a", "add"),
                        ("tab", "history"), ("q", "quit")]
            return [("enter", "select"), ("a", "add topic"), ("tab", "history"), ("q", "quit")]
        return [("enter", "read"), ("c", "clear all"), ("tab", "do not disturb"), ("q", "quit")]

    def action_switch(self, step: int = 1) -> None:
        i = (self.PANES.index(self.pane()) + step) % len(self.PANES)
        self.query_one(f"#{self.PANES[i]}", Table).focus()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "ntfy":
            self.update_hints()

    # ── ntfy (backend: tools/ntfy_conf.py) ──

    @work(thread=True, exclusive=True, group="ntfy")
    def reload_ntfy(self, check_server: bool = True) -> None:
        st = ntfy_conf.status()
        health = ntfy_conf.health() if check_server else self.ntfy_health
        self.app.call_from_thread(self.paint_ntfy, st, health)

    def paint_ntfy(self, st: dict, health: tuple[bool, str]) -> None:
        self.ntfy, self.ntfy_health = st, health
        muted, ok, err = THEME["muted"], THEME["status_ok"], THEME["status_error"]
        svc = st["service"]
        rows: list = []
        if not svc["installed"]:
            rows.append(("svc", [Text("✗  ntfy is not installed", style=err), Text("AUR: ntfysh-bin", style=muted)]))
        else:
            rows.append(("svc", [Text("●  Client running" if svc["active"] else f"○  Client {svc['state']}",
                                      style=f"bold {ok}" if svc["active"] else muted),
                                 Text(("✓ server " if health[0] else "✗ server ") + health[1],
                                      style=ok if health[0] else err)]))
        auth = {"token": "token ••••", "user": "user + password", "none": "no auth"}[st["auth"]]
        host = st["host"].split("://", 1)[-1] or "not set"
        rows += [("server", ["󰒍  Server & credentials", Text(f"{host} · {auth}", style=muted)]),
                 ("urgency", ["󰀦  Priority → urgency", Text(ntfy_conf.URGENCY_MODES[st["urgency"]], style=muted)]),
                 ("preview", ["▶  Preview a priority…", Text("local popup, nothing is sent", style=muted)]),
                 ("log", ["≡  Client log", Text("journalctl --user -u ntfy-client", style=muted)]),
                 ("hdr:topics", [Text(f"Topics · {sum(t['enabled'] for t in st['topics'])}/{len(st['topics'])} on",
                                      style=f"bold {THEME['primary']}"), ""])]
        for t in st["topics"]:
            extra = ([f"≥ {t['min_priority']}"] if t["min_priority"] != "min" else []) + \
                    ([t["label"]] if t["label"] else [])
            rows.append((f"t:{t['topic']}", [Text(f"{'✓' if t['enabled'] else '○'}  {t['topic']}",
                                                  style="" if t["enabled"] else muted),
                                             Text(" · ".join(extra) or "all priorities", style=muted)]))
        rows.append(("add", [Text("+  Add a topic…", style=THEME["primary"]), ""]))
        self.query_one("#ntfy", Table).set_rows(rows)
        self.query_one("#ntfy-panel").border_subtitle = " running " if svc["active"] else " stopped "
        self.update_hints()

    @work(thread=True, exclusive=True, group="ntfy-apply")
    def ntfy_change(self, fn, msg: str = "") -> None:
        """Guarda ntfy.json, regenera client.yml y reinicia el cliente si estaba corriendo."""
        try:
            fn()
            good, err = ntfy_conf.apply()
        except OSError as e:
            good, err = False, str(e)
        call = self.app.call_from_thread
        if not good:
            call(self.app.notify_err, err)
        elif msg:
            call(self.app.notify_ok, msg)
        call(self.paint_ntfy, ntfy_conf.status(), self.ntfy_health)

    def ntfy_topic(self) -> Optional[dict]:
        if self.pane() != "ntfy":
            return None
        key = self.query_one("#ntfy", Table).selected_key() or ""
        return next((t for t in self.ntfy.get("topics", []) if f"t:{t['topic']}" == key), None)

    def ntfy_topic_form(self, t: Optional[dict]) -> None:
        old = t["topic"] if t else ""
        names = {x["topic"] for x in self.ntfy.get("topics", [])} - {old}

        def check(v: dict) -> Optional[str]:
            if v["topic"] in names:
                return "That topic is already in the list"
            return ntfy_conf.valid_topic(v["topic"])

        def done(v: Optional[dict]) -> None:
            if not v:
                return
            new = {"topic": v["topic"], "enabled": v["enabled"] == "on", "min_priority": v["min_priority"],
                   "label": v["label"].strip()}

            def upd(c: dict) -> None:
                if old:
                    c["topics"] = [new if x["topic"] == old else x for x in c["topics"]]
                else:
                    c["topics"].append(new)
            self.ntfy_change(lambda: ntfy_conf.update(upd), msg=f"{new['topic']} saved")

        t = t or {"topic": "", "enabled": True, "min_priority": "min", "label": ""}
        self.app.push_screen(FormModal("Edit topic" if old else "Subscribe to a topic", [
            Field("topic", "Topic", t["topic"], placeholder="e.g. homelab-alerts"),
            Field("enabled", "Notifications", "on" if t["enabled"] else "off",
                  choices=[("On", "on"), ("Off (keep it in the list)", "off")]),
            Field("min_priority", "Minimum priority", t["min_priority"],
                  choices=[(p if p != "min" else "min (every message)", p) for p in ntfy_conf.PRIORITIES]),
            Field("label", "Title when the message has none", t["label"], placeholder="(the topic name)"),
        ], hint="ctrl+s save · esc cancel", validate=check), done)

    def ntfy_server_form(self) -> None:
        cur = self.ntfy.get("auth", "none")
        cur_user = ntfy_conf.auth_user()

        def check(v: dict) -> Optional[str]:
            err = ntfy_conf.valid_host(v["host"].strip())
            if err:
                return err
            if v["mode"] == "token" and cur != "token" and not v["token"].strip():
                return "Paste the access token"
            if v["mode"] == "user" and not v["user"].strip():
                return "The user is missing"
            return None

        def done(v: Optional[dict]) -> None:
            if not v:
                return

            def fn() -> None:
                ntfy_conf.update(lambda c: c.update(host=v["host"].strip().rstrip("/")))
                if v["mode"] != cur or v["token"] or v["password"] or v["user"].strip() != cur_user:
                    ntfy_conf.set_auth(v["mode"], token=v["token"].strip(), user=v["user"].strip(),
                                       password=v["password"])
            self.ntfy_change(fn, msg="ntfy server saved")
            self.set_timer(1.5, self.reload_ntfy)

        self.app.push_screen(FormModal("ntfy server", [
            Field("host", "Server URL", self.ntfy.get("host", ""), placeholder="https://ntfy.example.com"),
            Field("mode", "Authentication", cur, choices=[("Access token", "token"), ("User + password", "user"),
                                                         ("None (public topics)", "none")]),
            Field("token", "Access token", placeholder="(empty = keep the current one)" if cur == "token"
                  else "tk_…", password=True),
            Field("user", "User", cur_user),
            Field("password", "Password", placeholder="(empty = keep the current one)" if cur == "user" else "",
                  password=True),
        ], hint="secrets stay only in ~/.config/ntfy/client.yml (600) · ctrl+s save", validate=check), done)

    def action_ntfy_add(self) -> None:
        if self.pane() == "ntfy":
            self.ntfy_topic_form(None)

    def action_ntfy_edit(self) -> None:
        t = self.ntfy_topic()
        if t:
            self.ntfy_topic_form(t)

    def action_ntfy_delete(self) -> None:
        t = self.ntfy_topic()
        if not t:
            return

        def done(yes: Optional[bool]) -> None:
            if yes:
                self.ntfy_change(lambda: ntfy_conf.update(
                    lambda c: c.update(topics=[x for x in c["topics"] if x["topic"] != t["topic"]])),
                    msg=f"{t['topic']} removed")
        self.app.push_screen(ConfirmModal("Delete topic", f"Stop following {t['topic']} and remove it?"), done)

    def action_ntfy_recent(self) -> None:
        t = self.ntfy_topic()
        if t:
            self.app.notify_ok(f"Reading {t['topic']}…")
            self.ntfy_recent(t["topic"])

    @work(thread=True, exclusive=True, group="ntfy-recent")
    def ntfy_recent(self, topic: str) -> None:
        msgs, err = ntfy_conf.recent(topic)
        self.app.call_from_thread(self.app.push_screen, TextModal(
            f"{topic} · last 24 h", ntfy_conf.format_recent(topic, msgs, err), end=False))

    @work(thread=True, exclusive=True, group="ntfy-svc")
    def ntfy_service(self, on: bool) -> None:
        good, err = ntfy_conf.set_service(on)
        if good:
            self.app.call_from_thread(self.app.notify_ok, "ntfy client started" if on else "ntfy client stopped")
        else:
            self.app.call_from_thread(self.app.notify_err, err)
        st = ntfy_conf.status()
        self.app.call_from_thread(self.paint_ntfy, st, ntfy_conf.health())

    def ntfy_selected(self, key: str) -> None:
        if key == "svc" and self.ntfy.get("service", {}).get("installed"):
            on = not self.ntfy["service"]["active"]
            msg = ("Start the ntfy client and run it at login?" if on
                   else "Stop the ntfy client and don't start it at login?")
            self.app.push_screen(ConfirmModal("ntfy client", msg), lambda yes: yes and self.ntfy_service(on))
        elif key == "server":
            self.ntfy_server_form()
        elif key == "urgency":
            modes = list(ntfy_conf.URGENCY_MODES)
            nxt = modes[(modes.index(self.ntfy["urgency"]) + 1) % len(modes)]
            self.ntfy_change(lambda: ntfy_conf.update(lambda c: c.update(urgency=nxt)),
                             msg=f"Priority → urgency: {ntfy_conf.URGENCY_MODES[nxt]}")
        elif key == "preview":
            rows = [(str(i), [p]) for i, p in enumerate(ntfy_conf.PRIORITIES, 1)]
            self.app.push_screen(PickModal("Preview a priority", ["Priority"], rows),
                                 lambda k: k and ntfy_conf.preview(int(k)))
        elif key == "log":
            self.app.push_screen(TextModal("ntfy client log", ntfy_conf.log(), end=True))
        elif key == "add":
            self.ntfy_topic_form(None)
        elif key.startswith("t:"):
            t = self.ntfy_topic()
            if t:
                on = not t["enabled"]

                def upd(c: dict) -> None:
                    for x in c["topics"]:
                        if x["topic"] == t["topic"]:
                            x["enabled"] = on
                self.ntfy_change(lambda: ntfy_conf.update(upd), msg=f"{t['topic']} {'on' if on else 'off'}")

    def action_down(self) -> None:
        if isinstance(self.app.focused, Table):
            self.app.focused.action_cursor_down()

    def action_up(self) -> None:
        if isinstance(self.app.focused, Table):
            self.app.focused.action_cursor_up()

    def action_clear(self) -> None:
        run(["dunstctl", "history-clear"])
        self.app.notify_ok("History cleared")
        self.reload()

    def dnd_cmd(self, *args: str, msg: str = "") -> None:
        run(["bash", str(DND), *args])
        if msg:
            self.app.notify_ok(msg)
        self.reload_dnd()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        key = event.row_key.value
        if event.data_table.id == "history":
            n = next((n for n in self.items if str(n["id"]) == key), None)
            if n:
                self.app.push_screen(TextModal(n["appname"] or "Notification",
                                               f"{n['summary']}\n\n{n['body']}".strip(), end=False))
            return
        if event.data_table.id == "ntfy":
            return self.ntfy_selected(key)
        if event.data_table.id != "dnd":
            return
        if key == "toggle":
            on = not self.dnd["active"]
            self.dnd_cmd("--on" if on else "--off", msg="Do Not Disturb on" if on else "Do Not Disturb off")
        elif key == "focus":
            subprocess.run(["bash", str(FOCUS), "toggle"], capture_output=True)
            self.reload_dnd()
        elif key in ("t3600", "t7200"):
            self.dnd_cmd("--timer", key[1:], msg=f"Do Not Disturb for {int(key[1:]) // 3600} h")
        elif key == "tmorning":
            now = datetime.now()
            target = now.replace(hour=8, minute=0, second=0, microsecond=0)
            if target <= now:
                target += timedelta(days=1)
            self.dnd_cmd("--timer", str(int((target - now).total_seconds())),
                         msg="Do Not Disturb until 08:00")
        elif key == "tcustom":
            def done(v: Optional[dict]) -> None:
                if v:
                    secs = int(float(v["hours"]) * 3600)
                    self.dnd_cmd("--timer", str(secs), msg=f"Do Not Disturb for {v['hours']} h")

            def check(v: dict) -> Optional[str]:
                try:
                    return None if float(v["hours"]) > 0 else "Must be greater than 0"
                except ValueError:
                    return "Hours must be a number (e.g. 3 or 1.5)"

            self.app.push_screen(FormModal("Do Not Disturb for…", [Field("hours", "Hours", placeholder="e.g. 3")],
                                           validate=check), done)
        elif key.startswith("app:"):
            self.dnd_cmd("--app-toggle", key[4:])
        elif key == "add":
            seen = sorted({n["appname"] for n in self.items if n["appname"]})
            silenced = {a["app"] for a in self.dnd["apps"]}
            rows = [("-", [Text("✎  Type a name…", style="bold")])] + [
                (a, [a]) for a in seen if a not in silenced]

            def picked(app: Optional[str]) -> None:
                if app == "-":
                    self.app.push_screen(FormModal("Silence an app", [Field("app", "App name",
                                                                             placeholder="e.g. Discord")],
                                                   validate=lambda v: None if v["app"] else "The name is missing"),
                                         lambda v: v and self.dnd_cmd("--app-add", v["app"],
                                                                      msg=f"{v['app']} silenced"))
                elif app:
                    self.dnd_cmd("--app-add", app, msg=f"{app} silenced")

            self.app.push_screen(PickModal("Silence an app", ["App (from history)"], rows), picked)


# ── Appearance ────────────────────────────────────────────

# Campos de forma del tema activo, agrupados: (clave, nombre, tipo, default,
# límites u opciones, descripción). tipo: int | float | bool | choice. Los
# defaults son los de theme-switch.sh (= cómo se veía todo antes de que el
# tema los defina). La fuente y su tamaño viven en Fonts & cursor.
SHAPE_FIELDS = [
    ("Shape", [
        ("radius", "Corner radius", "int", 10, (0, 30), "windows, waybar, dunst, gtklock, OSDs (px)"),
        ("border_size", "Border width", "int", 2, (0, 6), "window border (px)"),
        ("border_style", "Border style", "choice", "solid", ("solid", "gradient", "rotating"),
         "solid = primary · gradient = primary → secondary · rotating = spins"),
        ("border_angle", "Gradient angle", "int", 45, (0, 359), "degrees (gradient / rotating)"),
        ("gaps_in", "Inner gaps", "int", 4, (0, 30), "between windows (px)"),
        ("gaps_out", "Outer gaps", "int", 8, (0, 60), "between windows and screen edge (px)"),
    ]),
    ("Transparency", [
        ("opacity", "Opacity", "float", 0.80, (0.5, 1.0),
         "kitty base; other apps +0.05 (≥ 0.98 = fully opaque)"),
        ("inactive_opacity", "Inactive opacity", "float", 0.95, (0.5, 1.0), "windows without focus"),
        ("dim_inactive", "Dim inactive", "bool", False, None, "darken windows without focus"),
        ("dim_strength", "Dim strength", "float", 0.5, (0.0, 1.0), "how much they darken"),
    ]),
    ("Blur", [
        ("blur_enabled", "Blur", "bool", True, None, "Hyprland background blur"),
        ("blur_size", "Blur size", "int", 6, (1, 20), "blur radius"),
        ("blur_passes", "Blur passes", "int", 2, (1, 6), "more passes = smoother, heavier"),
        ("blur_noise", "Noise", "float", 0.0117, (0.0, 1.0), "grain over the blur (frosted glass)"),
        ("blur_contrast", "Contrast", "float", 0.8916, (0.0, 2.0), "contrast of what's behind"),
        ("blur_brightness", "Brightness", "float", 1.0, (0.0, 2.0), "brightness of what's behind"),
        ("blur_vibrancy", "Vibrancy", "float", 0.1696, (0.0, 1.0), "saturation of what's behind"),
        ("blur_popups", "Blur popups", "bool", False, None, "menus and tooltips too"),
    ]),
    ("Shadow", [
        ("shadow_enabled", "Shadow", "bool", True, None, "window shadow"),
        ("shadow_style", "Shadow style", "choice", "dark", ("dark", "glow"), "dark = classic · glow = primary halo"),
        ("shadow_range", "Shadow range", "int", 8, (0, 50), "size (px)"),
        ("shadow_power", "Shadow falloff", "int", 3, (1, 4), "1 = soft · 4 = sharp"),
    ]),
    ("Motion", [
        ("animations", "Animations", "choice", "smooth", ("smooth", "snappy", "bouncy", "off"),
         "smooth = default · snappy = fast · bouncy = overshoot + popin"),
    ]),
]
SHAPE = {f[0]: f for _g, fields in SHAPE_FIELDS for f in fields}


class AppearanceView(DView):
    """Forma del tema activo (bordes, gaps, opacidad, blur, sombra,
    animaciones): se guarda en su copia de ~/.config/dotfiles/themes/ y se
    reaplica con theme-switch.sh, así llega a todas las apps sin tocar themes/
    del repo. r vuelve al default."""

    FOCUS = "#shape"
    BINDINGS = [Binding("r", "reset", "reset to default")]

    def compose(self) -> ComposeResult:
        yield Panel(Table(id="shape"), title="󰉼  Appearance", id="shape-panel")

    def on_mount(self) -> None:
        t = self.query_one("#shape", Table)
        t.add_column("Setting", key="name", width=22)
        t.add_column("Value", key="value", width=14)
        t.add_column("", key="desc", width=80)
        self.reload()
        t.first_selectable(t.cursor_row or 0)

    def theme_data(self) -> dict:
        d = active_theme_dir()
        return json.loads((d / "theme.json").read_text()) if d else {}

    @staticmethod
    def fmt(kind: str, value) -> str:
        if kind == "bool":
            return "on" if value in (True, "true") else "off"
        if kind == "float":
            return f"{float(value):.4g}"
        return str(value)

    def reload(self) -> None:
        t = self.query_one("#shape", Table)
        data = self.theme_data()
        row = t.cursor_row or 0
        t.clear()
        for group, fields in SHAPE_FIELDS:
            if t.row_count:
                t.add_row("", "", "", key=f"gap:{group}")
            t.add_row(Text(group.upper(), style=f"bold {THEME['primary']}"), "", "", key=f"hdr:{group}")
            for key, name, kind, default, _lim, desc in fields:
                custom = key in data
                v = Text(self.fmt(kind, data.get(key, default)), style="bold" if custom else THEME["muted"])
                t.add_row(f"  {name}", v, Text(desc, style=THEME["muted"]), key=key)
        t.move_cursor(row=min(row, t.row_count - 1))
        d = active_theme_dir()
        self.query_one("#shape-panel").border_subtitle = (f" theme: {d.name}{' (yours)' if is_user_theme(d) else ''}"
                                                          " · bold = set by the theme, dim = default "
                                                          if d else " no active theme ")

    def hints(self) -> list[tuple[str, str]]:
        return [("enter", "edit"), ("r", "reset"), ("q", "quit")]

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id != "shape" or str(event.row_key.value) not in SHAPE:
            return
        key = str(event.row_key.value)
        _k, name, kind, default, lim, _desc = SHAPE[key]
        d = active_theme_dir()
        if not d:
            return self.app.notify_err("No active theme found")
        current = self.theme_data().get(key, default)
        if kind == "bool":
            return self.save(d, key, not (current in (True, "true")))
        if kind == "choice":
            rows = [(o, [Text(("● " if o == current else "  ") + o, style="bold" if o == current else "")])
                    for o in lim]
            return self.app.push_screen(PickModal(f"{name} · {d.name}", [name], rows),
                                        lambda v: v and self.save(d, key, v))
        lo, hi = lim
        conv = int if kind == "int" else float

        def check(v: dict) -> Optional[str]:
            try:
                n = conv(v["value"])
            except ValueError:
                return f"Must be a {'whole ' if kind == 'int' else ''}number"
            return None if lo <= n <= hi else f"Must be between {lo} and {hi}"

        def done(v: Optional[dict]) -> None:
            if v:
                self.save(d, key, conv(v["value"]))

        self.app.push_screen(FormModal(f"{name} · {d.name}", [Field("value", f"Value ({lo}–{hi})", str(current))],
                                       hint="Saved in your copy of the theme (~/.config/dotfiles/themes) "
                                            "and applied to every app.",
                                       validate=check), done)

    def action_reset(self) -> None:
        key, d = self.query_one("#shape", Table).selected_key(), active_theme_dir()
        if not d or key not in SHAPE or key not in self.theme_data():
            return
        self.save(d, key, None)

    def save(self, d: Path, key: str, value) -> None:
        """Escribe (o borra, con value=None) el campo en la copia editable del
        tema (~/.config/dotfiles/themes) y reaplica."""
        d = editable_theme_dir(d)
        if d is None:
            return self.app.notify_err("Could not make an editable copy of the theme")
        f = d / "theme.json"
        data = json.loads(f.read_text())
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
        tmp = f.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, f)
        self.query_one("#shape-panel").border_subtitle = " applying… "
        self.apply(d.name)

    @work(thread=True, exclusive=True)
    def apply(self, theme_dir: str) -> None:
        subprocess.run(["bash", str(THEME_SWITCH), theme_dir], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, start_new_session=True)
        self.app.call_from_thread(self.app.restart, "appearance")


# ── Audio ─────────────────────────────────────────────────

def audio_nodes() -> list[dict]:
    """Salidas y entradas de PipeWire: [{id, kind (sink|source), desc}]."""
    try:
        dump = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    out = []
    for n in dump:
        props = (n.get("info") or {}).get("props") or {}
        cls = props.get("media.class")
        if n.get("type") == "PipeWire:Interface:Node" and cls in ("Audio/Sink", "Audio/Source"):
            out.append({"id": n["id"], "kind": "sink" if cls == "Audio/Sink" else "source",
                        "desc": props.get("node.description") or props.get("node.name", "?")})
    return out


def default_id(kind: str) -> Optional[int]:
    r = run(["wpctl", "inspect", f"@DEFAULT_AUDIO_{kind.upper()}@"])
    m = re.match(r"id (\d+),", r.stdout)
    return int(m.group(1)) if m else None


def volume(target: str) -> tuple[float, bool]:
    """(volumen 0-1.5, silenciado) de un nodo o @DEFAULT_AUDIO_SINK@."""
    r = run(["wpctl", "get-volume", str(target)])
    m = re.search(r"Volume: ([\d.]+)", r.stdout)
    return (float(m.group(1)) if m else 0.0), "MUTED" in r.stdout


class AudioView(DView):
    """Salidas y entradas (wpctl): enter la hace la predeterminada, ←/→ o -/+
    cambian el volumen, m silencia."""

    FOCUS = "#outputs"
    DEFAULT_CSS = css("""
    #outputs-panel, #inputs-panel { height: auto; max-height: 50%%; }
    AudioView DataTable { height: auto; max-height: 100%%; }
    """)
    BINDINGS = [
        Binding("tab", "switch", show=False),
        Binding("shift+tab", "switch", show=False),
        Binding("left,minus", "vol(-5)", "volume -"),
        Binding("right,plus,equals_sign", "vol(5)", "volume +"),
        Binding("m", "mute", "mute"),
        Binding("j", "down", show=False),
        Binding("k", "up", show=False),
    ]

    def compose(self) -> ComposeResult:
        yield Panel(Table(id="outputs"), title="󰓃  Outputs", id="outputs-panel")
        yield Panel(Table(id="inputs"), title="󰍬  Inputs", id="inputs-panel")

    def on_mount(self) -> None:
        for tid in ("outputs", "inputs"):
            t = self.query_one(f"#{tid}", Table)
            t.add_column("Device", key="name", width=52)
            t.add_column("Volume", key="vol", width=28)
        self.reload()

    def reload(self) -> None:
        nodes = audio_nodes()
        for kind, tid in (("sink", "outputs"), ("source", "inputs")):
            t = self.query_one(f"#{tid}", Table)
            row = t.cursor_row or 0
            t.clear()
            dflt = default_id(kind)
            for n in (n for n in nodes if n["kind"] == kind):
                vol, muted = volume(n["id"])
                name = Text(f"{'●' if n['id'] == dflt else '○'}  {n['desc']}",
                            style=f"bold {THEME['status_ok']}" if n["id"] == dflt else "")
                v = bar(min(vol, 1.0) * 100, 14)
                v.append(f" {vol * 100:3.0f}%", style="bold")
                if muted:
                    v = Text("󰝟  muted", style=THEME["status_warn"])
                t.add_row(name, v, key=str(n["id"]))
            if t.row_count:
                t.move_cursor(row=min(row, t.row_count - 1))
            self.query_one(f"#{tid}-panel").border_subtitle = "" if t.row_count else " no devices "

    def table(self) -> Table:
        f = self.app.focused
        return f if isinstance(f, Table) and f.id in ("outputs", "inputs") else self.query_one("#outputs", Table)

    def hints(self) -> list[tuple[str, str]]:
        return [("enter", "set default"), ("←/→", "volume"), ("m", "mute"), ("tab", "inputs/outputs"),
                ("q", "quit")]

    def action_switch(self) -> None:
        self.query_one("#inputs" if self.table().id == "outputs" else "#outputs", Table).focus()

    def action_down(self) -> None:
        self.table().action_cursor_down()

    def action_up(self) -> None:
        self.table().action_cursor_up()

    def action_vol(self, step: int) -> None:
        if key := self.table().selected_key():
            run(["wpctl", "set-volume", "-l", "1.5", key, f"{abs(step)}%{'+' if step > 0 else '-'}"])
            self.reload()

    def action_mute(self) -> None:
        if key := self.table().selected_key():
            run(["wpctl", "set-mute", key, "toggle"])
            self.reload()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id in ("outputs", "inputs"):
            run(["wpctl", "set-default", event.row_key.value])
            self.app.notify_ok("Default device changed")
            self.reload()


# ── Wi-Fi ─────────────────────────────────────────────────

def signal_bars(pct: int) -> Text:
    """▂▄▆█ según la señal (cuatro escalones), coloreado por calidad."""
    n = 4 if pct >= 75 else 3 if pct >= 50 else 2 if pct >= 25 else 1
    c = THEME["status_ok"] if pct >= 50 else THEME["status_warn"] if pct >= 25 else THEME["status_error"]
    t = Text()
    for i, ch in enumerate("▂▄▆█"):
        t.append(ch, style=c if i < n else THEME["border"])
    return t


def split_terse(line: str) -> list[str]:
    """`nmcli -t` separa con ':' y escapa los ':' internos como '\\:'."""
    return [p.replace("\\:", ":") for p in re.split(r"(?<!\\):", line)]


def wifi_device() -> Optional[str]:
    for line in run(["nmcli", "-t", "-f", "DEVICE,TYPE", "dev"]).stdout.splitlines():
        dev, _, kind = line.partition(":")
        if kind == "wifi":
            return dev
    return None


class WifiView(DView):
    """Estado de la conexión + redes (la actual, las guardadas, el resto por
    señal). enter conecta (pide contraseña si hace falta) o desconecta."""

    FOCUS = "#wifi-list"
    DEFAULT_CSS = css("""
    #wifi-status-panel { height: auto; }
    #wifi-status { height: auto; }
    #wifi-list-panel { height: 1fr; }
    """)
    BINDINGS = [
        Binding("d", "disconnect", "disconnect"),
        Binding("f", "forget", "forget"),
        Binding("r", "rescan", "rescan"),
        Binding("w", "radio", "wi-fi on/off"),
        Binding("o", "impala", "impala"),
    ]

    def compose(self) -> ComposeResult:
        yield Panel(Static(id="wifi-status"), title="󰖩  Wi-Fi", id="wifi-status-panel")
        yield Panel(Table(id="wifi-list"), title="Networks", id="wifi-list-panel")

    def on_mount(self) -> None:
        t = self.query_one("#wifi-list", Table)
        t.add_column("", key="sig", width=6)
        t.add_column("Network", key="ssid", width=36)
        t.add_column("Security", key="sec", width=14)
        t.add_column("Band", key="band", width=8)
        t.add_column("", key="state", width=30)
        self.nets: dict[str, dict] = {}
        self.reload()
        self.set_interval(10, self.tick)

    def tick(self) -> None:
        if self.visible_now and not self.busy:
            self.reload()

    busy = ""

    def reload(self, rescan: bool = False) -> None:
        self.load(rescan)

    @work(thread=True, exclusive=True, group="wifi")
    def load(self, rescan: bool = False) -> None:
        dev = wifi_device()
        radio = run(["nmcli", "radio", "wifi"]).stdout.strip() == "enabled"
        nets: dict[str, dict] = {}
        if radio:
            args = ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY,CHAN,RATE", "dev", "wifi", "list"]
            if rescan:
                args += ["--rescan", "yes"]
            for line in subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.splitlines():
                f = split_terse(line)
                if len(f) < 6 or not f[1]:
                    continue
                n = {"active": f[0] == "*", "ssid": f[1], "signal": int(f[2] or 0), "sec": f[3],
                     "chan": int(f[4] or 0), "rate": f[5]}
                old = nets.get(n["ssid"])
                if not old or n["active"] or (n["signal"] > old["signal"] and not old["active"]):
                    nets[n["ssid"]] = n
        saved = {split_terse(l)[0] for l in run(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"]).stdout.splitlines()
                 if l.endswith(":802-11-wireless")}
        ip = ""
        if dev:
            for l in run(["nmcli", "-t", "-f", "IP4.ADDRESS", "dev", "show", dev]).stdout.splitlines():
                ip = l.partition(":")[2].split("/")[0]
                break
        self.app.call_from_thread(self.show, dev, radio, nets, saved, ip)

    def show(self, dev: Optional[str], radio: bool, nets: dict, saved: set, ip: str) -> None:
        self.nets, self.saved = nets, saved
        ok, muted = THEME["status_ok"], THEME["muted"]
        cur = next((n for n in nets.values() if n["active"]), None)
        st = Text()
        if not dev:
            st.append("○  no Wi-Fi adapter found", style=muted)
        elif not radio:
            st.append("○  Wi-Fi is off", style=muted)
            st.append("   press w to turn it on", style=muted)
        elif cur:
            st.append(f"●  Connected to {cur['ssid']}   ", style=f"bold {ok}")
            st.append_text(signal_bars(cur["signal"]))
            st.append(f" {cur['signal']}%\n", style=ok)
            band = "5 GHz" if cur["chan"] > 14 else "2.4 GHz"
            st.append(f"   {ip or 'no IP yet'} · {dev} · channel {cur['chan']} ({band}) · {cur['rate']}",
                      style=muted)
        else:
            st.append("○  Not connected", style=muted)
            st.append(f"   {dev}", style=muted)
        if self.busy:
            st.append(f"\n   {self.busy}", style=THEME["status_warn"])
        self.query_one("#wifi-status", Static).update(st)

        t = self.query_one("#wifi-list", Table)
        prev = t.selected_key()
        t.clear()
        order = sorted(nets.values(), key=lambda n: (not n["active"], n["ssid"] not in saved, -n["signal"]))
        for n in order:
            secure = n["sec"] not in ("", "--")
            sec = Text(f" {n['sec']}" if secure else "open", style=muted if secure else THEME["status_warn"])
            if n["active"]:
                state = Text("● connected", style=f"bold {ok}")
            elif n["ssid"] in saved:
                state = Text("saved", style=ok)
            else:
                state = Text("")
            name = Text(n["ssid"], style=f"bold {ok}" if n["active"] else "")
            t.add_row(signal_bars(n["signal"]), name, sec, Text("5G" if n["chan"] > 14 else "2.4G", style=muted),
                      state, key=n["ssid"])
        keys = [n["ssid"] for n in order]
        t.move_cursor(row=keys.index(prev) if prev in keys else 0)
        self.query_one("#wifi-list-panel").border_subtitle = (f" {len(nets)} networks · {len(saved)} saved "
                                                              if radio else " wi-fi off ")
        self.update_hints()

    def hints(self) -> list[tuple[str, str]]:
        return [("enter", "connect"), ("d", "disconnect"), ("f", "forget"), ("r", "rescan"), ("w", "on/off"),
                ("o", "impala"), ("q", "quit")]

    # ── acciones ──

    def set_busy(self, msg: str) -> None:
        self.busy = msg
        self.reload()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id != "wifi-list":
            return
        n = self.nets.get(str(event.row_key.value))
        if not n:
            return
        if n["active"]:
            return self.app.notify_ok(f"Already connected to {n['ssid']}")
        if n["ssid"] in self.saved or n["sec"] in ("", "--"):
            return self.connect(n["ssid"])

        def done(v: Optional[dict]) -> None:
            if v:
                self.connect(n["ssid"], v["password"])

        self.app.push_screen(FormModal(f"Connect to {n['ssid']}",
                                       [Field("password", f"Password ({n['sec']})", password=True)],
                                       validate=lambda v: None if len(v["password"]) >= 8 else
                                       "WPA passwords have at least 8 characters"), done)

    @work(thread=True, exclusive=True, group="wifi-action")
    def connect(self, ssid: str, password: str = "") -> None:
        self.app.call_from_thread(self.set_busy, f"connecting to {ssid}…")
        if ssid in self.saved and not password:
            args = ["nmcli", "con", "up", "id", ssid]
        else:
            args = ["nmcli", "dev", "wifi", "connect", ssid] + (["password", password] if password else [])
        r = subprocess.run(args, capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            self.app.call_from_thread(self.app.notify_ok, f"Connected to {ssid}")
        else:
            err = (r.stderr or r.stdout).strip().splitlines()
            self.app.call_from_thread(self.app.notify_err, err[-1] if err else "connection failed")
        self.app.call_from_thread(self.set_busy, "")

    def action_disconnect(self) -> None:
        dev = wifi_device()
        if dev:
            r = run(["nmcli", "dev", "disconnect", dev])
            self.app.notify_ok("Wi-Fi disconnected") if r.returncode == 0 else self.app.notify_err(r.stderr.strip())
            self.reload()

    def action_forget(self) -> None:
        ssid = self.query_one("#wifi-list", Table).selected_key()
        if not ssid or ssid not in self.saved:
            return self.app.notify_err("That network is not saved")

        def done(yes: bool) -> None:
            if yes:
                run(["nmcli", "con", "delete", "id", ssid])
                self.app.notify_ok(f"{ssid} forgotten")
                self.reload()

        self.app.push_screen(ConfirmModal("Forget network", f"Forget {ssid} and its saved password?"), done)

    def action_rescan(self) -> None:
        self.busy = "scanning…"
        self.reload(rescan=True)
        self.set_timer(6, lambda: setattr(self, "busy", ""))

    def action_radio(self) -> None:
        on = run(["nmcli", "radio", "wifi"]).stdout.strip() == "enabled"
        run(["nmcli", "radio", "wifi", "off" if on else "on"])
        self.app.notify_ok("Wi-Fi off" if on else "Wi-Fi on")
        self.set_timer(1.5, self.reload)

    def action_impala(self) -> None:
        if not shutil.which("impala"):
            return self.app.notify_err("impala is not installed")
        with self.app.suspend():
            subprocess.run(["impala"])
        self.reload()


# ── Bluetooth ─────────────────────────────────────────────

BT_ICONS = {"audio-headset": "󰋋", "audio-headphones": "󰋋", "audio-card": "󰓃", "input-keyboard": "󰌌",
            "input-mouse": "󰍽", "input-gaming": "󰊴", "input-tablet": "󰓶", "phone": "󰏲", "computer": "󰟀",
            "video-display": "󰔂", "multimedia-player": "󰐌", "printer": "󰐪", "camera-photo": "󰄀"}


def bt_info(mac: str) -> dict:
    """Datos de `bluetoothctl info` que se muestran."""
    out = run(["bluetoothctl", "info", mac]).stdout
    get = lambda k: (m.group(1).strip() if (m := re.search(rf"^\s*{k}: (.*)$", out, re.M)) else "")  # noqa: E731
    battery = re.search(r"Battery Percentage: 0x[0-9a-f]+ \((\d+)\)", out)
    return {"mac": mac, "name": get("Name") or get("Alias") or mac, "icon": get("Icon"),
            "paired": get("Paired") == "yes", "trusted": get("Trusted") == "yes",
            "connected": get("Connected") == "yes", "battery": int(battery.group(1)) if battery else None}


class BluetoothView(DView):
    """Estado del adaptador + dispositivos agrupados (conectados, emparejados,
    disponibles). enter conecta/desconecta y empareja si hace falta."""

    FOCUS = "#bt-list"
    DEFAULT_CSS = css("""
    #bt-status-panel { height: auto; }
    #bt-status { height: auto; }
    #bt-list-panel { height: 1fr; }
    """)
    BINDINGS = [
        Binding("s", "scan", "scan"),
        Binding("t", "trust", "trust"),
        Binding("x", "remove", "forget"),
        Binding("b", "power", "bluetooth on/off"),
        Binding("o", "bluetui", "bluetui"),
    ]

    def compose(self) -> ComposeResult:
        yield Panel(Static(id="bt-status"), title="󰂯  Bluetooth", id="bt-status-panel")
        yield Panel(Table(id="bt-list"), title="Devices", id="bt-list-panel")

    def on_mount(self) -> None:
        t = self.query_one("#bt-list", Table)
        t.add_column("Device", key="name", width=38)
        t.add_column("State", key="state", width=22)
        t.add_column("Battery", key="bat", width=16)
        t.add_column("Address", key="mac", width=20)
        self.devices: list[dict] = []
        self.busy = ""
        self.reload()
        self.set_interval(10, self.tick)

    def tick(self) -> None:
        if self.visible_now and not self.busy:
            self.reload()

    def reload(self) -> None:
        self.load()

    @work(thread=True, exclusive=True, group="bt")
    def load(self) -> None:
        show = run(["bluetoothctl", "show"]).stdout
        get = lambda k: (m.group(1).strip() if (m := re.search(rf"^\s*{k}: (.*)$", show, re.M)) else "")  # noqa: E731
        ctrl = {"name": get("Name") or get("Alias"), "powered": get("Powered") == "yes",
                "discoverable": get("Discoverable") == "yes", "scanning": get("Discovering") == "yes",
                "present": bool(show.strip())}
        macs = [l.split()[1] for l in run(["bluetoothctl", "devices"]).stdout.splitlines()
                if l.startswith("Device ")]
        devices = [bt_info(m) for m in macs]
        self.app.call_from_thread(self.show, ctrl, devices)

    def show(self, ctrl: dict, devices: list[dict]) -> None:
        self.devices = devices
        ok, muted, warn = THEME["status_ok"], THEME["muted"], THEME["status_warn"]
        st = Text()
        if not ctrl["present"]:
            st.append("○  no Bluetooth adapter found", style=muted)
        elif not ctrl["powered"]:
            st.append("○  Bluetooth is off", style=muted)
            st.append("   press b to turn it on", style=muted)
        else:
            conn = [d["name"] for d in devices if d["connected"]]
            st.append("●  On", style=f"bold {ok}")
            st.append(f"   {ctrl['name']}", style="bold")
            st.append(f" · {'visible to others' if ctrl['discoverable'] else 'hidden'}", style=muted)
            st.append(f" · {len(conn)} connected", style=ok if conn else muted)
            if ctrl["scanning"]:
                st.append(" · scanning…", style=warn)
        if self.busy:
            st.append(f"\n   {self.busy}", style=warn)
        self.query_one("#bt-status", Static).update(st)

        t = self.query_one("#bt-list", Table)
        prev = t.selected_key()
        t.clear()
        groups = [("Connected", [d for d in devices if d["connected"]]),
                  ("Paired", [d for d in devices if d["paired"] and not d["connected"]]),
                  ("Available", [d for d in devices if not d["paired"] and not d["connected"]])]
        for label, devs in groups:
            if not devs:
                continue
            t.add_row(Text(label.upper(), style=f"bold {THEME['primary']}"), "", "", "", key=f"hdr:{label}")
            for d in sorted(devs, key=lambda d: d["name"].lower()):
                icon = BT_ICONS.get(d["icon"], "󰂯")
                name = Text(f"{icon}  {d['name']}", style=f"bold {ok}" if d["connected"] else "")
                if d["connected"]:
                    state = Text("● connected", style=ok)
                elif d["paired"]:
                    state = Text("○ paired", style=muted)
                else:
                    state = Text("not paired", style=muted)
                if d["trusted"]:
                    state.append(" · trusted", style=muted)
                bat = charge10(d["battery"]) if d["battery"] is not None else Text("—", style=muted)
                t.add_row(name, state, bat, Text(d["mac"], style=muted), key=d["mac"])
        rows = [str(r.key.value) for r in t.ordered_rows]
        t.first_selectable(rows.index(prev) if prev in rows else 0)
        self.query_one("#bt-list-panel").border_subtitle = (f" {len(devices)} known · s to scan for new ones "
                                                            if ctrl["powered"] else " bluetooth off ")
        self.update_hints()

    def hints(self) -> list[tuple[str, str]]:
        return [("enter", "connect/disconnect"), ("s", "scan"), ("t", "trust"), ("x", "forget"),
                ("b", "on/off"), ("o", "bluetui"), ("q", "quit")]

    def device(self) -> Optional[dict]:
        mac = self.query_one("#bt-list", Table).selected_key()
        return next((d for d in self.devices if d["mac"] == mac), None)

    def set_busy(self, msg: str) -> None:
        self.busy = msg
        self.reload()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "bt-list" and (d := self.device()):
            self.toggle(d)

    @work(thread=True, exclusive=True, group="bt-action")
    def toggle(self, d: dict) -> None:
        call = self.app.call_from_thread
        if d["connected"]:
            call(self.set_busy, f"disconnecting {d['name']}…")
            r = run(["bluetoothctl", "disconnect", d["mac"]])
            ok_msg = f"{d['name']} disconnected"
        else:
            # Red insegura: conectar o emparejar pide huella/contraseña (Settings → Firewall → Zones)
            if not unsafe_gate():
                call(self.app.notify_err, "Unsafe network: authentication needed to connect Bluetooth devices")
                return call(self.set_busy, "")
            if not d["paired"]:
                call(self.set_busy, f"pairing {d['name']}…")
                r = subprocess.run(["bluetoothctl", "--timeout", "20", "pair", d["mac"]],
                                   capture_output=True, text=True, timeout=30)
                if "Pairing successful" not in r.stdout and "AlreadyExists" not in r.stdout:
                    call(self.app.notify_err, f"Could not pair {d['name']}")
                    return call(self.set_busy, "")
                run(["bluetoothctl", "trust", d["mac"]])
            call(self.set_busy, f"connecting {d['name']}…")
            r = subprocess.run(["bluetoothctl", "--timeout", "15", "connect", d["mac"]],
                               capture_output=True, text=True, timeout=25)
            ok_msg = f"{d['name']} connected"
        if r.returncode == 0 and "Failed" not in r.stdout:
            call(self.app.notify_ok, ok_msg)
        else:
            err = (r.stdout or r.stderr).strip().splitlines()
            call(self.app.notify_err, f"{d['name']}: {err[-1] if err else 'failed'}")
        call(self.set_busy, "")

    @work(thread=True, exclusive=True, group="bt-action")
    def action_scan(self) -> None:
        self.app.call_from_thread(self.set_busy, "scanning for 12 s… put the device in pairing mode")
        subprocess.run(["bluetoothctl", "--timeout", "12", "scan", "on"], capture_output=True, timeout=20)
        self.app.call_from_thread(self.set_busy, "")

    def action_trust(self) -> None:
        if d := self.device():
            run(["bluetoothctl", "untrust" if d["trusted"] else "trust", d["mac"]])
            self.app.notify_ok(f"{d['name']} {'untrusted' if d['trusted'] else 'trusted'}")
            self.reload()

    def action_remove(self) -> None:
        d = self.device()
        if not d:
            return

        def done(yes: bool) -> None:
            if yes:
                run(["bluetoothctl", "remove", d["mac"]])
                self.app.notify_ok(f"{d['name']} forgotten")
                self.reload()

        self.app.push_screen(ConfirmModal("Forget device", f"Forget {d['name']}? You'll have to pair it again."),
                             done)

    def action_power(self) -> None:
        on = "Powered: yes" in run(["bluetoothctl", "show"]).stdout
        run(["bluetoothctl", "power", "off" if on else "on"])
        self.app.notify_ok("Bluetooth off" if on else "Bluetooth on")
        self.set_timer(1, self.reload)

    def action_bluetui(self) -> None:
        if not shutil.which("bluetui"):
            return self.app.notify_err("bluetui is not installed")
        with self.app.suspend():
            subprocess.run(["bluetui"])
        self.reload()



def unit_state(unit: str) -> tuple[bool, bool]:
    """(activo, habilitado) de una unit de systemd --user."""
    active = run(["systemctl", "--user", "is-active", unit]).stdout.strip() == "active"
    enabled = run(["systemctl", "--user", "is-enabled", unit]).stdout.strip() in ("enabled", "linked", "static")
    return active, enabled



# Servicios de usuario que se muestran si están instalados (unit file presente)
KNOWN_SERVICES = [
    ("hypridle.service", "Idle lock / screen off / suspend (see Power)"),
    ("battery-watch.timer", "Low battery notifications"),
    ("wayvnc.service", "VNC server (tablet as a monitor, see Displays)"),
    ("hyprland-session-init.service", "Starts graphical-session.target for portals"),
    ("cliphist.service", "Clipboard history daemon"),
    ("hyprsunset.service", "Night light / blue light filter (see Displays)"),
    ("hyprshell.service", "Window switcher and workspace overview"),
    ("kdeconnect.service", "KDE Connect (phone integration)"),
    ("mpris-proxy.service", "Bluetooth media buttons"),
    ("ydotool.service", "Input automation daemon"),
    ("syncthing.service", "File synchronization"),
    ("onedrive.service", "OneDrive sync"),
]


def user_services() -> list[tuple[str, str]]:
    """Los de KNOWN_SERVICES que estén instalados (sin los de audio ni los del
    sistema base, que no conviene parar desde acá)."""
    out = run(["systemctl", "--user", "list-unit-files", "--no-legend", "--plain",
               "--type=service,timer"]).stdout.splitlines()
    files = {l.split()[0] for l in out if l.strip()}
    return [(u, d) for u, d in KNOWN_SERVICES if u in files]


class ServicesView(DView):
    """systemd --user: enter arranca/para, e habilita/deshabilita al inicio."""

    FOCUS = "#services"
    BINDINGS = [Binding("e", "enable", "enable at login"), Binding("l", "logs", "logs")]

    def compose(self) -> ComposeResult:
        yield Panel(Table(id="services"), title="\uf013  Services", id="services-panel")

    def on_mount(self) -> None:
        t = self.query_one("#services", Table)
        t.add_column("Service", key="name", width=24)
        t.add_column("State", key="state", width=14)
        t.add_column("At login", key="boot", width=10)
        t.add_column("", key="desc", width=60)
        self.reload()

    def reload(self) -> None:
        t = self.query_one("#services", Table)
        row = t.cursor_row or 0
        t.clear()
        ok, muted = THEME["status_ok"], THEME["muted"]
        for unit, desc in user_services():
            active, enabled = unit_state(unit)
            t.add_row(unit.rsplit(".", 1)[0], Text("●  running", style=ok) if active else Text("○  stopped", style=muted),
                      Text("yes", style=ok) if enabled else Text("no", style=muted), Text(desc, style=muted), key=unit)
        t.move_cursor(row=min(row, t.row_count - 1))
        self.query_one("#services-panel").border_subtitle = " systemctl --user "

    def hints(self) -> list[tuple[str, str]]:
        return [("enter", "start/stop"), ("e", "at login on/off"), ("l", "logs"), ("q", "quit")]

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id != "services":
            return
        unit = event.row_key.value
        active, _ = unit_state(unit)
        r = run(["systemctl", "--user", "stop" if active else "start", unit])
        if r.returncode == 0:
            self.app.notify_ok(f"{unit} {'stopped' if active else 'started'}")
        else:
            self.app.notify_err(r.stderr.strip() or f"could not {'stop' if active else 'start'} {unit}")
        self.reload()

    def action_enable(self) -> None:
        unit = self.query_one("#services", Table).selected_key()
        if not unit:
            return
        _, enabled = unit_state(unit)
        r = run(["systemctl", "--user", "disable" if enabled else "enable", unit])
        if r.returncode == 0:
            self.app.notify_ok(f"{unit}: {'not started' if enabled else 'started'} at login")
        else:
            self.app.notify_err(r.stderr.strip() or "systemctl failed")
        self.reload()

    def action_logs(self) -> None:
        unit = self.query_one("#services", Table).selected_key()
        if unit:
            r = run(["journalctl", "--user", "-u", unit, "-n", "200", "--no-pager"])
            self.app.push_screen(TextModal(f"Logs · {unit}", r.stdout or r.stderr or "(empty)"))


# ── App ───────────────────────────────────────────────────

# Menú agrupado por categoría: (categoría, [(id, ícono, nombre)])
CATEGORIES = [
    ("Connectivity", [("wifi", "󰖩", "Wi-Fi"), ("bluetooth", "󰂯", "Bluetooth"), ("vpn", "󰦝", "VPN"),
                      ("firewall", "󰒃", "Firewall"), ("netsec", "\uf132", "Network security"), ("usbguard", "󰕓", "USB guard"), ("phone", "󰏲", "Phone"),
                      ("nettools", "󰛳", "Network tools")]),
    ("System", [("services", "\uf013", "Services"), ("startup", "󰒲", "Startup apps"), ("logs", "󰌱", "Logs"),
                ("snapshots", "󰄄", "Snapshots"), ("etckeeper", "󰊢", "etckeeper"), ("backup", "󰅧", "Backup"), ("system", "󰌢", "System"),
                ("update", "󰚰", "Update"), ("maintenance", "󰣉", "Maintenance")]),
    ("Tools", [("notifications", "\uf0f3", "Notifications"), ("clipboard", "󰅌", "Clipboard"),
               ("screenshots", "󰄀", "Screenshots"), ("colorpicker", "󰴱", "Color picker"),
               ("agents", "󰚩", "AI Agents"), ("spotify", "󰓇", "Spotify"), ("finances", "\uf0d6", "Finances"),
               ("repos", "\uf09b", "Repositories")]),
    ("Hardware", [("displays", "󰍹", "Displays"), ("audio", "󰕾", "Audio"), ("input", "󰌌", "Input"),
                  ("power", "󰂄", "Power"), ("battery", "󰁹", "Battery"), ("storage", "󰋊", "Storage")]),
    ("Desktop", [("modes", "󰕮", "Modes"), ("workspaces", "\uf009", "Workspaces"),
                 ("deskwidgets", "\uf108", "Desktop widgets"), ("webapps", "󰖟", "Webapps"),
                 ("defaultapps", "󰀻", "Default apps"), ("shortcuts", "\uf11c", "Shortcuts")]),
    ("Look & feel", [("themes", "󰏘", "Themes"), ("themeeditor", "󰏘", "Theme editor"),
                     ("appearance", "󰉼", "Appearance"), ("fonts", "󰛖", "Fonts & cursor"),
                     ("backgrounds", "\uf03e", "Backgrounds")]),
]
SECTIONS = [sec for _cat, secs in CATEGORIES for sec in secs]


def section_views() -> dict:
    """Clase (o fábrica) de la vista de cada sección del menú."""
    vpn_view = load_view("vpn_tui", "view_class")()
    return {
        "themes": ThemesView, "modes": load_view("modes_tui", "ModesView"),
        "workspaces": WorkspacesView, "webapps": load_view("webapps_tui", "WebappsView"),
        "backgrounds": BackgroundsView, "notifications": NotificationsView,
        "shortcuts": load_view("shortcuts_tui", "ShortcutsView"), "vpn": vpn_view,
        "displays": DisplaysView, "update": UpdateView, "appearance": AppearanceView, "audio": AudioView,
        "wifi": WifiView, "bluetooth": BluetoothView, "power": PowerView,
        "clipboard": load_view("clipboard_tui", "ClipboardView"), "services": ServicesView, "system": SystemView,
        "phone": PhoneView, "nettools": NetToolsView, "startup": StartupView, "logs": LogsView,
        "snapshots": SnapshotsView, "etckeeper": EtckeeperView, "screenshots": ScreenshotsView, "colorpicker": ColorPickerView,
        "input": InputView, "battery": BatteryView, "storage": StorageView, "defaultapps": DefaultAppsView,
        "themeeditor": ThemeEditorView, "deskwidgets": DeskWidgetsView, "fonts": FontsView, "firewall": FirewallView,
        "backup": load_view("backup_tui", "BackupView"), "netsec": NetSecView, "maintenance": MaintenanceView, "usbguard": UsbGuardView, "repos": ReposView,
        # En Settings, AI Agents suma el panel Providers (mostrar/ocultar cada uno)
        "agents": functools.partial(load_view("agents_tui", "AgentsView"), manage=True),
        "finances": load_view("expenses_tui", "FinancesView"),
        # Como Finances: en Settings la gestión (logins, daemon, app.toml, favoritas); escuchar, en Mod+Y
        "spotify": load_view("spotify_tui", "SpotifySettingsView"),
    }


def binding_catalog() -> list[tuple[str, Binding]]:
    """(sección, binding) de todas las teclas configurables de Settings, para
    listarlas y reasignarlas en Shortcuts → Settings (keymap de dtui)."""
    out = [("Settings menu", b) for b in bindings_of(SettingsApp)] + [("Every TUI", b) for b in bindings_of(DApp)]
    views = section_views()
    for sid, _icon, name in SECTIONS:
        cls = getattr(views[sid], "func", views[sid])     # AI Agents es un functools.partial
        for c in cls.__mro__:
            if c is DView or not (isinstance(c, type) and issubclass(c, DView)):
                break
            out += [(name, b) for b in bindings_of(c)]
    # TUIs sueltas que no son secciones (usan el mismo keymap de dtui)
    out += [("Expenses TUI", b) for b in bindings_of(load_view("expenses_tui", "ExpensesApp"))]
    out += [("Spotify TUI", b) for b in bindings_of(load_view("spotify_tui", "SpotifyView"))]
    out += [("Launcher", b) for b in bindings_of(load_view("launcher_tui", "LauncherView"))]
    seen, uniq = set(), []
    for sec, b in out:
        if b.id not in seen:
            seen.add(b.id)
            uniq.append((sec, b))
    return uniq


class SettingsApp(DApp):
    TITLE = "Settings"
    CSS = DApp.CSS + css("""
    #left { width: 30; }
    #profile { height: auto; align: center top; }
    #logo { height: 9; width: 100%%; align: center top; }
    #logo Image { width: 18; height: 9; }
    #name { width: 100%%; text-align: center; text-style: bold; color: %(primary)s; }
    #menu-panel { height: 1fr; }
    #sections { width: 1fr; }
    """)

    BINDINGS = [
        Binding("q", "quit", "quit", show=False),
        Binding("escape", "leave", "back", show=False),
        Binding("tab", "toggle_focus", show=False),
        Binding("j", "menu_move(1)", show=False),
        Binding("k", "menu_move(-1)", show=False),
    ]

    def __init__(self, section: str = "") -> None:
        super().__init__()
        # Sin sección pedida (o una que no existe): la primera del menú
        self.start = section if section in {s[0] for s in SECTIONS} else SECTIONS[0][0]

    def compose(self) -> ComposeResult:
        views = section_views()
        with Horizontal():
            with Vertical(id="left"):
                yield Panel(ImagePreview(LOGO, id="logo"), Static(display_name(), id="name"), id="profile")
                yield Panel(Table(id="menu", show_header=False), title="󰒓  Settings", id="menu-panel")
            with ContentSwitcher(initial=self.start, id="sections"):
                for sid, _icon, _name in SECTIONS:
                    yield views[sid](id=sid)
        yield KeyHints(id="hints")

    def on_mount(self) -> None:
        menu = self.query_one("#menu", Table)
        menu.add_column("", key="name", width=24)
        self.menu_keys: list[str] = []
        for cat, secs in CATEGORIES:
            menu.add_row(Text(cat.upper(), style=f"bold {THEME['muted']}"), key=f"hdr:{cat}")
            self.menu_keys.append(f"hdr:{cat}")
            for sid, icon, name in secs:
                menu.add_row(f" {icon}  {name}", key=sid)
                self.menu_keys.append(sid)
        self._menu_row = self.menu_keys.index(self.start)
        menu.move_cursor(row=self._menu_row)
        if self.start != SECTIONS[0][0]:
            # Volviendo de aplicar un tema: directo a la sección
            self.call_after_refresh(self.enter_section)
        else:
            menu.focus()
        self.call_after_refresh(self.update_menu_hints)

    # ── menú ↔ sección ──

    def section(self) -> DView:
        sw = self.query_one(ContentSwitcher)
        return sw.get_child_by_id(sw.current)

    def in_menu(self) -> bool:
        return self.focused is self.query_one("#menu", Table)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id != "menu" or not event.row_key.value:
            return
        key, row = str(event.row_key.value), event.cursor_row
        if key.startswith(("hdr:", "gap:")):
            # Encabezados y separadores no se seleccionan: seguir en la misma dirección
            step = 1 if row >= self._menu_row else -1
            nxt = row + step
            while 0 <= nxt < len(self.menu_keys) and self.menu_keys[nxt].startswith(("hdr:", "gap:")):
                nxt += step
            if not 0 <= nxt < len(self.menu_keys):
                nxt = self._menu_row
            event.data_table.move_cursor(row=nxt)
            return
        self._menu_row = row
        self.query_one(ContentSwitcher).current = key

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "menu":
            event.stop()
            if not str(event.row_key.value).startswith(("hdr:", "gap:")):
                self.enter_section()

    def enter_section(self) -> None:
        self.section().focus_first()

    def action_menu_move(self, step: int) -> None:
        # j/k en el menú (las secciones tienen sus propios j/k)
        if self.in_menu():
            menu = self.query_one("#menu", Table)
            menu.action_cursor_down() if step > 0 else menu.action_cursor_up()

    def action_toggle_focus(self) -> None:
        if self.in_menu():
            self.enter_section()
        else:
            self.query_one("#menu", Table).focus()

    def action_leave(self) -> None:
        if self.in_menu():
            self.exit()
        else:
            self.query_one("#menu", Table).focus()

    def on_descendant_focus(self, _event) -> None:
        if self.in_menu():
            self.update_menu_hints()

    def update_menu_hints(self) -> None:
        if self.in_menu():
            super().set_hints([("enter", "open"), ("tab", "section"), ("j/k", "move"), ("q", "quit")])

    def set_hints(self, hints: list[tuple[str, str]]) -> None:
        # Dentro de una sección: sus atajos + cómo volver al menú
        if not self.in_menu() and not any(k == "esc" for k, _ in hints):
            hints = [h for h in hints if h[0] != "q"] + [("esc", "menu"), ("q", "quit")]
        super().set_hints(hints)

    def restart(self, section: str) -> None:
        """Reabre Settings en la misma ventana (para releer el tema)."""
        self.exit(("restart", section))


if __name__ == "__main__":
    start = sys.argv[sys.argv.index("--section") + 1] if "--section" in sys.argv[:-1] else ""
    result = SettingsApp(start).run()
    if isinstance(result, tuple) and result[0] == "restart":
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "--section", result[1]])
    elif isinstance(result, tuple) and result[0] == "exec":
        # AI Agents → c/o: el agente reemplaza a Settings en la misma ventana
        os.execvp(result[1], [result[1]])
