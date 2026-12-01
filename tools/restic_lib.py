"""
restic_lib.py — lado sin Textual del backup restic (a un repositorio propio).

Lo comparten la pestaña Restic de la TUI (restic_pane.py) y la GUI
(tools/gui/sections/_restic.py): config, estado, llamadas a
scripts/restic-backup.sh y los secretos en gnome-keyring.

Los secretos se guardan con `secret-tool store` pasándolos por stdin (nunca
en argv, archivos ni logs) y solo se consulta si existen (código de salida
de `secret-tool lookup`, sin leer el valor).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# Raíz del repo: DOTFILES_DIR si está exportado; si no, un nivel arriba de tools/
DOTFILES = Path(os.environ.get("DOTFILES_DIR") or Path(__file__).resolve().parents[1])
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
STATE_HOME = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
CONF = Path(os.environ.get("RESTIC_BACKUP_CONF") or CONFIG_HOME / "dotfiles" / "restic-backup.conf")
EXAMPLE = DOTFILES / "restic-backup.conf.example"
STATE = Path(os.environ.get("RESTIC_BACKUP_STATE") or STATE_HOME / "dotfiles" / "restic-backup")
SCRIPT = DOTFILES / "scripts" / "restic-backup.sh"
DEFAULT_ICON = "󰉋"
DEFAULT_EXCL = ".git node_modules"
ACTIVE = {"uploading", "downloading", "planning", "applying"}
TRANSFER = {"uploading", "downloading"}
KEYRING = ["service", "restic-backup"]
SECRETS = {"rest": "Restic backup: HTTP password (rest-server)", "repo": "Restic backup: repository encryption password"}
REPO_STATES = {"ok": "connected", "uninit": "not initialized", "nocreds": "credentials missing",
               "unreachable": "unreachable", "error": "error"}


@dataclass
class RFolder:
    id: str
    icon: str
    name: str
    local: str
    excl: str

    def line(self) -> str:
        return "|".join([self.id, self.icon, self.name, self.local, self.excl])


# ── restic-backup.conf: ajustes `clave=valor` + carpetas (id|ícono|nombre|local|exclusiones) ──

def is_folder_line(raw: str) -> bool:
    """Una carpeta es `id|…`: el id no lleva espacios ni `=` ni `#` (así los ajustes repo=… no cuentan)."""
    return bool(re.match(r"^[^#|=\s]+\|", raw))


def settings() -> dict:
    """Ajustes `clave=valor` del conf (repo, rest_user); RESTIC_BACKUP_REPO / _REST_USER mandan."""
    d: dict = {}
    try:
        for raw in CONF.read_text().splitlines():
            m = re.match(r"^\s*([a-z_]+)=\s*(.*)$", raw)
            if m:
                d[m.group(1)] = m.group(2).strip()
    except OSError:
        pass
    for key, var in (("repo", "RESTIC_BACKUP_REPO"), ("rest_user", "RESTIC_BACKUP_REST_USER")):
        if os.environ.get(var):
            d[key] = os.environ[var]
    return d


def repo_url() -> str:
    return settings().get("repo", "")


def repo_display() -> str:
    """El repo para mostrar: sin la contraseña si la URL la trae (rest:https://user:pass@host)."""
    return re.sub(r"(://[^/:@\s]+):[^/@\s]*@", r"\1:***@", repo_url())


def save_settings(repo: str, rest_user: str = "") -> None:
    """Escribe repo= y rest_user= en el conf (reemplaza los activos, el resto queda igual)."""
    try:
        lines = (CONF if CONF.exists() else EXAMPLE).read_text().splitlines()
    except OSError:
        lines = []
    lines = [ln for ln in lines if not re.match(r"^\s*(repo|rest_user)=", ln)]
    new = [f"repo={repo.strip()}"] + ([f"rest_user={rest_user.strip()}"] if rest_user.strip() else [])
    at = next((i for i, ln in enumerate(lines) if is_folder_line(ln)), len(lines))
    lines[at:at] = new
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".conf.tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.replace(tmp, CONF)


def read_conf() -> list[RFolder]:
    out = []
    try:
        for raw in CONF.read_text().splitlines():
            if not is_folder_line(raw):
                continue
            out.append(RFolder(*(raw.split("|") + [""] * 5)[:5]))
    except OSError:
        pass
    return out


def write_conf(folders: list[RFolder]) -> None:
    """Reescribe las carpetas conservando comentarios y ajustes (temporal + os.replace)."""
    try:
        keep = [ln for ln in (CONF if CONF.exists() else EXAMPLE).read_text().splitlines()
                if not is_folder_line(ln) and ln.strip()]
    except OSError:
        keep = []
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".conf.tmp")
    tmp.write_text("\n".join(keep + [f.line() for f in folders]) + "\n")
    os.replace(tmp, CONF)


