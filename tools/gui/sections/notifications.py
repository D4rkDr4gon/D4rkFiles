"""Notifications (GUI): paridad con NotificationsView — historial de dunst (leer el mensaje
completo, borrar todo), No molestar (scripts/dnd.sh: on/off, 1 h, 2 h, hasta mañana 08:00, tiempo a
medida, silenciar apps puntuales y agregar apps del historial o por nombre), modo foco
(scripts/focus-mode.sh) y el cliente de ntfy (tools/ntfy_conf.py: servicio, servidor y
credenciales, prioridad → urgencia, vista previa, log y topics: on/off, prioridad mínima, título,
mensajes recientes, agregar/borrar)."""

from __future__ import annotations

import html
import json
import re
import sys
import time
from datetime import datetime, timedelta

from . import _lib as L

UI: dict = {}
DND = str(L.DOTFILES / "scripts" / "dnd.sh")
FOCUS = str(L.DOTFILES / "scripts" / "focus-mode.sh")
STATE: dict = {"items": [], "health": (False, "checking…"), "health_at": 0.0}
sys.path.insert(0, str(L.TOOLS))
import ntfy_conf as N  # noqa: E402


def dnd_state() -> dict:
    try:
        return json.loads(L.run(["bash", DND, "--status"]).stdout)
    except ValueError:
        return {"active": False, "remaining": "", "apps": []}


def history() -> list:
    try:
        data = json.loads(L.run(["dunstctl", "history"]).stdout or "{}").get("data", [[]])[0]
    except (ValueError, IndexError):
        data = []
    items = [{k: (n.get(k) or {}).get("data", "") for k in ("id", "appname", "summary", "body")} for n in data]
    for n in items:
        for k in ("summary", "body"):
            n[k] = re.sub(r"<[^>]+>", "", html.unescape(html.unescape(str(n[k]))))
    STATE["items"] = items
    return items


def get() -> dict:
    st = dnd_state()
    focus = L.run(["bash", FOCUS, "status"]).returncode == 0
    dnd = [L.toggle("dnd", "Do Not Disturb", (f"On · turns off in {st['remaining']}" if st.get("remaining") else "On until turned off")
                    if st.get("active") else "Silence popups", bool(st.get("active"))),
           L.toggle("focus", "Focus mode", "Do Not Disturb + hides music, weather, phone and money widgets", focus),
           L.button("t:3600", "⏱  On for 1 hour", "", "Start"), L.button("t:7200", "⏱  On for 2 hours", "", "Start"),
           L.button("t:morning", "⏱  On until tomorrow 08:00", "", "Start"),
           L.button("t:custom", "⏱  On for a custom time…", "Hours, e.g. 3 or 1.5", "Set")]
    apps = [L.toggle(f"app:{a['app']}", f"Silence {a['app']}", "silenced" if a["enabled"] else "allowed", a["enabled"])
            for a in st.get("apps", [])]
    apps.append(L.button("add", "Silence an app…", "From the history or by name", "Add"))
    items = history()
    q = (UI.get("search") or "").lower()
    hist = [L.item(f"n:{n['id']}", n["summary"] or n["appname"] or "(no title)", sub=" ".join(n["body"].split())[:110],
                   right=n["appname"]) for n in items
            if not q or q in (n["appname"] + n["summary"] + n["body"]).lower()]
    head = [L.button("clear", "Clear history", f"{len(items)} in history", "Clear all", danger=True)] if items else []
    p = L.page("Notifications", "History, Do Not Disturb, focus mode and ntfy", [
        L.group("Do Not Disturb", dnd), L.group("Silenced apps", apps), *ntfy_groups(),
        L.group("History", head + (hist or [L.info("empty", "History is empty", "")]))], refresh=5)
    p["search"] = "Filter the history…"
    return p


# ── ntfy ──

