"""Pestaña Restic de Backup (GUI): paridad con ResticView (tools/restic_pane.py).

Carpetas de restic-backup.conf con su estado en vivo (subiendo con %, tamaño, velocidad y
ETA; en cola; al día; error; cancelado), estado del repositorio, actividad de runner.log, subir una
o todas, cancelar, snapshots de una carpeta y restaurar el último o uno elegido (a un stage → aplicar
con confirmación o descartar; lo pisado va a la papelera local), agregar/editar/quitar carpetas, log,
fijar el repositorio, credenciales (campos secretos → gnome-keyring por stdin), revisar la conexión e
inicializar el repo.

check/init/snapshots tocan la red y pueden tardar: corren en un hilo y la página se refresca sola
(el bridge atiende de a un pedido; nada de bloquearlo). Lo llama backup.py con las claves "r.<op>".
"""

from __future__ import annotations

import re
import sys
import threading
import time
from pathlib import Path

from . import _lib as L

CHECK_EVERY = 300
BG = {"checking": False, "init": False, "snaps": {}, "snaps_busy": "", "snaps_err": "", "last": ""}


def Z():
    p = str(L.TOOLS)
    if p not in sys.path:
        sys.path.insert(0, p)
    import restic_lib
    return restic_lib


def human(n) -> str:
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "?"
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


def ago(ts) -> str:
    try:
        d = int(time.time()) - int(ts)
    except (TypeError, ValueError):
        return "never"
    for n, u in ((86400, "d"), (3600, "h"), (60, "min")):
        if d >= n:
            return f"{d // n} {u} ago"
    return "just now"


def duration(s) -> str:
    try:
        s = int(float(s))
    except (TypeError, ValueError):
        return "?"
    return f"{s // 3600} h {s % 3600 // 60} min" if s >= 3600 else f"{s // 60} min {s % 60} s" if s >= 60 else f"{s} s"


def notify(title: str, body: str, error: bool = False) -> None:
    L.detach(["notify-send", *(["-u", "critical"] if error else []), "-a", "Restic Backup", title, body])


# ── trabajos en segundo plano ──

def _check(manual: bool) -> None:
    try:
        code, out = Z().zb("check", timeout=120)
        BG["last"] = out.splitlines()[-1] if out else ""
        if manual:
            notify("Restic" if code == 0 else "Restic: check failed", BG["last"] or "Done", code != 0)
    finally:
        BG["checking"] = False


def start_check(manual: bool = False) -> None:
    if BG["checking"]:
        return
    BG["checking"] = True
    threading.Thread(target=_check, args=(manual,), daemon=True).start()


def _init() -> None:
    try:
        code, out = Z().zb("init", timeout=180)
        BG["last"] = out.splitlines()[-1] if out else ("Initialized" if code == 0 else "init failed")
        notify("Restic: repository initialized" if code == 0 else "Restic: init failed", BG["last"], code != 0)
    finally:
        BG["init"] = False


def _snaps(fid: str) -> None:
    try:
        snaps, err = Z().snapshots(fid)
        BG["snaps"][fid], BG["snaps_err"] = snaps, err
    finally:
        BG["snaps_busy"] = ""


# ── página ──

def folder_row(f) -> dict:
    z = Z()
    st, pr = z.status(f.id)
    state, msg = st.get("state", ""), st.get("msg", "")
    if state in z.TRANSFER and pr.get("pct"):
        right = f"{int(pr.get('pct', 0))}%"
        sub = f"{human(pr.get('done'))} of {human(pr.get('total'))} · {human(pr.get('speed'))}/s · {duration(pr.get('eta'))}"
        if pr.get("current"):
            sub += f" · {pr['current']}"
    elif state in z.ACTIVE:
        right, sub = "working", msg
    elif state == "queued":
        right, sub = "queued", ""
    elif state == "review":
        right, sub = "⇣ ready to apply", f"Restore of {st.get('pull_snap', 'latest')} ready: {z.pending(st)}"
    elif state == "error":
        right, sub = "✗ error", msg
    elif state == "cancelled":
        right, sub = "■ cancelled", msg
    else:
        right = "✓ up to date" if st.get("last_ok") else "never backed up"
        sub = msg
    last = (f"last {time.strftime('%d/%m/%Y %H:%M', time.localtime(int(st['last_ok'])))} ({ago(st['last_ok'])}) · "
            f"snapshot {st.get('last_snap', '?')} · {st.get('last_files', '?')} files · {human(st.get('last_bytes'))}"
            ) if st.get("last_ok") else "never backed up"
    detail = f"{f.local} · excludes {f.excl or '—'} · {last}"
    acts = []
    if not z.running():
        acts = [L.action(f"r.one:{f.id}", "Back up")]
        acts += ([L.action(f"r.apply:{f.id}", "Apply restore", True), L.action(f"r.discard:{f.id}", "Discard restore")]
                 if state == "review" else [L.action(f"r.restore:{f.id}", "Restore latest"),
                                            L.action(f"r.snaps:{f.id}", "Snapshots")])
        acts += [L.action(f"r.edit:{f.id}", "Edit"), L.action(f"r.rm:{f.id}", "Remove", True)]
    acts.append(L.action(f"r.log:{f.id}", "Log"))
    return L.item(f"r.one:{f.id}", f.name, sub=(sub + " · " if sub else "") + detail, right=right,
                  glyph=f.icon or z.DEFAULT_ICON, on=state == "ok" or (not state and bool(st.get("last_ok"))), actions=acts)