def kv(path: Path) -> dict:
    d = {}
    try:
        for ln in path.read_text().splitlines():
            if "=" in ln:
                k, v = ln.split("=", 1)
                d[k] = v
    except OSError:
        pass
    return d


def status(fid: str) -> tuple[dict, dict]:
    return kv(STATE / f"{fid}.status"), kv(STATE / f"{fid}.progress")


def repo_status() -> dict:
    return kv(STATE / "_repo.status")


def running() -> bool:
    """Igual que `restic-backup.sh running`, sin lanzar un proceso."""
    try:
        pid = int((STATE / "runner.pid").read_text().strip())
        cmd = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ")
        return b"restic-backup.sh run" in cmd
    except (OSError, ValueError):
        return False


def zb(*args: str, timeout: int = 180) -> tuple[int, str]:
    """Corre el script y devuelve (código, salida). check/init/snapshots tardan: llamar desde un hilo."""
    try:
        p = subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, "The repository did not answer in time"


def verb_for(state: str) -> str:
    return {"downloading": "restoring", "planning": "restoring", "applying": "applying"}.get(state, "uploading")


def pending(st: dict) -> str:
    return (f"{st.get('pull_new', 0)} new · {st.get('pull_changed', 0)} changed · "
            f"{st.get('pull_removed', 0)} to remove")


def apply_message(f: RFolder, st: dict) -> str:
    """Texto de la confirmación de aplicar una restauración (TUI y GUI)."""
    msg = (f"{f.local} will match snapshot {st.get('pull_snap', 'latest')}:\n\n"
           f"  {st.get('pull_new', 0)} new files\n"
           f"  {st.get('pull_changed', 0)} local files overwritten\n"
           f"  {st.get('pull_removed', 0)} local files removed (not in the snapshot)\n\n"
           f"Overwritten and removed files go to the local trash:\n{STATE / 'trash' / f.id}\n"
           f"Excluded paths ({f.excl or 'none'}) are left alone.")
    try:
        live = Path(f.local).resolve() == DOTFILES.resolve()
    except OSError:
        live = False
    if live:
        msg += "\n\n⚠ This is the dotfiles repo: it is symlinked into ~/.config,\nso the changes apply to the running system."
    return msg + "\n\nApply?"


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "folder"


# ── Formulario de carpeta (TUI y GUI) ──

def check_folder(v: dict, folders: list[RFolder], me: str = "") -> Optional[str]:
    if not v["name"]:
        return "The name is missing"
    if "|" in "".join(v.values()):
        return "| can't be used"
    if any(f.name == v["name"] and f.id != me for f in folders):
        return f"There is already a folder called {v['name']}"
    if not Path(v["local"]).expanduser().is_dir():
        return f"Folder not found: {v['local']}"
    return None


def normalize(v: dict) -> dict:
    v = {k: str(v.get(k, "")).strip() for k in ("local", "name", "icon", "excl")}
    v["local"] = str(Path(v["local"]).expanduser().resolve()) if v["local"] else ""
    if not v["name"]:
        v["name"] = Path(v["local"]).name if v["local"] else ""
    v["icon"] = v["icon"] or DEFAULT_ICON
    return v


def add_folder(v: dict) -> RFolder:
    folders = read_conf()
    fid, base, n = slug(v["name"]), slug(v["name"]), 2
    while any(f.id == fid for f in folders):
        fid, n = f"{base}-{n}", n + 1
    f = RFolder(fid, v["icon"], v["name"], v["local"], v["excl"])
    write_conf(folders + [f])
    return f