def health() -> tuple:
    """Salud del servidor, cacheada 60 s (la página se refresca cada 5 s)."""
    if time.time() - STATE["health_at"] > 60:
        STATE["health"], STATE["health_at"] = N.health(), time.time()
    return STATE["health"]


def ntfy_groups() -> list:
    st = N.status()
    svc = st["service"]
    if not svc["installed"]:
        return [L.group("ntfy", [L.info("ntfy:none", "ntfy is not installed", "AUR: ntfysh-bin")])]
    ok, why = health()
    auth = {"token": "token ••••", "user": "user + password", "none": "no auth"}[st["auth"]]
    rows = [L.toggle("ntfy:svc", "ntfy client", f"{'Running' if svc['active'] else svc['state'].capitalize()}"
                     f" · server {'✓' if ok else '✗'} {why}", svc["active"]),
            L.button("ntfy:server", "Server & credentials", f"{st['host'].split('://', 1)[-1] or 'not set'} · {auth}",
                     "Edit"),
            L.choice("ntfy:urgency", "Priority → urgency", N.URGENCY_MODES[st["urgency"]] + " · min/low → low",
                     st["urgency"], list(N.URGENCY_MODES)),
            L.button("ntfy:preview", "Preview a priority", "Local popup, nothing is sent", "Preview"),
            L.button("ntfy:log", "Client log", "journalctl --user -u ntfy-client", "Open")]
    topics = []
    for t in st["topics"]:
        extra = ([f"≥ {t['min_priority']}"] if t["min_priority"] != "min" else []) + ([t["label"]] if t["label"] else [])
        topics.append(L.item(f"nt:{t['topic']}", t["topic"], sub=" · ".join(extra) or "all priorities",
                             right="on" if t["enabled"] else "off", on=t["enabled"],
                             actions=[L.action(f"ntflip:{t['topic']}", "Turn off" if t["enabled"] else "Turn on"),
                                      L.action(f"ntedit:{t['topic']}", "Edit"),
                                      L.action(f"ntrecent:{t['topic']}", "Recent"),
                                      L.action(f"ntdel:{t['topic']}", "Delete", danger=True)]))
    topics.append(L.button("ntadd", "Add a topic…", "Subscribe to another topic of the server", "Add"))
    on = sum(t["enabled"] for t in st["topics"])
    return [L.group("ntfy", rows), L.group(f"ntfy topics · {on}/{len(st['topics'])} on", topics)]


def ntfy_apply(fn, msg: str) -> dict:
    """Guarda ntfy.json, regenera client.yml y reinicia el cliente si estaba corriendo."""
    try:
        fn()
        good, err = N.apply()
    except OSError as e:
        good, err = False, str(e)
    return L.ok(msg) if good else L.fail(err)


def topic_fields(t: dict) -> list:
    return [{"name": "topic", "label": "TOPIC", "text": t["topic"]},
            {"name": "enabled", "label": "NOTIFICATIONS", "text": "on" if t["enabled"] else "off",
             "choices": [["On", "on"], ["Off (keep it in the list)", "off"]]},
            {"name": "min_priority", "label": "MINIMUM PRIORITY", "text": t["min_priority"],
             "choices": [[p if p != "min" else "min (every message)", p] for p in N.PRIORITIES]},
            {"name": "label", "label": "TITLE WHEN THE MESSAGE HAS NONE", "text": t["label"]}]


def ntfy_topic_act(key: str, old: str, text) -> dict:
    topics = N.load()["topics"]
    t = next((x for x in topics if x["topic"] == old), None) or {"topic": "", "enabled": True,
                                                                 "min_priority": "min", "label": ""}
    title = "Edit topic" if old else "Subscribe to a topic"
    if text is None:
        return L.form(key, title, topic_fields(t), hint="e.g. homelab-alerts")
    v = L.parse_form(text)
    new = {"topic": v.get("topic", "").strip(), "enabled": v.get("enabled", "on") == "on",
           "min_priority": v.get("min_priority", "min"), "label": v.get("label", "").strip()}
    err = ("That topic is already in the list" if new["topic"] in {x["topic"] for x in topics} - {old}
           else N.valid_topic(new["topic"]))
    if err:
        return L.form(key, title, topic_fields(new), error=err)

    def upd(c: dict) -> None:
        c["topics"] = [new if x["topic"] == old else x for x in c["topics"]] if old else c["topics"] + [new]
    return ntfy_apply(lambda: N.update(upd), f"{new['topic']} saved")