def activity(folders) -> list:
    z = Z()
    try:
        lines = (z.STATE / "runner.log").read_text().splitlines()[-12:]
    except OSError:
        lines = []
    names = {f.id: f.name for f in folders}
    out = []
    for i, ln in enumerate(reversed(lines)):
        m = re.match(r"\d{4}-(\d\d)-(\d\d) (\d\d:\d\d):\d\d (.*)", ln)
        if not m:
            continue
        m2 = re.match(r"\[([^\]]+)\] (.*)", m.group(4))
        who = names.get(m2.group(1), m2.group(1)) if m2 else ""
        out.append(L.info(f"za{i}", f"{m.group(2)}/{m.group(1)} {m.group(3)}" + (f" · {who}" if who else ""),
                          m2.group(2) if m2 else m.group(4)))
    return out


def snaps_group(folders) -> list:
    fid = UI_REF.get("zsnaps") or ""
    f = next((x for x in folders if x.id == fid), None)
    if not f:
        return []
    if BG["snaps_busy"] == fid:
        rows = [L.info("zs-busy", "Reading snapshots…", "")]
    elif BG["snaps_err"]:
        rows = [L.info("zs-err", "Could not read the snapshots", BG["snaps_err"])]
    else:
        snaps = BG["snaps"].get(fid, [])
        rows = [L.item(f"r.pick:{f.id}:{s.get('id', '')}", f"{c[0]} · {c[1]}", sub=f"{c[2]} · {c[3]} files · {c[4]} new",
                       glyph="󰄄", actions=[L.action(f"r.pick:{f.id}:{s.get('id', '')}", "Restore to a stage")])
                for s in snaps for c in [Z().snap_row(s)]] or [L.info("zs-none", "No snapshots yet", "")]
    rows.append(L.button("r.snapsclose", "Close", "Hide this list", "Close"))
    return [L.group(f"Snapshots · {f.name}", rows)]


UI_REF: dict = {}


