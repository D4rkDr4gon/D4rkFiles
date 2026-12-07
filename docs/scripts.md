# Scripts

| Script | Para qué |
|---|---|
| `install.sh` | Instalador (ver [installation.md](installation.md)) |
| `scripts/theme-switch.sh` (`theme`) | Aplica un tema ([themes.md](themes.md)) |
| `scripts/gen-assets.sh` | Genera wallpapers y previews desde los temas |
| `scripts/logo.sh` (alias `logo`) | Muestra el dragón y el banner del proyecto en la terminal |
| `scripts/dotfiles-doctor.sh` | Diagnóstico de solo lectura |
| `scripts/dotfiles-update.sh` | Actualización del sistema con snapshot y rollback |
| `scripts/lock-screen.sh` | Bloqueo (gtklock) |
| `scripts/screenshot.sh` | Captura de región; guarda en `~/Pictures/Screenshots` y copia |
| `scripts/cliphist.sh` | Wrapper único de cliphist (la base vive en `$XDG_RUNTIME_DIR`, no toca el disco) |
| `scripts/battery-watch.sh` | Notificaciones de batería (15/10/5 %) |
| `scripts/barupdate.sh` | Reinicia waybar |
| `scripts/welcome.sh` | Notificación de bienvenida con tu nombre |
| `scripts/install-netguard.sh` | Instala [netguard](netguard.md) (opcional) en su versión fijada: `git` + `makepkg`; `--setup` lo configura |
| `scripts/proton-backup.sh` | Backup incremental en Proton Drive: Settings → Backup ([customization.md](customization.md#backup-en-proton-drive)) |
| `scripts/restic-backup.sh` | Backup con restic a tu propio repositorio: Settings → Backup → Restic ([restic-backup.md](restic-backup.md)) |
| `scripts/install-lab-ip-guard.sh` | Instala el dispatcher de NetworkManager `system/networkmanager/lab-ip-guard` (evita que un DHCP ajeno te dé una IP de tu red propia; [netguard.md](netguard.md#ip-fuera-del-rango-de-tu-red-propia-lab-ip-guard)) |
| `scripts/webapps.sh` | Webapps con firefoxpwa ([customization.md](customization.md#webapps)) |
| `scripts/mode-switch.sh` | Aplica un modo de escritorio; sin argumentos, menú con `scripts/dmenu.sh` ([customization.md](customization.md#modos-de-escritorio)) |
| `scripts/dmenu.sh` | Menú genérico para scripts: opciones por stdin, la elegida por stdout, en la TUI del lanzador (`-p`, `--placeholder`, `--no-custom`, `--index`) |
| `scripts/dnd.sh` | No molestar de dunst (drop-in `dunstrc.d/50-dnd.conf`); sin argumentos abre Settings → Notifications |
| `scripts/ntfy-notify.sh` | Comando del cliente de ntfy por cada mensaje: `notify-send -a ntfy` con urgencia según la prioridad ([ntfy.md](ntfy.md)) |
| `scripts/ui-mode.sh` | Imprime el modo de sesión (`tui`/`gui`) ([gui.md](gui.md)) |
| `scripts/gui-dispatch.sh` | Abre una herramienta en la GUI de Quickshell si el modo es gui y tiene GUI; si no, sigue la TUI ([gui.md](gui.md)) |
| `scripts/setup-sddm-theme.sh` | Instala el tema de login de SDDM |
| `scripts/wayland/wayvnc-toggle.sh` | Monitor virtual por VNC |
| `scripts/bluetooth-status.sh` | Ícono de estado de bluetooth (waybar) |
| `scripts/usbguard-notify.py` | Notificación cuando USBGuard bloquea un USB, con botones para permitirlo (exec-once; sale solo si no hay usbguard) ([settings.md](settings.md)) |
| `scripts/phone-proximity.py` | Bloquea la sesión cuando el teléfono (KDE Connect) queda fuera de alcance; off por defecto, Settings → Phone |
| `config/hypr/scripts/hypr-session.py` | Guarda las ventanas abiertas y las reabre cada una en su workspace (`save`, `restore`, `status`, `daemon`); Settings → Workspaces → Session |
| `scripts/wayland/notif-jump.py` | Click del medio en una notificación → enfoca la app que la mandó ([components.md](components.md#notificaciones-y-osds)) |
| `scripts/check-docs.sh` | Verifica que la documentación no tenga enlaces ni rutas rotas (lo corre el CI) |
| `scripts/build-wiki.sh` | Genera la [wiki](https://github.com/D4rkDr4gon/D4rkFiles/wiki) a partir de `docs/` |
| `tools/gui/` | Modo GUI: `bridge.py` (backend de Quickshell), `sections/` (una página por sección), `rootd.py`/`rootshim.py` (root sin terminal), `uimode.py`, `registry.conf` ([gui.md](gui.md)) |
| `tools/dtui.py` | Base común de las TUIs: paneles, tablas, atajos y popups con el estilo del tema ([design-system.md](design-system.md#tuis)) |
| `tools/shortcuts_tui.py` | Cheatsheet de atajos (`Super+K`) |
| `tools/vpn_tui.py` | Panel de VPN de waybar ([customization.md](customization.md#vpn)) |
| `tools/settings/settings_tui.py` | Settings (`Super+Shift+Space`, logo de la barra), con sus secciones en `tools/settings/sections/` ([settings.md](settings.md)) |
| `tools/modes_tui.py` | Gestor de modos: Settings → Modes ([customization.md](customization.md#modos-de-escritorio)) |
| `tools/webapps_tui.py` | Gestor de webapps: Settings → Webapps ([customization.md](customization.md#webapps)) |
| `tools/backup_tui.py` | Consola de Backup con pestañas (Proton Drive y Restic): Settings → Backup ([customization.md](customization.md#backup-en-proton-drive), [restic-backup.md](restic-backup.md)) |
| `tools/ntfy_conf.py` | Backend del panel ntfy de Settings → Notifications (TUI y GUI): genera `~/.config/ntfy/client.yml` desde `~/.config/dotfiles/ntfy.json` ([ntfy.md](ntfy.md)) |
| `tools/restic_pane.py`, `tools/restic_lib.py` | Pestaña Restic de la consola de Backup y su lógica compartida con la GUI ([restic-backup.md](restic-backup.md)) |
| `tools/clipboard_tui.py` | Historial del portapapeles (`Super+V`) con búsqueda y preview de imágenes |
| `tools/expenses_tui.py` | Gestor de gastos (`Super+G`) y la sección Settings → Finances; base en `tools/expenses_db.py`, cotizaciones en `tools/expenses_rates.py`, import de Money Manager en `tools/expenses_import.py` ([customization.md](customization.md#gestor-de-gastos)) |
| `tools/spotify_tui.py` | Reproductor de Spotify (`Super+Y`) y la sección Settings → Spotify; backend sin Textual en `tools/spotify_api.py` (`--autostart` lo corre el exec-once de Hyprland) ([customization.md](customization.md#spotify)) |
| `tools/agents_tui.py` | Panel "AI Agents" de waybar y de Settings; proveedores visibles en `~/.config/dotfiles/agents.conf` ([components.md](components.md)) |
| `tools/agent_tools.py` | Backend sin Textual de MCPs y LSPs de Claude Code y opencode: listar, prender/apagar con el mecanismo de cada uno, agregar y sacar MCPs, salud a mano. CLI: `mcp`, `lsp`, `health` ([customization.md](customization.md#skills-y-agentes-de-ia)) |
| `tools/agent_skills.py` | Backend sin Textual de skills y agentes: lee `skills.conf`, enlaza la selección en `~/.claude/skills`, `~/.claude/agents` y `~/.config/opencode/agents`. CLI: `dir`, `list`, `agents`, `status`, `apply` ([customization.md](customization.md#skills-y-agentes-de-ia)) |
| `tools/provider_sources.py` | Detecta skills, agentes y plugins propios de cada proveedor activo (Claude Code, opencode, Codex) y los apaga con el mecanismo de cada uno. CLI: `list`, `sources`, `refresh-builtin` |
| `scripts/wallpaper-set.sh` | Aplica un wallpaper sin cambiar de tema (Settings → Backgrounds) |

## dotfiles-doctor

```bash
scripts/dotfiles-doctor.sh [links packages services configs repo] [-v] [--strict]
```

- **links** — cada enlace de `manifest/links.tsv` existe y apunta al repo; detecta enlaces colgantes.
- **packages** — los paquetes de `install/packages/` (solo de las sesiones instaladas) están instalados y existen en los repos.
- **services** — unidades esperadas habilitadas y unidades fallidas.
- **configs** — sintaxis de shell/Python/JSON/TOML, temas válidos, plantillas renderizadas, `hyprctl configerrors`.
- **repo** — secretos por nombre y contenido, rutas absolutas de usuario, archivos versionados pero ignorados.

Código de salida: 0 todo bien · 1 errores (o avisos con `--strict`) · 2 uso incorrecto.

## dotfiles-update

```bash
dotfiles-update [all|check|snapshot|rollback|pacman|aur|clean|orphans|audit|firmware] [--no-snapshot] [--no-aur] [--no-clean]
```

`all` crea un snapshot de **Timeshift** (debe estar configurado), corre `pacman -Syu` y
`yay -Sua`, limpia cachés y avisa de `.pacnew` y de reinicio por kernel nuevo (`linux`,
`-lts`, `-zen`, `-hardened`). El modo puede ir en cualquier posición. Rollback:
`sudo timeshift --restore`.

- `audit` — paquetes con CVEs conocidos (`arch-audit`, consulta security.archlinux.org): los que
  se arreglan actualizando y los que todavía no tienen parche. `check` y `all` muestran un resumen.
- `firmware` — `sudo fwupdmgr refresh`, lista lo nuevo (`fwupdmgr get-updates`) y pregunta antes
  de instalar. Leer el estado no necesita root; bajar metadata e instalar sí (no hay agente de polkit).

Settings → Update corre estos modos en la misma ventana y muestra el resumen de cada uno.