def ntfy_server_act(text) -> dict:
    st = N.status()
    cur, cur_user = st["auth"], N.auth_user()

    def fields(v: dict) -> list:
        return [{"name": "host", "label": "SERVER URL", "text": v.get("host", "")},
                {"name": "mode", "label": "AUTHENTICATION", "text": v.get("mode", cur),
                 "choices": [["Access token", "token"], ["User + password", "user"], ["None (public topics)", "none"]]},
                {"name": "token", "label": "ACCESS TOKEN" + (" (EMPTY = KEEP THE CURRENT ONE)" if cur == "token" else ""),
                 "text": "", "secret": True},
                {"name": "user", "label": "USER", "text": v.get("user", cur_user)},
                {"name": "password", "label": "PASSWORD" + (" (EMPTY = KEEP THE CURRENT ONE)" if cur == "user" else ""),
                 "text": "", "secret": True}]
    hint = "Secrets stay only in ~/.config/ntfy/client.yml (600)"
    if text is None:
        return L.form("ntfy:server", "ntfy server", fields({"host": st["host"]}), hint=hint)
    v = L.parse_form(text)
    host, mode = v.get("host", "").strip().rstrip("/"), v.get("mode", cur)
    err = N.valid_host(host) or ("Paste the access token" if mode == "token" and cur != "token" and not v.get("token")
                                 else "The user is missing" if mode == "user" and not v.get("user", "").strip() else "")
    if err:
        return L.form("ntfy:server", "ntfy server", fields(v), error=err, hint=hint)

    def fn() -> None:
        N.update(lambda c: c.update(host=host))
        if mode != cur or v.get("token") or v.get("password") or v.get("user", "").strip() != cur_user:
            N.set_auth(mode, token=v.get("token", "").strip(), user=v.get("user", "").strip(),
                       password=v.get("password", ""))
    STATE["health_at"] = 0.0
    return ntfy_apply(fn, "ntfy server saved")


def ntfy_act(op: str, arg: str, key: str, text) -> dict:
    if op == "ntfy" and arg == "server":
        return ntfy_server_act(text)
    if op == "ntfy" and arg == "preview":
        if text is None:
            return L.form(key, "Preview a priority", [{"name": "p", "label": "PRIORITY", "text": "5",
                                                      "choices": [[p, str(i)] for i, p in enumerate(N.PRIORITIES, 1)]}])
        N.preview(int(L.parse_form(text).get("p", "3")))
        return L.ok()
    if op == "ntfy" and arg == "log":
        return L.text_view("ntfy client log", N.log())
    if op == "ntadd":
        return ntfy_topic_act(key, "", text)
    if op in ("ntedit", "nt"):
        return ntfy_topic_act(f"ntedit:{arg}", arg, text)
    if op == "ntrecent":
        msgs, err = N.recent(arg)
        return L.text_view(f"{arg} · last 24 h", N.format_recent(arg, msgs, err))
    if op == "ntflip":
        def upd(c: dict) -> None:
            for x in c["topics"]:
                if x["topic"] == arg:
                    x["enabled"] = not x["enabled"]
        return ntfy_apply(lambda: N.update(upd), f"{arg} switched")
    if op == "ntdel":
        if not L.yes(text):
            return L.confirm(key, "Delete topic", f"Stop following {arg} and remove it?", ok_label="Delete")
        return ntfy_apply(lambda: N.update(lambda c: c.update(topics=[x for x in c["topics"] if x["topic"] != arg])),
                          f"{arg} removed")
    return L.ok()