def groups(ui: dict) -> tuple[list, int]:
    """Grupos de la pestaña Restic y el refresco (s)."""
    global UI_REF
    UI_REF = ui
    z = Z()
    folders = z.read_conf()
    run_ = z.running()
    repo = z.repo_status()
    if not run_ and not BG["checking"] and time.time() - int(repo.get("checked") or 0) > CHECK_EVERY:
        start_check()
    rstate = repo.get("state", "")
    rdesc = ("checking…" if BG["checking"] else "initializing…" if BG["init"]
             else z.REPO_STATES.get(rstate, "not checked yet"))
    repo_rows = [L.info("zrepo", "Repository", f"{z.repo_display() or 'not configured: use Repository'} · {rdesc}",
                        repo.get("msg", "") if rstate not in ("", "ok") else "")]
    if run_:
        cur = next(((i, f) for i, f in enumerate(folders, 1) if z.status(f.id)[0].get("state") in z.ACTIVE), None)
        verb = z.verb_for(z.status(cur[1].id)[0].get("state", "")).capitalize() if cur else ""
        head = f"{verb} {cur[1].name} ({cur[0]}/{len(folders)})" if cur else "Preparing"
        ctl = [L.button("r.cancel", head, "A backup keeps what was already sent; a restore is thrown away",
                        "Cancel", danger=True)]
    else:
        lasts = [z.status(f.id)[0].get("last_ok") for f in folders]
        head = ("No folders yet" if not folders else "Some folders are not backed up" if not all(lasts)
                else f"All backed up · oldest {ago(min(int(x) for x in lasts))}")
        ctl = [L.button("r.all", "Back up all", head, "Back up")] if folders else [L.info("znone", "Backup", head)]
    ctl += [L.button("r.add", "Add folder", "Local folder → restic repository", "Add"),
            L.button("r.repo", "Repository", "Restic URL (rest:, sftp:, s3:, local path) and optional HTTP user", "Set"),
            L.button("r.creds", "Credentials", "HTTP and repository passwords, stored in gnome-keyring", "Set"),
            L.button("r.check", "Check connection", "Credentials, network and repository", "Check")]
    if rstate == "uninit" and not run_:
        ctl.append(L.button("r.init", "Initialize repository", "Only once: creates the restic repository",
                            "Initialize", danger=True))
    act = activity(folders)
    out = [L.group("Restic", repo_rows + ctl)] + snaps_group(folders) + [
        L.group("Folders", [folder_row(f) for f in folders] or [L.info("znof", "No folders", "Add one")]),
        L.group("Activity", act or [L.info("znoact", "No activity yet", "")])]
    busy = run_ or BG["checking"] or BG["init"] or BG["snaps_busy"]
    return out, 2 if busy else 5


# ── formularios ──

def fields(v: dict) -> list:
    z = Z()
    return [{"name": "local", "label": "LOCAL FOLDER", "text": v.get("local", str(Path.home()) + "/")},
            {"name": "name", "label": "NAME (empty = folder name)", "text": v.get("name", "")},
            {"name": "icon", "label": "ICON (NERD FONT)", "text": v.get("icon", z.DEFAULT_ICON)},
            {"name": "excl", "label": "EXCLUDE (space separated; with / it's relative to the root)",
             "text": v.get("excl", z.DEFAULT_EXCL)}]


def cred_fields() -> list:
    out = [{"name": "rest", "label": "HTTP PASSWORD (REST: REPOSITORIES ONLY)", "text": "", "secret": True}]
    if not Z().repo_password_locked():
        out += [{"name": "repo", "label": "REPOSITORY ENCRYPTION PASSWORD", "text": "", "secret": True},
                {"name": "repo2", "label": "REPOSITORY ENCRYPTION PASSWORD (AGAIN)", "text": "", "secret": True}]
    return out