def edit_folder(fid: str, v: dict) -> None:
    folders = read_conf()
    for g in folders:
        if g.id == fid:
            g.icon, g.name, g.local, g.excl = v["icon"], v["name"], v["local"], v["excl"]
    write_conf(folders)


def remove_folder(fid: str) -> None:
    """Saca la carpeta de la lista; sus snapshots quedan en el repositorio (este backup nunca borra)."""
    write_conf([g for g in read_conf() if g.id != fid])
    for ext in ("status", "progress", "last.log", "plan"):
        (STATE / f"{fid}.{ext}").unlink(missing_ok=True)


def folder_log(f: RFolder) -> str:
    try:
        last = (STATE / f"{f.id}.last.log").read_text() or "(empty)\n"
    except OSError:
        last = "(none yet)\n"
    try:
        hist = "\n".join([ln for ln in (STATE / "runner.log").read_text().splitlines()
                          if f"[{f.id}]" in ln][-200:]) or "(empty)"
    except OSError:
        hist = "(empty)"
    return f"Last run\n\n{last}\nHistory\n\n{hist}"


# ── Secretos (gnome-keyring) ──

def has_secret(key: str) -> bool:
    try:
        return subprocess.run(["secret-tool", "lookup", *KEYRING, "key", key], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=15).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def store_secret(key: str, value: str) -> Optional[str]:
    """Guarda un secreto en el keyring (por stdin). Devuelve un error o None."""
    try:
        p = subprocess.run(["secret-tool", "store", f"--label={SECRETS[key]}", *KEYRING, "key", key],
                           input=value, text=True, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"secret-tool failed: {e.__class__.__name__}"
    return None if p.returncode == 0 else (p.stderr.strip() or "secret-tool failed (keyring locked?)")


def repo_password_locked() -> bool:
    """Con el repo andando, la clave de cifrado ya no se cambia desde acá (sería `restic key`)."""
    return repo_status().get("state") == "ok"


def save_credentials(v: dict) -> Optional[str]:
    """v: {rest, repo, repo2}; vacío = no cambia. Devuelve un error o None."""
    rest, repo, repo2 = v.get("rest", ""), v.get("repo", ""), v.get("repo2", "")
    if repo and repo_password_locked():
        return "The repository already works with its password: it can't be changed here"
    if repo != repo2:
        return "The repository passwords don't match"
    if not rest and not repo:
        return "Nothing to save: both fields are empty"
    for key, val in (("rest", rest), ("repo", repo)):
        if val and (err := store_secret(key, val)):
            return err
    return None


def credentials_hint() -> str:
    s = {k: "set" if has_secret(k) else "missing" for k in SECRETS}
    user = settings().get("rest_user") or "none (set rest_user= in the conf if the server needs one)"
    hint = (f"HTTP user: {user} · stored: HTTP {s['rest']}, repository {s['repo']}.\n"
            "Empty fields keep what is stored. Secrets go to gnome-keyring only.")
    if not repo_password_locked():
        hint += ("\nSave the repository password in your password manager FIRST:\n"
                 "without it the backups can't be read.")
    return hint


# ── Snapshots ──

def snapshots(fid: str) -> tuple[list[dict], str]:
    """Snapshots de la carpeta, del más nuevo al más viejo. Llamar desde un hilo."""
    try:
        p = subprocess.run(["bash", str(SCRIPT), "snapshots", fid], capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        return [], "The repository did not answer in time"
    if p.returncode != 0:
        err = p.stderr.strip()
        return [], err.splitlines()[-1] if err else f"restic exited with error {p.returncode}"
    try:
        snaps = json.loads(p.stdout) or []
    except ValueError:
        return [], "Unexpected answer from restic"
    return sorted(snaps, key=lambda s: s.get("time", ""), reverse=True), ""


def snap_row(s: dict) -> list[str]:
    summ = s.get("summary") or {}
    when = s.get("time", "")[:16].replace("T", " ")
    return [s.get("short_id", s.get("id", "")[:8]), when, s.get("hostname", ""),
            str(summ.get("total_files_processed", "")), str(summ.get("files_new", ""))]
