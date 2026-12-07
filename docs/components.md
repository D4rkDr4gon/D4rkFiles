# Componentes

Qué hace cada pieza y dónde está su config. Todo vive en `config/<app>/` y se enlaza a
`~/.config/<app>` (ver [`manifest/links.tsv`](../manifest/links.tsv)).

## Hyprland

`config/hypr/`

- `hyprland.lua` — configuración base (Hyprland >= 0.57 solo lee Lua): monitores autodetectados,
  gestos de touchpad, reglas de ventana, atajos. No tiene valores de máquina.
- `env.lua` *(generado)* — terminal, navegador, gestor de archivos, editor, teclado, y
  `WLR_NO_HARDWARE_CURSORS` si se detecta NVIDIA o una VM.
- `theme.lua` *(generado)* — borde (color sólido o gradiente, grosor), gaps, `rounding`, opacidad inactiva,
  dim, blur (incluido el ajuste fino), sombra, preset de animaciones (`config/hypr/animations/<preset>.lua`)
  y opacidad por app. `hyprland.lua` lo carga después de su `hl.config`, que por eso no define esas claves.
- `lib/user_conf.lua` — lee tus overrides (`*.conf` con un subconjunto de hyprlang, y `*.lua`); ver
  [customization.md](customization.md#hyprland-monitores-y-atajos-propios).
- `config/hypr/scripts/hypr-dispatch` — `hyprctl dispatch` con la sintaxis de siempre (`workspace 3`,
  `movetoworkspacesilent 2,address:0x…`, `exec [workspace 2 silent] cmd`…) traducida a Lua. Los scripts
  lo llaman por ruta absoluta (`$HOME/.config/hypr/scripts/hypr-dispatch`): lo que lanza Hyprland
  (atajos, waybar, hypridle) hereda su PATH, que no tiene `~/.local/bin`.
- `hypridle.conf`, `hyprsunset.conf` *(generados por Settings → Power / Displays, en `.gitignore`)*.
- `~/.config/dotfiles/hypr/*.conf` y `*.lua` — **tus** overrides, cargados al final.
- `config/hypr/scripts/start-hyprland.sh` — wrapper de arranque (limpia `DISPLAY`, activa la sesión de
  logind, guarda logs en `~/.local/state/hyprland/`). Lo usa la sesión "Hyprland (dotfiles)".
- `config/hypr/scripts/start-hyprpaper.sh` — arranca hyprpaper con el wallpaper del tema activo.
- `config/hypr/scripts/move-and-focus-workspace.sh`, `move-window-to-workspace.sh` — `Super+N` trae el
  workspace N al monitor actual (no salta al otro monitor).
- `config/hypr/scripts/workspace-cycle.sh` — `Ctrl+Tab` / rueda sobre waybar: siguiente/anterior dando la
  vuelta en los workspaces habilitados (`# count: N` de `~/.config/dotfiles/hypr/workspaces.conf`, 9 si no está).
- `config/hypr/scripts/hypr-workspaces.py` — indicador de waybar; muestra los N habilitados.

Autostart: waybar, dunst, swayosd, historial de portapapeles (cliphist), hyprpaper, hyprshell,
la unidad `hyprland-session-init`, los widgets de escritorio y (si están instalados) fprint-osd y KDE Connect.

## waybar

- **waybar** (`config/waybar/`): logo → Settings ([settings.md](settings.md)), workspaces, reloj, brillo,
  **Agentes IA**, audio (cliamp), **No molestar**, red (impala), **VPN**, bluetooth (bluetui), batería. Los paneles se abren como
  **popups flotantes** con `config/waybar/scripts/float-tui-launch.sh` (abre / enfoca / cierra).
  `config.jsonc` no lleva batería ni interfaz fijas: waybar autodetecta.
  - **Agentes IA** (`custom/claude-agents`): uso de tu suscripción de Claude Code (ventanas de 5 h y 7 días) y el
    contexto de cada sesión abierta de Claude Code y opencode. Click abre el panel. El uso de Claude lo escribe la
    statusline (`config/claude/statusline-command.sh`, que muestra `[modelo] - [esfuerzo] | ctx | 5h | 7d | carpeta`
    y que el instalador enlaza y activa en
    `~/.claude/settings.json` solo si no tenés una); el de opencode se lee directo de su storage.
  - **No molestar** (`custom/dnd`, al lado del audio): `󰂛` activado (color `@alert`), `󰂚` desactivado.
    Click hace toggle (`scripts/dnd.sh --toggle`), click derecho abre Settings → Notifications. Lee la regla `dnd_global` de dunst
    (`config/waybar/scripts/dnd-status.sh`) y se refresca al instante con `pkill -RTMIN+9 waybar`.
  - **VPN** (`custom/vpn`): estado de tus perfiles de NetworkManager (y de Tailscale si está conectado); click abre `tools/vpn_tui.py`. **Viene vacío**:
    no trae ningún perfil ni proveedor (ver [customization.md](customization.md#vpn)). Sin perfiles muestra "Sin
    perfiles VPN configurados".

Scripts de `config/waybar/scripts/`:

| Script | Qué hace |
|---|---|
| `float-tui-launch.sh <clase> <título> <cols> <filas> <cmd…>` | Popup flotante anclado arriba a la derecha (abre / enfoca / cierra) |
| `center-tui-launch.sh <clase> <título> <cmd…>` | Ventana centrada tipo diálogo (Settings, lanzador, portapapeles, gastos, Spotify) |
| `settings-launch.sh`, `launcher-launch.sh [modo]`, `clipboard-launch.sh`, `expenses-launch.sh`, `spotify-launch.sh` | Abren su TUI centrada |
| `claude-agents-launch.sh`, `modes-launch.sh`, `shortcuts-launch.sh`, `proton-backup-launch.sh`, `hyprmon-launch.sh` | Abren su TUI como popup |
| `claude-agents-status.py` | Módulo `custom/claude-agents`: uso de los proveedores activos en `~/.config/dotfiles/agents.conf` |
| `opencode-context.sh` | Contexto usado por cada opencode abierto (lee su base SQLite, solo lectura) |
| `dnd-status.sh` | Módulo `custom/dnd` |
| `vpn-status.sh` | Módulo `custom/vpn`: delega en `tools/vpn_tui.py --waybar-status` (sin Textual) |
| `workspaces.py` | Módulo `custom/workspaces`: delega en `config/hypr/scripts/hypr-workspaces.py` |
| `workspace-switch.sh next\|prev` | Rueda sobre los workspaces: da la vuelta dentro de los habilitados |
| `battery-info.sh` | Clic en la batería: notificación con el estado (autodetecta la batería) |

## Lanzador

`tools/launcher_tui.py`: una sola TUI con la estética de las demás (buscador arriba, lista abajo), que abre
`config/waybar/scripts/launcher-launch.sh <modo>` en una kitty centrada (una clase por modo, con su tamaño en la
tabla `dialogs` de `config/hypr/hyprland.lua`).

| Modo | Atajo | Qué hace |
|---|---|---|
| `apps` | `Super+Space` | Apps de los `.desktop` (favoritas `★` y más usadas arriba) + según lo escrito: resultado de una cuenta en vivo (`enter` copia; en el modo GUI la hace `config/quickshell/calc.js`, misma gramática que la TUI y sin `eval`), comando de `$PATH` con argumentos y búsqueda web con `BROWSER` en el workspace 5 |
| `emoji` | `Super+E` | ~840 emojis por nombre en inglés; `enter` copia |
| `power` | `Super+L` | Lock, Suspend, Log out, Reboot, Power off (los tres últimos piden confirmación) |
| `workspaces` | clic en los workspaces de waybar | 1..N con sus ventanas; `enter` va |
| `dmenu` | `scripts/dmenu.sh` | Menú genérico para scripts: opciones por stdin, la elegida por stdout (`-p`, `--placeholder`, `--no-custom`, `--index`) |

Escribir filtra, `↑↓` mueven, `enter` elige, `esc` cierra. `tab` pasa a la lista: ahí `f` marca/desmarca la app
como favorita (desde el buscador, `ctrl+f`). Favoritas en `~/.config/dotfiles/launcher-favorites.txt` (una por
línea, el `Name` del `.desktop`); el uso de cada app, para ordenar, en
`~/.local/state/dotfiles/launcher-history.json`. La cuenta se evalúa con `ast` (sin `eval`): números, operadores
y funciones de `math`. Abre en frío (~0.7 s: Textual + kitty), como las demás TUIs.

No molestar es `scripts/dnd.sh` (backend: `--status`/`--on`/`--off`/`--timer`/`--app-toggle`/`--app-add`/
`--toggle`; sin argumentos abre Settings → Notifications, que tiene el menú).

Settings y el historial del portapapeles (`Mod+V`) también son TUIs
(`tools/settings/settings_tui.py`, `tools/clipboard_tui.py`), ver [settings.md](settings.md).

## Notificaciones y OSDs

- **dunst** — `dunstrc` es generado. No molestar escribe `dunstrc.d/50-dnd.conf` (ignorado por
  git) y guarda su estado en `~/.local/state/dotfiles/`.
  **Click del medio** en una notificación (solo Hyprland) enfoca la ventana de la app que la mandó, cambiando de
  workspace: dunst invoca la acción (`mouse_middle_click = do_action, close_current`) y
  `scripts/wayland/notif-jump.py` escucha la señal `ActionInvoked` con `dbus-monitor`. Busca la ventana por el PID
  de la conexión D-Bus que mandó la notificación (distingue webapps de FirefoxPWA, que notifican como `Firefox`) y,
  si no, por nombre de app con el log de `config/dunst/scripts/notif-record.sh` (regla `[notif_jump_record]`).
  Solo sirve con notificaciones que traen acción (navegadores, Discord, Telegram...); un `notify-send` pelado solo se cierra.
  Los mensajes de **ntfy** (opcional, [ntfy.md](ntfy.md)) llegan con `appname = ntfy`, categoría `ntfy.<prioridad>` y
  urgencia según la prioridad (`scripts/ntfy-notify.sh`): las alertas salen como `critical`.
- **swayosd** — OSD de volumen y brillo (Wayland). No relee su CSS en caliente: el motor de
  temas reinicia el servidor. El OSD de Caps/Num lock es opcional: lo da `swayosd-libinput-backend` (servicio de
  sistema), que se prende desde Settings → Input → *Caps/Num lock OSD* (pide `sudo`).
- **fprint-osd** — OSD de huella para `sudo`/lock vía `fprintd`. Solo arranca si `fprintd` está instalado.
- **Widgets de escritorio** (`config/desktop-widgets/`, solo Hyprland) — cuando el workspace activo de un
  monitor no tiene ventanas aparecen: reloj y fecha, lo que suena (MPRIS con `playerctl`, portada y botones, con
  el logo y nombre de la app real: webapp de firefoxpwa, Spotify aunque se publique como chromium, o el sitio
  de la pestaña —YouTube, SoundCloud…—),
  clima ([Open-Meteo](https://open-meteo.com), sin API key, cache de 30 min), sistema (CPU, RAM, disco,
  batería), uso de los agentes IA (lo que escribe la statusline de Claude Code y
  `config/waybar/scripts/opencode-context.sh`, según `~/.config/dotfiles/agents.conf`), estado (updates
  pendientes del cache de Settings → Update —no sale a la red—, VPNs conectadas, pendientes) y una lista de
  pendientes (escribir + Enter, click tacha, click derecho borra). Opcionales, apagados por defecto:
  **Agenda** (próximos días desde `.ics` —URLs o archivos en `agenda_ics`, cache de 30 min— o desde los
  calendarios del plugin Full Calendar de un vault de Obsidian, con `agenda_source=obsidian`; parser propio sin
  dependencias en `config/desktop-widgets/agenda.py`: RRULE, zonas horarias —también las de Windows de Outlook—,
  excepciones), **Pomodoro** (foco/pausas con notificación, opcionalmente No molestar de dunst durante el foco),
  **Phone** (KDE Connect por D-Bus: batería, señal, notificaciones del teléfono, botón para hacerlo sonar) y
  **Network** (SSID y señal, IP, gráfico de tráfico; IP pública opcional vía api.ipify.org) y **Money**
  (balance general del [gestor de gastos](customization.md#gestor-de-gastos): patrimonio, mes, presupuesto y
  tarjetas, leyendo su base en solo lectura; botón para abrir la TUI).
  - `desktop-widgets.py`: daemon GTK3 + `gtk-layer-shell`, una capa `BOTTOM` por monitor (namespace
    `desktop-widgets`, con `blur on`/`ignore_alpha` por `layerrule`). Escucha el socket2 de Hyprland y consulta
    `j/monitors`/`j/workspaces` por el socket (sin lanzar `hyprctl`); muestra la capa del monitor cuyo
    workspace activo tiene 0 ventanas y no tiene un especial abierto. Oculto no hace polling. La capa cubre el
    monitor menos waybar, pero solo las tarjetas reciben clicks (región de input). El teclado lo toma solo al
    hacer click en el campo del todo y lo suelta al irse el foco a una ventana u otro monitor, o con `Esc`.
  - **Ubicación por widget**: cada uno va en una de 9 zonas (`top-left`, `top`, `top-right`, `left`,
    `center`, `right`, `bottom-left`, `bottom`, `bottom-right`); los que comparten zona se apilan según
    `order`. En las zonas del centro van en filas de a 3; en costados y esquinas, en columna (partida en dos si
    no entra en el alto). Presets: dashboard, columna izquierda/derecha y repartido en las esquinas.
  - `dwlib.py`: lógica sin GTK. Config en `~/.config/dotfiles/desktop-widgets.conf` (la escribe Settings →
    Desktop widgets; sin ese archivo: todo prendido al centro y el clima sin ciudad), todo y caches en
    `~/.local/state/dotfiles/desktop-widgets/`. Para probar: `DESKTOP_WIDGETS_CONF` / `DESKTOP_WIDGETS_STATE`.
  - Estilo: `config/desktop-widgets/style.css.tpl` (rampa `chip_*`, `radius`, `font_mono`). Mismo aspecto
    que las TUIs: cada tarjeta es un `Panel` de `tools/dtui.py` — fondo `background`, borde redondeado de
    1 px en `dw_border` (`foreground` al 22 % sobre `background`, derivado en el CSS con `mix()`) y el
    título sin ícono cortando la línea de arriba; con el mouse encima, borde y título en `primary`. El borde
    lo dibuja `Card` con cairo (un `GtkFrame` no corta la línea detrás del título). Todo en `font_mono`;
    barras de texto (`TextBar`): `▓░` con color por nivel para medidores (como `meter10`), `█░` en
    `primary` para avance (música, pomodoro). Filas del todo y la agenda con hover en `chip_battery`, el
    campo del todo como un `Input` (`chip_battery`, `chip_wlan` con foco). Config, estilo y todo se releen
    en caliente; si se toca el `.py`, reiniciar el daemon.

## Pantalla de bloqueo y login

  El **modo Focus** (`Super+Shift+D`, `scripts/focus-mode.sh`) prende No Molestar y oculta música, clima, teléfono y dinero.
- **gtklock** (`config/gtklock/`) — bloqueo de pantalla (`scripts/lock-screen.sh`). Muestra el
  banner del proyecto con tu nombre y título.
- **SDDM** (`system/sddm/dotfiles-ascii/`) — tema de login (fondo negro + el mismo banner). Se instala
  con `scripts/setup-sddm-theme.sh`; el PAM con huella es **opcional**
  (`--with-fingerprint-pam`, requiere `fprintd`).

## Terminal y shell

- **kitty** (`config/kitty/`) — `colors.conf` (colores, paleta ANSI y fuente) es generado.
- **herdr** — multiplexor de terminal; `config.toml` es generado (sección `[theme.custom]`
  y colores de las filas de cuota). La etapa `herdr` del instalador agrega los plugins
  herdr-pet (mascota neon), herdr-plugin-manager y herdr-agent-usage (cuota de Claude y
  opencode en el sidebar; envuelve la statusline de Claude sin reemplazarla).
- **zsh** (`home/zsh/`) — `zshrc` carga `modules/*.zsh` en orden:

| Módulo | Contenido |
|---|---|
| `00-env` | `user.conf`, PATH, colores del tema, variables de Ollama |
| `10-history` | Historial compartido (100k, ignora duplicados y comandos que empiezan con espacio) |
| `20-keybindings` | Home/End, Ctrl+flechas, Supr… |
| `40-aliases` | `theme`, `dotfiles-*`, `ls`→`lsd`, `cat`→`bat`, navegación, VPN (si `VPN_PROFILE`), VNC |
| `50-tools` | `hex-encode/decode`, `rot13`, funciones de Ollama (si está instalado) |
| `60-banner` | El banner del proyecto con tu nombre (desactivable con `DOTFILES_NO_BANNER=1`) |
| `70-prompt` | powerlevel10k (`~/.p10k.zsh` tiene prioridad sobre `home/zsh/p10k.zsh`) |
| `90-plugins` | zsh-autosuggestions y zsh-syntax-highlighting |

## Editores

- **Neovim** (`config/nvim/`) — LazyVim con el mismo banner en el dashboard; `lua/config/colors.lua` es generado.
- **Sublime Text** (`config/sublime-text/`) — solo `Preferences`, esquema de color (generado) y
  la lista de Package Control; la etapa `sublime` del instalador baja Package Control y al abrir Sublime se descargan solos los paquetes.
- **opencode** (`config/opencode/opencode.jsonc`, generado) — colores de agentes y tema; sin
  MCPs ni credenciales (agregá los tuyos con `{env:VAR}`).

## Otras apps tematizadas

Firefox (`userChrome.css`/`userContent.css` en el perfil activo; `--restart-firefox`), HyprFM,
cliamp, lazygit, lazydocker, impala, hyprshell, GTK 3 (`config/gtk-3.0/`: `gtk.css` + `settings.ini`, generados de
sus `.tpl`), Thunar. `config/fastfetch/config.jsonc` es la config de fastfetch (no se tematiza).
bluetui no tiene tema propio: usa la paleta ANSI de kitty.

## Skill de IA

`skills/d4rkfiles/` — skill para Claude Code y opencode; ver [ai-skill.md](ai-skill.md).

## Herramientas y servicios

- **`tools/shortcuts_tui.py`** — cheatsheet (`Super+K`) con los atajos de Hyprland, kitty,
  herdr y los defaults de LazyVim; permite reasignar combinaciones. Panel **Buscar**
  (`/`), **Apps** con la cantidad de atajos y la tabla de la app elegida (`tab` cambia).
  La columna Combo muestra todos con **una sola forma** (`normalize_combo()`): modificadores capitalizados en orden
  fijo `Super+Ctrl+Alt+Shift` (`SUPER SHIFT, F` → `Super+Shift+F`), teclas con nombres comunes (`Return`/`<CR>` →
  `Enter`, `escape` → `Esc`, flechas `←→↑↓`, `mouse:272` → `LMB`) y secuencias con ` › ` (el `prefix` de herdr se
  expande: `Ctrl+Space › Alt+G`; en LazyVim `<leader>` = `Space` y la mayúscula es otra tecla: `Space › G › Shift+G`).
  Lo que no entiende (gestos, `XF86…`) queda igual. La búsqueda acepta las dos formas y al editar se escribe en el
  formato nativo de la app (el formulario muestra `Shown as:`).
- **wayvnc** — usar una tablet como monitor secundario: `scripts/wayland/wayvnc-toggle.sh`
  (`init`, `on`, `off`, `status`; aliases `vnc-on`/`vnc-off`).
- **Unidades systemd de usuario** (`system/systemd-user/`): `battery-watch.{service,timer}`
  (notifica batería baja cada 2 min), `wayvnc.service` (manual), y `hyprland-session-init.service`.
- **hyprpolkitagent** — agente de polkit (diálogo de contraseña o huella para `pkexec` y las apps que
  piden permisos). Se tematiza con `config/hypr/hyprtoolkit.conf` (generado desde su `.tpl`).
- **Sesión de Hyprland** — `config/hypr/scripts/hypr-session.py daemon` (exec-once) guarda cada 2 min
  las ventanas abiertas (solo si cambiaron) en `~/.local/state/hypr-session/` y, si se activa,
  las reabre al iniciar sesión. Config en `~/.config/dotfiles/session.conf` (`autosave`,
  `interval`, `restore_on_login`, `skip` = clases que no se guardan). Settings → Workspaces → Session.
- **USBGuard y bloqueo por proximidad** — `scripts/usbguard-notify.py` y `scripts/phone-proximity.py`
  (exec-once): ver [settings.md](settings.md) (USB guard y Phone).