def act(key: str, text=None, ui: dict | None = None):
    z = Z()
    ui = ui if ui is not None else UI_REF
    op, _, arg = key.partition(":")
    op = op.removeprefix("r.")
    folders = z.read_conf()
    fid, _, snap = arg.partition(":")
    f = next((x for x in folders if x.id == fid), None)

    if op == "log" and f:
        return L.text_view(f"Log · {f.name}", z.folder_log(f))
    if op == "snapsclose":
        ui.pop("zsnaps", None)
        return L.ok()
    if op == "check":
        start_check(manual=True)
        return L.ok("Checking the repository…")
    if op == "repo":
        cfg = z.settings()

        def repo_fields(v: dict) -> list:
            return [{"name": "repo", "label": "REPOSITORY (rest:https://…, sftp:…, s3:…, /path)", "text": v.get("repo", "")},
                    {"name": "rest_user", "label": "HTTP USER (REST: REPOSITORIES ONLY, OPTIONAL)", "text": v.get("rest_user", "")}]

        if text is None:
            return L.form("r.repo", "Repository", repo_fields(cfg), hint=f"Saved in {z.CONF}.\nPasswords go to the keyring.",
                          ok_label="Save")
        v = {"repo": "", "rest_user": "", **L.parse_form(text)}
        if not v["repo"].strip():
            return L.form("r.repo", "Repository", repo_fields(v), error="The repository is missing", ok_label="Save")
        z.save_settings(v["repo"], v["rest_user"])
        start_check(manual=True)
        return L.ok("Repository saved: checking…")
    if op == "creds":
        if text is None:
            return L.form("r.creds", "Restic credentials", cred_fields(), hint=z.credentials_hint(), ok_label="Save")
        v = {"rest": "", "repo": "", "repo2": "", **L.parse_form(text)}
        if err := z.save_credentials(v):
            return L.form("r.creds", "Restic credentials", cred_fields(), error=err, hint=z.credentials_hint(),
                          ok_label="Save")
        start_check(manual=True)
        return L.ok("Saved in the keyring: checking the repository…")
    if op == "cancel":
        if not z.running():
            return L.ok()
        if not L.yes(text):
            return L.confirm("r.cancel", "Cancel transfer", "A backup keeps what was already sent and reuses it next\n"
                             "time; a restore is thrown away. Cancel?", ok_label="Cancel")
        z.zb("cancel")
        return L.ok("Cancelled")
    if z.running() and op in ("one", "all", "edit", "rm", "add", "restore", "apply", "discard", "pick", "snaps", "init"):
        return L.fail("A transfer is in progress: wait for it to finish or cancel it")
    if op == "init":
        if z.repo_status().get("state") != "uninit":
            return L.fail("Check the connection first: init is only for a repository that doesn't exist")
        if not L.yes(text):
            return L.confirm("r.init", "Initialize repository",
                             f"Creates a new restic repository at\n{z.repo_display()}\nencrypted with the password stored in "
                             "the keyring.\n\nIs that password saved in your password manager?\n"
                             "Without it the backups can't be read. Initialize?", ok_label="Initialize")
        BG["init"] = True
        threading.Thread(target=_init, daemon=True).start()
        return L.ok("Initializing the repository…")
    if op == "snaps" and f:
        ui["zsnaps"] = f.id
        BG["snaps_busy"], BG["snaps_err"] = f.id, ""
        threading.Thread(target=_snaps, args=(f.id,), daemon=True).start()
        return L.ok(f"Reading the snapshots of {f.name}…")
    if op == "pick" and f and snap:
        if not L.yes(text):
            return L.confirm(key, "Restore snapshot", f"Snapshot {snap[:8]} of {f.name} is restored to a stage.\n"
                             "Nothing local changes until you apply it. Restore?", danger=False, ok_label="Restore")
        ui.pop("zsnaps", None)
        z.zb("restore", f.id, snap)
        return L.ok(f"Restoring {f.name} ({snap[:8]}): nothing local changes until you apply it")
    if op == "restore" and f:
        z.zb("restore", f.id)
        return L.ok(f"Restoring {f.name}: nothing local changes until you apply it")
    if op in ("apply", "discard") and f:
        st = z.status(f.id)[0]
        if st.get("state") != "review":
            return L.fail("Nothing to apply: restore first")
        if op == "discard":
            if not L.yes(text):
                return L.confirm(key, "Discard restore", f"The restore of {f.name} is deleted; nothing local\n"
                                 "was changed. Discard?", ok_label="Discard")
            z.zb("discard", f.id)
            return L.ok("Restore discarded")
        if not L.yes(text):
            return L.confirm(key, "Apply restore", z.apply_message(f, st), ok_label="Apply")
        z.zb("apply", f.id)
        return L.ok(f"Applying the restore to {f.name}")
    if op == "all":
        z.zb("start")
        return L.ok("Backing up all folders")
    if op == "one" and f:
        z.zb("start", f.id)
        return L.ok(f"Backing up {f.name}")
    if op == "add":
        if text is None:
            return L.form("r.add", "Add folder", fields({}), hint="The name is filled in automatically if left empty.")
        v = z.normalize(L.parse_form(text))
        if err := z.check_folder(v, folders):
            return L.form("r.add", "Add folder", fields(v), error=err)
        z.add_folder(v)
        return L.ok(f"{v['name']} added: Back up sends it")
    if op == "edit" and f:
        if text is None:
            return L.form(key, f"Edit {f.name}", fields({"local": f.local, "name": f.name, "icon": f.icon, "excl": f.excl}))
        v = z.normalize(L.parse_form(text))
        if err := z.check_folder(v, folders, f.id):
            return L.form(key, f"Edit {f.name}", fields(v), error=err)
        z.edit_folder(f.id, v)
        return L.ok("Saved")
    if op == "rm" and f:
        if not L.yes(text):
            return L.confirm(key, "Remove folder", f"{f.name} will no longer be backed up.\n"
                             "Its snapshots stay in the repository (this backup never deletes them). Remove?", ok_label="Remove")
        z.remove_folder(f.id)
        return L.ok(f"{f.name} removed")
    return L.ok()

