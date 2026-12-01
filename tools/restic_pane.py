"""
restic_pane.py — pestaña Restic de la consola de Backup (Settings → BACKUP).

Backup con restic a un repositorio propio (rest-server, sftp, S3, disco local…).
Muestra cada carpeta de ~/.config/dotfiles/restic-backup.conf con su estado en
vivo, y permite subir una o todas, cancelar, ver los snapshots y restaurar uno
en dos pasos (D: restaura a un stage y arma el plan; D otra vez: aplica, lo
pisado va a la papelera local), agregar/editar/quitar carpetas, fijar el
repositorio (R), cargar las credenciales en gnome-keyring (L) e inicializar el
repo (I). El trabajo lo hace scripts/restic-backup.sh en segundo plano; acá
solo se lee su estado.

Desde acá nunca se borran snapshots (ni forget ni prune).
Lógica sin Textual (compartida con la GUI): restic_lib.py.
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dtui import (THEME, ConfirmModal, DView, Field, FormModal, Panel, PickModal, Table, TextModal,  # noqa: E402
                  ago, bar, css, duration, human)

import restic_lib as Z  # noqa: E402
from rich.text import Text  # noqa: E402
from textual import work  # noqa: E402
from textual.app import ComposeResult  # noqa: E402
from textual.binding import Binding  # noqa: E402
from textual.widgets import DataTable, Static  # noqa: E402

CHECK_EVERY = 300   # s entre chequeos automáticos del repo (red, no root)


class ResticView(DView):
    """Carpetas + detalle + actividad del backup restic."""

    FOCUS = "#ztable"
    extra_hints: list[tuple[str, str]] = []
    DEFAULT_CSS = css("""
    #zfolders { height: auto; max-height: 50%%; }
    #ztable { height: auto; max-height: 100%%; }
    #zdetail { height: auto; }
    #zdetail Static { height: auto; }
    #zactivity { height: 1fr; }
    #zactivity Static { height: auto; }
    """)

    BINDINGS = [
        Binding("u", "upload_all", "update all"),
        Binding("D", "restore", "restore"),
        Binding("s", "snapshots", "snapshots"),
        Binding("x", "cancel", "cancel"),
        Binding("a", "add", "add"),
        Binding("e", "edit", "edit"),
        Binding("d", "remove", "remove"),
        Binding("l", "log", "log"),
        Binding("R", "repository", "repository"),
        Binding("L", "credentials", "credentials"),
        Binding("I", "init_repo", "init repository"),
        Binding("c", "check", "check connection"),
        Binding("j", "down", show=False, description="down"),
        Binding("k", "up", show=False, description="up"),
    ]

    def compose(self) -> ComposeResult:
        yield Panel(Table(id="ztable"), title="󰒋  Restic", id="zfolders")
        yield Panel(Static(id="zinfo"), title="Details", id="zdetail")
        yield Panel(Static(id="zlog"), title="Activity", id="zactivity")

    def on_mount(self) -> None:
        t = self.query_one("#ztable", DataTable)
        t.add_column("Folder", key="name", width=20)
        t.add_column("State", key="state", width=17)
        t.add_column("", key="extra", width=38)
        t.add_column("Last", key="last", width=11)
        t.add_column("Snapshot", key="snap", width=9)
        t.add_column("Files", key="files", width=8)
        t.add_column("Size", key="size", width=8)
        self.folders: list[Z.RFolder] = []
        self.checking = False
        self.refresh_data()
        self.set_interval(1, self.tick)

    def tick(self) -> None:
        if not self.visible_now:
            return
        self.refresh_data()
        # Estado del repo: se revisa solo al verse la pestaña, cada CHECK_EVERY
        checked = int(Z.repo_status().get("checked") or 0)
        if not self.checking and not Z.running() and time.time() - checked > CHECK_EVERY:
            self.run_check(quiet=True)

    # ── datos en vivo ──

    def row_cells(self, f: Z.RFolder) -> list:
        st, pr = Z.status(f.id)
        state, msg = st.get("state", ""), st.get("msg", "")
        ok, warn, err, muted = THEME["status_ok"], THEME["status_warn"], THEME["status_error"], THEME["muted"]
        name = Text(f"{f.icon or Z.DEFAULT_ICON}  {f.name}")
        extra = Text("")
        if state in Z.TRANSFER and pr.get("pct"):
            pct = int(pr.get("pct", 0))
            s = bar(pct, 12)
            s.append(f" {pct:3d}%", style="bold")
            extra = Text(f"{human(pr.get('done'))} of {human(pr.get('total'))} · "
                         f"{human(pr.get('speed'))}/s · {duration(pr.get('eta'))}", style=muted)
        elif state in Z.ACTIVE:
            s = Text(f"󰑐  {msg}", style=warn)
        elif state == "queued":
            s = Text("⋯  queued", style=muted)
        elif state == "review":
            s = Text("⇣  ready to apply", style=warn)
            extra = Text(Z.pending(st), style=warn)
        elif state == "ok":
            s = Text("✓  up to date", style=ok)
            extra = Text(msg, style=muted)
        elif state == "error":
            s = Text("✗  error", style=err)
            extra = Text(msg, style=err)
        elif state == "cancelled":
            s = Text("■  cancelled", style=warn)
        else:
            s = Text("·  never backed up" if not st.get("last_ok") else "✓  up to date", style=muted)
        last = ago(st["last_ok"]) if st.get("last_ok") else "never"
        size = human(st["last_bytes"]) if st.get("last_bytes") else ""
        return [name, s, extra, last, st.get("last_snap", ""), st.get("last_files", ""), size]

    def refresh_data(self) -> None:
        t = self.query_one("#ztable", DataTable)
        folders = Z.read_conf()
        ids = [f.id for f in folders]
        if ids != [f.id for f in self.folders]:
            cur = self.current()
            t.clear()
            for f in folders:
                t.add_row(*self.row_cells(f), key=f.id)
            if cur and cur.id in ids:
                t.move_cursor(row=ids.index(cur.id))
        else:
            for f in folders:
                for col, val in zip(("name", "state", "extra", "last", "snap", "files", "size"), self.row_cells(f)):
                    t.update_cell(f.id, col, val)
        self.folders = folders
        self.update_header()
        self.update_detail()
        self.update_activity()
        self.update_hints()

    def update_activity(self) -> None:
        panel = self.query_one("#zactivity")
        n = max(1, panel.size.height - 2)
        try:
            lines = (Z.STATE / "runner.log").read_text().splitlines()
        except OSError:
            lines = []
        names = {f.id: f.name for f in self.folders}
        t = Text()
        for ln in lines[-n:]:
            m = re.match(r"\d{4}-(\d\d)-(\d\d) (\d\d:\d\d):\d\d (.*)", ln)
            if not m:
                continue
            msg = m.group(4)
            m2 = re.match(r"\[([^\]]+)\] (.*)", msg)
            t.append(f"{m.group(2)}/{m.group(1)} {m.group(3)}  ", style=THEME["muted"])
            if m2:
                t.append(f"{names.get(m2.group(1), m2.group(1))}  ", style=f"bold {THEME['foreground']}")
                msg = m2.group(2)
            style = THEME["status_error"] if re.search(r"fail|error|aborted", msg) else (
                THEME["status_ok"] if msg.startswith("ok") else THEME["foreground"])
            t.append(msg + "\n", style=style)
        self.query_one("#zlog", Static).update(t or Text("No activity yet.", style=THEME["muted"]))

    def update_header(self) -> None:
        panel = self.query_one("#zfolders")
        repo = Z.repo_status()
        if Z.running():
            n = len(self.folders)
            cur = next(((i, f) for i, f in enumerate(self.folders, 1)
                        if Z.status(f.id)[0].get("state") in Z.ACTIVE), None)
            verb = Z.verb_for(Z.status(cur[1].id)[0].get("state", "")) if cur else ""
            panel.border_subtitle = f" {verb} {cur[1].name} ({cur[0]}/{n}) " if cur else " preparing "
        elif self.checking:
            panel.border_subtitle = " checking repository… "
        elif repo.get("state") and repo.get("state") != "ok":
            panel.border_subtitle = f" ✗ {repo.get('msg', '')} "
        else:
            lasts = [Z.status(f.id)[0].get("last_ok") for f in self.folders]
            if not self.folders:
                panel.border_subtitle = " no folders: press a to add one "
            elif not all(lasts):
                panel.border_subtitle = " some folders are not backed up "
            else:
                panel.border_subtitle = f" all backed up · oldest {ago(min(int(x) for x in lasts))} "

    def current(self) -> Optional[Z.RFolder]:
        t = self.query_one("#ztable", DataTable)
        if not self.folders or t.cursor_row is None or t.cursor_row >= len(self.folders):
            return None
        return self.folders[t.cursor_row]

    def on_data_table_row_highlighted(self, _event) -> None:
        self.update_detail()
        self.update_hints()

    def update_detail(self) -> None:
        t = Text()

        def row(label: str, value: str, style: str = "") -> None:
            t.append(f"{label:<11}", style=f"bold {THEME['muted']}")
            t.append(Text(value, style=style))
            t.append("\n")

        repo = Z.repo_status()
        rstate = repo.get("state", "")
        row("Repository", f"{Z.repo_display() or 'not configured: press R'} · " + (Z.REPO_STATES.get(rstate, "not checked yet") if not self.checking
                                                else "checking…"),
            THEME["status_ok"] if rstate == "ok" else THEME["status_warn"] if rstate else THEME["muted"])
        if rstate and rstate != "ok":
            row("", repo.get("msg", ""), THEME["status_warn"])
        f = self.current()
        if not f:
            t.append("Add a folder with a.", style=THEME["muted"])
            self.query_one("#zinfo", Static).update(t)
            return
        st, pr = Z.status(f.id)
        row("Local", f.local)
        row("Excludes", f.excl or "—")
        if st.get("last_ok"):
            when = time.strftime("%d/%m/%Y %H:%M", time.localtime(int(st["last_ok"])))
            row("Last", f"{when} ({ago(st['last_ok'])}) · snapshot {st.get('last_snap', '?')} · "
                        f"{st.get('last_files', '?')} files · {human(st.get('last_bytes'))}")
        else:
            row("Last", "never")
        if st.get("msg"):
            row("Result", st["msg"], THEME["status_error"] if st.get("state") == "error" else "")
        if st.get("state") in Z.TRANSFER and pr:
            row(Z.verb_for(st["state"]).capitalize(), f"{pr.get('current', '')} · {pr.get('files_done', 0)} files done")
        if st.get("state") == "review":
            row("Pending", f"snapshot {st.get('pull_snap', 'latest')} · {Z.pending(st)}", THEME["status_warn"])
            row("Trash", str(Z.STATE / "trash" / f.id))
        self.query_one("#zinfo", Static).update(t)

    def hints(self) -> list[tuple[str, str]]:
        f = self.current()
        review = bool(f) and Z.status(f.id)[0].get("state") == "review"
        rstate = Z.repo_status().get("state", "")
        if Z.running():
            hints = [("x", "cancel")]
        elif review:
            hints = [("D", "apply restore"), ("x", "discard restore"), ("enter", "upload")]
        else:
            hints = [("enter", "upload"), ("u", "update all"), ("D", "restore latest"), ("s", "snapshots")]
        if rstate == "uninit":
            hints.append(("I", "init repository"))
        return (hints + [("a", "add"), ("e", "edit"), ("d", "remove"), ("l", "log"), ("R", "repo"),
                         ("L", "creds"), ("c", "check")] + self.extra_hints + [("q", "quit")])

    # ── acciones ──

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "ztable":
            self.action_upload_one()

    def action_down(self) -> None:
        self.query_one("#ztable", DataTable).action_cursor_down()

    def action_up(self) -> None:
        self.query_one("#ztable", DataTable).action_cursor_up()

    def busy(self) -> bool:
        if Z.running():
            self.app.notify_err("A transfer is in progress: wait for it to finish or cancel it with x")
            return True
        return False

    def action_upload_one(self) -> None:
        f = self.current()
        if f and not self.busy():
            Z.zb("start", f.id)
            self.app.notify_ok(f"Backing up {f.name}")
            self.refresh_data()

    def action_upload_all(self) -> None:
        if self.folders and not self.busy():
            Z.zb("start")
            self.app.notify_ok("Backing up all folders")
            self.refresh_data()

    def start_restore(self, f: Z.RFolder, snap: str = "latest") -> None:
        Z.zb("restore", f.id, snap)
        self.app.notify_ok(f"Restoring {f.name} ({snap}): nothing local changes until you apply it")
        self.refresh_data()

    def action_restore(self) -> None:
        """Primer D: restaura el último snapshot a un stage. Con la restauración lista, D la aplica."""
        f = self.current()
        if not f or self.busy():
            return
        st = Z.status(f.id)[0]
        if st.get("state") != "review":
            self.start_restore(f)
            return

        def done(yes: bool) -> None:
            if yes:
                Z.zb("apply", f.id)
                self.app.notify_ok(f"Applying the restore to {f.name}")
                self.refresh_data()

        self.app.push_screen(ConfirmModal("Apply restore", Z.apply_message(f, st)), done)

    def action_snapshots(self) -> None:
        f = self.current()
        if f and not self.busy():
            self.app.notify_ok(f"Reading the snapshots of {f.name}…")
            self.load_snapshots(f)

    @work(thread=True, exclusive=True, group="restic-snaps")
    def load_snapshots(self, f: Z.RFolder) -> None:
        snaps, err = Z.snapshots(f.id)
        self.app.call_from_thread(self.show_snapshots, f, snaps, err)

    def show_snapshots(self, f: Z.RFolder, snaps: list[dict], err: str) -> None:
        if err:
            self.app.notify_err(err)
            return
        if not snaps:
            self.app.notify_err(f"{f.name} has no snapshots yet")
            return
        rows = [(s.get("id", ""), Z.snap_row(s)) for s in snaps]

        def picked(sid: Optional[str]) -> None:
            if not sid:
                return
            short = sid[:8]
            self.app.push_screen(ConfirmModal("Restore snapshot",
                                              f"Snapshot {short} of {f.name} is restored to a stage.\n"
                                              f"Nothing local changes until you apply it (D). Restore?"),
                                 lambda yes: yes and self.start_restore(f, sid))

        self.app.push_screen(PickModal(f"Snapshots · {f.name}", ["ID", "Date", "Host", "Files", "New"], rows,
                                       hint="enter restore to a stage · esc close"), picked)

    def discard(self, f: Z.RFolder) -> None:
        def done(yes: bool) -> None:
            if yes:
                Z.zb("discard", f.id)
                self.app.notify_ok("Restore discarded")
                self.refresh_data()

        self.app.push_screen(ConfirmModal("Discard restore",
                                          f"The restore of {f.name} is deleted; nothing local\nwas changed. Discard?"),
                             done)

    def action_cancel(self) -> None:
        if not Z.running():
            f = self.current()
            if f and Z.status(f.id)[0].get("state") == "review":
                self.discard(f)
            return

        def done(yes: bool) -> None:
            if yes:
                Z.zb("cancel")
                self.app.notify_ok("Cancelled")

        self.app.push_screen(ConfirmModal("Cancel transfer",
                                          "A backup keeps what was already sent and reuses it next\n"
                                          "time; a restore is thrown away. Cancel?"), done)

    # ── carpetas ──

    def form_fields(self, f: Optional[Z.RFolder]) -> list[Field]:
        return [
            Field("local", "Local folder", f.local if f else str(Path.home()) + "/", paths=True),
            Field("name", "Name", f.name if f else ""),
            Field("icon", "Icon (Nerd Font)", f.icon if f else Z.DEFAULT_ICON),
            Field("excl", "Exclude (space separated; with / it's relative to the root)",
                  f.excl if f else Z.DEFAULT_EXCL),
        ]

    def action_add(self) -> None:
        def done(v: Optional[dict]) -> None:
            if not v:
                return
            Z.add_folder(Z.normalize(v))
            self.app.notify_ok(f"{v['name'] or 'Folder'} added: press enter to back it up")
            self.refresh_data()
            self.query_one("#ztable", DataTable).move_cursor(row=len(self.folders) - 1)

        self.app.push_screen(FormModal("Add folder", self.form_fields(None),
                                       hint="The name is filled in automatically if left empty.",
                                       validate=lambda v: Z.check_folder(Z.normalize(v), self.folders)), done)

    def action_edit(self) -> None:
        f = self.current()
        if not f or self.busy():
            return

        def done(v: Optional[dict]) -> None:
            if v:
                Z.edit_folder(f.id, Z.normalize(v))
                self.app.notify_ok("Saved")
                self.refresh_data()

        self.app.push_screen(FormModal(f"Edit {f.name}", self.form_fields(f),
                                       validate=lambda v: Z.check_folder(Z.normalize(v), self.folders, f.id)), done)

    def action_remove(self) -> None:
        f = self.current()
        if not f or self.busy():
            return

        def done(yes: bool) -> None:
            if yes:
                Z.remove_folder(f.id)
                self.app.notify_ok(f"{f.name} removed")
                self.refresh_data()

        self.app.push_screen(ConfirmModal("Remove folder",
                                          f"{f.name} will no longer be backed up.\n"
                                          f"Its snapshots stay in the repository (this backup never deletes them). Remove?"), done)

    def action_log(self) -> None:
        f = self.current()
        if f:
            self.app.push_screen(TextModal(f"Log · {f.name}", Z.folder_log(f)))

    # ── repo y credenciales ──

    def action_credentials(self) -> None:
        fields = [Field("rest", "HTTP password (rest: repositories only)", password=True)]
        if not Z.repo_password_locked():
            fields += [Field("repo", "Repository encryption password", password=True),
                       Field("repo2", "Repository encryption password (again)", password=True)]

        def check(v: dict) -> Optional[str]:
            v = {"repo": "", "repo2": "", **v}
            if v["repo"] != v["repo2"]:
                return "The repository passwords don't match"
            if not v["rest"] and not v["repo"]:
                return "Nothing to save: both fields are empty"
            return None

        def done(v: Optional[dict]) -> None:
            if not v:
                return
            if err := Z.save_credentials(v):
                self.app.notify_err(err)
                return
            self.app.notify_ok("Saved in the keyring: checking the repository…")
            self.run_check()

        self.app.push_screen(FormModal("Restic credentials", fields, hint=Z.credentials_hint(),
                                       validate=check, enter_advances=True), done)

    def action_repository(self) -> None:
        cfg = Z.settings()
        fields = [Field("repo", "Repository (restic URL: rest:https://…, sftp:…, s3:…, /ruta)", cfg.get("repo", "")),
                  Field("rest_user", "HTTP user (rest: repositories only, optional)", cfg.get("rest_user", ""))]

        def check(v: dict) -> Optional[str]:
            return None if v["repo"].strip() else "The repository is missing"

        def done(v: Optional[dict]) -> None:
            if not v:
                return
            Z.save_settings(v["repo"], v["rest_user"])
            self.app.notify_ok("Repository saved: checking…")
            self.run_check()

        self.app.push_screen(FormModal("Repository", fields, hint=f"Saved in {Z.CONF}.\nPasswords go to the keyring (L).",
                                       validate=check, enter_advances=True), done)

    def action_check(self) -> None:
        if not self.checking:
            self.run_check()

    def run_check(self, quiet: bool = False) -> None:
        self.checking = True
        self.update_header()
        self.do_check(quiet)

    @work(thread=True, exclusive=True, group="restic-check")
    def do_check(self, quiet: bool) -> None:
        code, out = Z.zb("check", timeout=120)
        self.app.call_from_thread(self.check_done, code, out, quiet)

    def check_done(self, code: int, out: str, quiet: bool) -> None:
        self.checking = False
        if not quiet:
            (self.app.notify_ok if code == 0 else self.app.notify_err)(out.splitlines()[-1] if out else "Done")
        self.refresh_data()

    def action_init_repo(self) -> None:
        if self.busy():
            return
        if Z.repo_status().get("state") != "uninit":
            self.app.notify_err("Check the connection first (c): init is only for a repository that doesn't exist")
            return

        def done(yes: bool) -> None:
            if yes:
                self.app.notify_ok("Initializing the repository…")
                self.do_init()

        self.app.push_screen(ConfirmModal("Initialize repository",
                                          f"Creates a new restic repository at\n{Z.repo_display()}\n"
                                          f"encrypted with the password stored in the keyring.\n\n"
                                          f"Is that password saved in your password manager?\n"
                                          f"Without it the backups can't be read. Initialize?"), done)

    @work(thread=True, exclusive=True, group="restic-check")
    def do_init(self) -> None:
        code, out = Z.zb("init", timeout=180)
        self.app.call_from_thread(self.check_done, code, out or ("Initialized" if code == 0 else "init failed"),
                                  False)


def ResticApp():
    from dtui import ViewApp
    return ViewApp(ResticView, title="Restic backup")


if __name__ == "__main__":
    ResticApp().run()
