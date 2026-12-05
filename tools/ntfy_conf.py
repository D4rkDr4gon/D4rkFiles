#!/usr/bin/env python3
"""
ntfy_conf.py — backend del cliente de ntfy (sin Textual): lo usan Settings → Notifications
(TUI) y su módulo GUI (tools/gui/sections/notifications.py).

Dos archivos:
- `~/.config/dotfiles/ntfy.json` (config del usuario, SIN secretos; ejemplo en `ntfy.json.example`):
  servidor, topics (on/off, prioridad mínima, título) y cómo se traduce la prioridad a urgencia de dunst.
- `~/.config/ntfy/client.yml` (dir 700, archivo 600, fuera de git): lo GENERA `render()` a partir
  de ntfy.json + las credenciales, que viven solo ahí (se leen del archivo actual y se conservan).
  Lo lee `ntfy-client.service` (unidad del paquete: `ntfy subscribe --from-config`).

El token nunca se imprime ni se devuelve: `auth()` solo dice qué hay ("token", "user", "none").
El comando de cada mensaje es `scripts/ntfy-notify.sh` (prioridad → urgencia de notify-send).

Variables para probar contra copias: NTFY_CONF (ntfy.json), NTFY_CLIENT_YML (client.yml).

CLI: `ntfy_conf.py render` regenera client.yml; `ntfy_conf.py status` (JSON, sin secretos).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DOTFILES = Path(os.environ.get("DOTFILES_DIR") or Path(__file__).resolve().parents[1])   # raíz del repo
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
CONF = Path(os.environ.get("NTFY_CONF") or CONFIG_HOME / "dotfiles" / "ntfy.json")
CLIENT_YML = Path(os.environ.get("NTFY_CLIENT_YML") or CONFIG_HOME / "ntfy" / "client.yml")
NOTIFY = DOTFILES / "scripts" / "ntfy-notify.sh"
UNIT = "ntfy-client.service"

PRIORITIES = ["min", "low", "default", "high", "urgent"]          # 1..5 en ntfy
URGENCY_MODES = {                                                 # modo → descripción visible
    "high": "high + urgent → critical",
    "urgent": "only urgent → critical",
    "off": "off (all normal)",
}
TOPIC_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")                   # lo que acepta ntfy


# ── ntfy.json ─────────────────────────────────────────────

def _default() -> dict:
    return {"host": "", "urgency": "high", "topics": []}


def load() -> dict:
    """Config versionada; la primera vez se siembra con lo que haya en client.yml."""
    try:
        c = json.loads(CONF.read_text())
    except (OSError, ValueError):
        c = _seed()
    c = {**_default(), **c}
    c["topics"] = [{"topic": t["topic"], "enabled": t.get("enabled", True),
                    "min_priority": t.get("min_priority", "min"), "label": t.get("label", "")}
                   for t in c.get("topics", []) if t.get("topic")]
    if c["urgency"] not in URGENCY_MODES:
        c["urgency"] = "high"
    return c


def save(c: dict) -> None:
    CONF.parent.mkdir(parents=True, exist_ok=True)
    _atomic(CONF, json.dumps(c, indent=2, ensure_ascii=False) + "\n", 0o644)


def _seed() -> dict:
    y = _read_yml()
    c = _default()
    c["host"] = y.get("default-host", "")
    c["topics"] = [{"topic": t, "enabled": True, "min_priority": "min", "label": ""} for t in y.get("_topics", [])]
    return c


# ── client.yml (solo lo necesario: no hay PyYAML) ─────────

def _unquote(v: str) -> str:
    v = v.strip()
    if v.startswith('"'):
        try:
            return json.loads(v)
        except ValueError:
            return v.strip('"')
    if v.startswith("'"):
        return v[1:-1].replace("''", "'")
    return re.sub(r"\s+#.*$", "", v)


def _read_yml() -> dict:
    """Claves `default-*` de nivel superior y los topics de `subscribe`."""
    out: dict = {"_topics": []}
    try:
        text = CLIENT_YML.read_text()
    except OSError:
        return out
    for line in text.splitlines():
        m = re.match(r"^(default-[a-z-]+):\s*(.*)$", line)
        if m:
            out[m.group(1)] = _unquote(m.group(2))
            continue
        m = re.match(r"^\s*-\s*topic:\s*(.+)$", line)
        if m:
            out["_topics"].append(_unquote(m.group(1)))
    return out


def auth() -> str:
    """Qué credencial hay en client.yml, sin revelarla: token | user | none."""
    y = _read_yml()
    if y.get("default-token"):
        return "token"
    if y.get("default-user"):
        return "user"
    return "none"


def auth_user() -> str:
    return _read_yml().get("default-user", "")


def _q(s: str) -> str:
    """Escalar YAML seguro: una cadena JSON es YAML válido."""
    return json.dumps(s, ensure_ascii=False)


def _command(mode: str, label: str = "") -> str:
    cmd = f"{NOTIFY} {mode}"
    if label:
        cmd += " " + "'" + label.replace("'", "'\\''") + "'"
    return cmd


def render_text(c: dict, creds: dict) -> str:
    lines = ["# client.yml — GENERADO por Settings → Notifications (tools/ntfy_conf.py), no editar.",
             "# Fuente: ~/.config/dotfiles/ntfy.json; las credenciales viven solo acá.",
             f"default-host: {_q(c['host'])}"]
    if creds.get("token"):
        lines.append(f"default-token: {_q(creds['token'])}")
    elif creds.get("user"):
        lines += [f"default-user: {_q(creds['user'])}", f"default-password: {_q(creds.get('password', ''))}"]
    lines.append(f"default-command: {_q(_command(c['urgency']))}")
    on = [t for t in c["topics"] if t["enabled"]]
    lines.append("subscribe:" if on else "subscribe: []")
    for t in on:
        lines.append(f"  - topic: {_q(t['topic'])}")
        if t["label"]:
            lines.append(f"    command: {_q(_command(c['urgency'], t['label']))}")
        lo = PRIORITIES.index(t["min_priority"]) if t["min_priority"] in PRIORITIES else 0
        if lo > 0:
            lines += ["    if:", f"      priority: {_q(','.join(PRIORITIES[lo:]))}"]
    return "\n".join(lines) + "\n"


def _creds() -> dict:
    y = _read_yml()
    return {"token": y.get("default-token", ""), "user": y.get("default-user", ""),
            "password": y.get("default-password", "")}


def render(creds: dict | None = None) -> None:
    """Escribe client.yml (600, atómico). La primera vez guarda una copia del original a mano."""
    c = load()
    if not CONF.exists():
        save(c)
    creds = _creds() if creds is None else creds
    CLIENT_YML.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(CLIENT_YML.parent, 0o700)
    bak = CLIENT_YML.with_name(CLIENT_YML.name + ".pre-dotfiles")
    if CLIENT_YML.exists() and not bak.exists() and "GENERADO por Settings" not in CLIENT_YML.read_text():
        _atomic(bak, CLIENT_YML.read_text(), 0o600)
    _atomic(CLIENT_YML, render_text(c, creds), 0o600)


def set_auth(mode: str, token: str = "", user: str = "", password: str = "") -> None:
    """mode: token | user | none. Un token/contraseña vacío conserva el actual."""
    cur = _creds()
    if mode == "token":
        creds = {"token": token or cur["token"]}
    elif mode == "user":
        creds = {"user": user or cur["user"],
                 "password": password or (cur["password"] if (user or cur["user"]) == cur["user"] else "")}
    else:
        creds = {}
    render(creds)


def _atomic(path: Path, text: str, mode: int) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# ── Edición de la config (guardan + regeneran) ───────────

def update(fn) -> dict:
    c = load()
    fn(c)
    save(c)
    render()
    return c


def valid_topic(name: str) -> str | None:
    return None if TOPIC_RE.match(name) else "Letters, digits, - and _ only (max 64)"


def valid_host(host: str) -> str | None:
    p = urllib.parse.urlparse(host)
    return None if p.scheme in ("http", "https") and p.netloc else "Must be a URL like https://ntfy.example.com"


# ── Servicio y servidor ──────────────────────────────────

def _run(cmd: list[str], timeout: int = 10) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def service() -> dict:
    active = _run(["systemctl", "--user", "is-active", UNIT]).stdout.strip()
    enabled = _run(["systemctl", "--user", "is-enabled", UNIT]).stdout.strip()
    return {"active": active == "active", "state": active or "unknown", "enabled": enabled == "enabled",
            "installed": bool(_which("ntfy"))}


def _which(name: str) -> str:
    from shutil import which
    return which(name) or ""


def restart() -> tuple[bool, str]:
    r = _run(["systemctl", "--user", "restart", UNIT])
    return r.returncode == 0, (r.stderr.strip() or "restart failed")


def set_service(on: bool) -> tuple[bool, str]:
    r = _run(["systemctl", "--user", "enable" if on else "disable", "--now", UNIT])
    return r.returncode == 0, (r.stderr.strip().splitlines() or ["systemctl failed"])[-1]


def apply() -> tuple[bool, str]:
    """Tras cambiar la config: reinicia el cliente solo si estaba corriendo."""
    return restart() if service()["active"] else (True, "")


def _request(url: str, timeout: float = 3) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "ntfy-settings"})
    cr = _creds()
    if cr["token"]:
        req.add_header("Authorization", f"Bearer {cr['token']}")
    elif cr["user"]:
        import base64
        req.add_header("Authorization", "Basic " + base64.b64encode(
            f"{cr['user']}:{cr['password']}".encode()).decode())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def health() -> tuple[bool, str]:
    """¿Responde el servidor? (solo por LAN o Tailscale)."""
    host = load()["host"].rstrip("/")
    if not host:
        return False, "no server set"
    try:
        ok = json.loads(_request(f"{host}/v1/health") or b"{}").get("healthy", False)
        return bool(ok), "reachable" if ok else "unhealthy"
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", e)
        return False, f"unreachable ({reason})"


def recent(topic: str, since: str = "24h", limit: int = 30) -> tuple[list[dict], str]:
    """Últimos mensajes de un topic (poll), más nuevos primero. Devuelve (mensajes, error)."""
    host = load()["host"].rstrip("/")
    url = f"{host}/{urllib.parse.quote(topic)}/json?poll=1&since={since}"
    try:
        raw = _request(url, timeout=6).decode(errors="replace")
    except urllib.error.HTTPError as e:
        return [], f"HTTP {e.code}" + (" (no read access to this topic)" if e.code in (401, 403) else "")
    except (urllib.error.URLError, OSError) as e:
        return [], f"unreachable ({getattr(e, 'reason', e)})"
    msgs = []
    for line in raw.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("event") == "message":
            msgs.append(m)
    return list(reversed(msgs))[:limit], ""


def format_recent(topic: str, msgs: list[dict], err: str) -> str:
    from datetime import datetime
    if err:
        return f"Could not read {topic}: {err}"
    if not msgs:
        return f"No messages in {topic} in the last 24 h."
    out = []
    for m in msgs:
        when = datetime.fromtimestamp(m.get("time", 0)).strftime("%a %d %H:%M")
        prio = PRIORITIES[min(max(int(m.get("priority", 3)), 1), 5) - 1]
        tags = f"  [{', '.join(m['tags'])}]" if m.get("tags") else ""
        head = f"{when}  {prio:<7} {m.get('title') or ''}{tags}".rstrip()
        out.append(head + "\n    " + (m.get("message") or "").replace("\n", "\n    "))
    return "\n\n".join(out)


def log(lines: int = 60) -> str:
    r = _run(["journalctl", "--user", "-u", UNIT, "-n", str(lines), "--no-pager", "-o", "short-iso"])
    return r.stdout.strip() or r.stderr.strip() or "(empty)"


def preview(priority: int) -> None:
    """Muestra una notificación local como la mostraría el cliente (no pasa por el servidor)."""
    env = {**os.environ, "NTFY_TOPIC": "preview", "NTFY_TITLE": f"ntfy preview · {PRIORITIES[priority - 1]}",
           "NTFY_MESSAGE": f"How a priority {priority} ({PRIORITIES[priority - 1]}) message looks",
           "NTFY_PRIORITY": str(priority), "NTFY_TAGS": ""}
    subprocess.Popen(["bash", str(NOTIFY), load()["urgency"]], env=env,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def status() -> dict:
    c = load()
    return {**c, "auth": auth(), "service": service()}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "render":
        render()
    elif cmd == "status":
        print(json.dumps(status(), indent=2))
    else:
        sys.exit("usage: ntfy_conf.py [render|status]")