def dnd_cmd(*args, msg="") -> dict:
    L.run(["bash", DND, *args])
    return L.ok(msg)


def set_value(key: str, value):
    if key == "dnd":
        return dnd_cmd("--on" if value else "--off", msg="Do Not Disturb on" if value else "Do Not Disturb off")
    if key == "focus":
        L.run(["bash", FOCUS, "toggle"])
        return L.ok("Focus mode on" if value else "Focus mode off")
    if key.startswith("app:"):
        return dnd_cmd("--app-toggle", key[4:])
    if key == "ntfy:svc":
        good, err = N.set_service(bool(value))
        STATE["health_at"] = 0.0
        return L.ok("ntfy client started" if value else "ntfy client stopped") if good else L.fail(err)
    if key == "ntfy:urgency" and value in N.URGENCY_MODES:
        return ntfy_apply(lambda: N.update(lambda c: c.update(urgency=value)),
                          f"Priority → urgency: {N.URGENCY_MODES[value]}")
    return L.fail("Unknown setting")


def act(key: str, text=None):
    op, _, arg = key.partition(":")
    if op in ("ntfy", "nt", "ntadd", "ntedit", "ntrecent", "ntflip", "ntdel"):
        return ntfy_act(op, arg, key, text)
    if op == "n":
        n = next((n for n in STATE["items"] if str(n["id"]) == arg), None)
        return L.text_view(n["appname"] or "Notification", f"{n['summary']}\n\n{n['body']}".strip()) if n else L.ok()
    if op == "clear":
        if not L.yes(text):
            return L.confirm("clear", "Clear history", "Delete every notification in the history?", ok_label="Clear")
        L.run(["dunstctl", "history-clear"])
        return L.ok("History cleared")
    if op == "t":
        if arg in ("3600", "7200"):
            return dnd_cmd("--timer", arg, msg=f"Do Not Disturb for {int(arg) // 3600} h")
        if arg == "morning":
            now = datetime.now()
            target = now.replace(hour=8, minute=0, second=0, microsecond=0)
            if target <= now:
                target += timedelta(days=1)
            return dnd_cmd("--timer", str(int((target - now).total_seconds())), msg="Do Not Disturb until 08:00")
        fields = lambda v: [{"name": "hours", "label": "HOURS", "text": v}]  # noqa: E731
        if text is None:
            return L.form(key, "Do Not Disturb for…", fields(""), hint="e.g. 3 or 1.5")
        h = L.parse_form(text).get("hours", "").strip()
        try:
            err = "" if float(h) > 0 else "Must be greater than 0"
        except ValueError:
            err = "Hours must be a number (e.g. 3 or 1.5)"
        if err:
            return L.form(key, "Do Not Disturb for…", fields(h), error=err)
        return dnd_cmd("--timer", str(int(float(h) * 3600)), msg=f"Do Not Disturb for {h} h")
    if op == "add":
        silenced = {a["app"] for a in dnd_state().get("apps", [])}
        seen = sorted({n["appname"] for n in STATE["items"] if n["appname"] and n["appname"] not in silenced})
        fields = lambda pick, name: [{"name": "pick", "label": "APP FROM THE HISTORY", "text": pick,  # noqa: E731
                                      "choices": [["Type a name below", "-"]] + [[a, a] for a in seen]},
                                     {"name": "name", "label": "OR TYPE ITS NAME", "text": name}]
        if text is None:
            return L.form("add", "Silence an app", fields(seen[0] if seen else "-", ""), hint="e.g. Discord")
        v = L.parse_form(text)
        app = v.get("name", "").strip() if v.get("pick", "-") == "-" else v["pick"]
        if not app:
            return L.form("add", "Silence an app", fields("-", ""), error="The name is missing")
        return dnd_cmd("--app-add", app, msg=f"{app} silenced")
    return L.ok()
