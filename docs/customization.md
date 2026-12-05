# Personalización

Todo lo que es tuyo vive **fuera del repo**, en `~/.config/dotfiles/`. Así podés
actualizar el repo con `git pull` sin conflictos.

## `user.conf`

`~/.config/dotfiles/user.conf` (`KEY=VALUE`; plantilla en [`user.conf.example`](../user.conf.example)).
Lo leen los scripts, zsh y Hyprland. Todo es opcional: lo que falta se autodetecta.

| Clave | Para qué | Por defecto |
|---|---|---|
| `USER_DISPLAY_NAME` | Nombre en el banner de zsh, la pantalla de bloqueo, SDDM, la bienvenida y Settings | Tu nombre (GECOS) o login |
| `USER_TITLE` | Título/alias junto al nombre | vacío |
| `BANNER_ART_FILE` | Arte del banner (por defecto el DARKDRAGON del proyecto, `assets/banner-art.txt`); `none` = solo tu nombre | — |
| `TERMINAL`, `BROWSER`, `FILE_MANAGER`, `EDITOR_GUI` | Apps de los atajos | kitty, firefox, thunar, subl |
| `KB_LAYOUT`, `KB_VARIANT` | Teclado de Hyprland | `localectl` → `vconsole.conf` → `us` |
| `DISPLAY_MANAGER` | Login manager a habilitar | `sddm` |
| `DEFAULT_THEME` | Tema del instalador | `red-dark` |
| `EXTRA_WALLPAPER_DIRS` | Carpetas extra de wallpapers (separadas por `:`) | — |
| `EXTRA_REPO_DIRS` | Carpetas extra donde Settings → Repositories busca clones de git (separadas por `:`; `~` siempre) | — |
| `VPN_PROFILE` | Conexión de NetworkManager para los alias `vpnup`/`vpndown` | — |
| `VNC_RES`, `VNC_POS`, `VNC_PORT` | Monitor virtual de `wayvnc-toggle` (resolución, posición, puerto) | `1920x1080`, `auto-right`, `5900` |
| `EXPENSES_CURRENCY` | Moneda principal del [gestor de gastos](#gestor-de-gastos) | la del locale (`LC_MONETARY`) o `USD` |
| `EXPENSES_RATES` | Monedas que el gestor de gastos cotiza de internet (separadas por `,`) | `USD,EUR` |

Después de cambiar algo: `theme <tema-actual>` (o `./install.sh --configure`) regenera los archivos.

## Hyprland: monitores y atajos propios

`config/hypr/hyprland.lua` carga al final `~/.config/dotfiles/hypr/*.conf` y después
`*.lua`, así que lo tuyo pisa todo. El instalador crea `local.conf` de ejemplo.

```ini
# ~/.config/dotfiles/hypr/local.conf
monitor=eDP-1,1920x1080@60,0x0,1
monitor=DP-1,2560x1440@144,1920x0,1
bind = SUPER, O, exec, obsidian
env = WLR_NO_HARDWARE_CURSORS,1
```

`hyprctl monitors` lista los nombres de salida; `hyprmon` (paquete AUR) los configura gráficamente.

Hyprland >= 0.57 solo lee Lua: esos `.conf` los traduce `config/hypr/lib/user_conf.lua`, que
entiende un subconjunto de hyprlang. Opciones planas (`input:sensitivity = 0.2`) o en bloques
(`general { gaps_in = 2 }`), `$variables`, `env`, `monitor`, `exec-once`/`exec`, `unbind` y
`bind*` con `exec`, `killactive`, `togglefloating`, `fullscreen`, `workspace` o
`movetoworkspace[silent]`. Heredan `$mainMod`, `$terminal`, `$browser`, `$fileManager`,
`$editor`, `$dotfiles` y `$SCRIPTS_DIR`. Lo demás (`windowrule`, `layerrule`, `source`,
`gesture`, otros dispatchers) no se aplica y Hyprland lo avisa con una notificación al
cargar: pasalo a un `.lua` en la misma carpeta, que tiene toda la API `hl.*`:

```lua
-- ~/.config/dotfiles/hypr/local.lua
hl.window_rule({ match = { class = "^(foot)$" }, float = true })
hl.bind("SUPER + Z", hl.dsp.window.pseudo())
```

### Actualizar desde Hyprland < 0.57

1. `sudo pacman -Syu` (trae Hyprland 0.57).
2. `git -C ~/.local/share/dotfiles pull`.
3. `~/.local/share/dotfiles/scripts/theme-switch.sh <tu-tema> --render-only` (genera
   `env.lua` y `theme.lua`; `./install.sh --only configure` también, pero con `DEFAULT_THEME`).
4. Cerrar sesión y volver a entrar.

Tus archivos de `~/.config/dotfiles/hypr/` se siguen leyendo; si alguna línea no se puede
traducir, la notificación dice cuál (`archivo:línea`). Un `workspaces.conf` viejo con
`unbind`/`bind` no molesta: de ese archivo solo se lee `# count: N`.

[Settings](settings.md) también escribe en esa carpeta, nunca en el repo: `settings.conf`
(input y cursor, como líneas planas `input:sensitivity = 0.2`), `autostart.conf` (tus apps de
inicio) y `workspaces.conf` (cuántos workspaces habilitar: la línea `# count: N`, que leen
`hyprland.lua` para los atajos, waybar, Ctrl+Tab y el lanzador). Se pueden editar a mano; como se cargan
en orden alfabético, lo que pongas en `local.conf` queda por debajo de `settings.conf`.

## zsh: aliases y funciones propias

`~/.config/dotfiles/local.zsh` se carga al final de `.zshrc`. Ejemplo:

```zsh
alias proyectos="cd ~/work && lazygit"
export PATH="$HOME/tools/bin:$PATH"
```

`DOTFILES_NO_BANNER=1` desactiva el banner de la terminal.

## Wallpapers propios

Copiá imágenes a `~/.local/share/backgrounds/` (o a una carpeta de `EXTRA_WALLPAPER_DIRS`).
`Settings → BACKGROUNDS` (`Mod+Shift+Space`) las lista todas. Para que un **tema** use una:
poné su nombre de archivo en `"wallpaper"` de `theme.json`.

## VPN

El módulo de VPN de waybar y su panel (`tools/vpn_tui.py`, `Super+K` no; se abre con click en el ícono) trabajan
sobre **NetworkManager** y no traen ningún perfil. Tiene tres paneles, uno por tipo; usás el que te sirva y
los demás quedan vacíos:

| Panel | Qué agrupa | `n` |
|---|---|---|
| **NetworkManager** | Otras VPN de NM: OpenConnect, L2TP, vpnc, strongSwan, PPTP… (columna Type = plugin) | Abre `nm-connection-editor` para crearla |
| **WireGuard** | `.conf` de cualquier proveedor (formato wg-quick) | Importa un `.conf` |
| **OpenVPN** | `.ovpn` (paquete `networkmanager-openvpn`) | Importa un `.ovpn` |

1. Importá con `n` desde cualquier ruta, o copiá el archivo a `~/.config/dotfiles/vpn/`: ahí aparece en su panel
   como *not imported* y `enter` lo importa.
2. `enter` conecta o desconecta, `d` elimina el perfil de NetworkManager (no el archivo), `r` refresca.

OpenVPN con `auth-user-pass` pide usuario y contraseña: el usuario queda en la conexión y la contraseña se pasa con
un archivo temporal que se borra al instante (NetworkManager no la guarda); los perfiles solo de certificados
conectan directo. Los de NetworkManager se conectan en la terminal (`nmcli --ask`) porque suelen pedir contraseña
u OTP. También sirve `nmcli connection import type wireguard file <archivo>`. Los archivos de
`~/.config/dotfiles/vpn/` nunca se versionan.

Ninguna VPN arranca sola: lo importado queda con `autoconnect=no` (NetworkManager lo trae en `yes` y levantaría
varias a la vez al iniciar) y al abrir el panel se apaga el autoconnect de las VPN importadas por fuera.

## Webapps

Sitios web como apps de escritorio (ventana propia, sin pestañas, con ícono en el launcher)
sobre **firefoxpwa** (`sudo pacman -S firefoxpwa`).

**Settings → 󰖟 WEBAPPS** abre un gestor en la terminal (`tools/webapps_tui.py`):

- `n`: pegá la URL (`drive.proton.me` alcanza) y confirmá el nombre. Detecta el
  manifest del sitio; si no es PWA arma uno mínimo con el favicon, así sirve para cualquier web.
- Sobre una app: `enter` la abre, `d` la borra, `r` la reinstala. El panel **Detalle** muestra
  página, manifest y si está en tu lista.

La lista vive en `~/.config/dotfiles/webapps.conf` (una por línea:
`nombre|manifest|página inicial|ícono`, manifest vacío = sitio sin PWA). El gestor la crea
a partir de [`webapps.conf.example`](../webapps.conf.example) la primera vez; sin ese archivo
`scripts/webapps.sh` usa el ejemplo (solo YouTube). `scripts/webapps.sh [nombre]` instala lo
que falte de la lista, así que en otra máquina alcanza con copiar tu `webapps.conf` y correrlo.

## Modos de escritorio

Un modo ubica un conjunto de apps en workspaces fijos según lo que vayas a hacer (ej:
TRABAJO con el chat en el 2 y el navegador en el 5; JUGAR con Steam en el 1). No viene
ninguno de fábrica: los creás vos.

**Settings → 󰕮 MODES** (o `Mod + Shift + M`) muestra tus modos para aplicar uno y, al
final, **Gestionar modos...**, que abre un gestor en la terminal (`tools/modes_tui.py`) con
dos paneles: **Modos** arriba y las **Apps** del modo seleccionado abajo (`tab` cambia):

- Panel Modos: `enter` aplica el modo, `n` nuevo (nombre e ícono Nerd Font), `r` renombra,
  `d` borra.
- `a` lista las **ventanas abiertas**: elegís una y toma su clase exacta y el comando de su
  `.desktop` (las terminales se identifican por título). La primera fila, **Cargar a mano**,
  abre el formulario vacío.
- Panel Apps: `enter`/`e` edita nombre, comando, match y workspace; `d` la quita.

Al aplicar un modo (`scripts/mode-switch.sh <modo>`), cada app que ya está abierta se mueve
a su workspace y las que no, se abren ahí sin sacarte del workspace actual. Las que no
forman parte del modo no se tocan (no cierra nada). Termina en el workspace 1.

Los modos viven en `~/.config/dotfiles/modes.conf`, fuera del repo (formato en
[`modes.conf.example`](../modes.conf.example)); el modo activo queda en
`$XDG_RUNTIME_DIR/desktop-mode`, así que tras un reinicio **no hay ninguno activo**. "Sin modo" (primera entrada del menú,
`mode-switch.sh --none`, la fila *No mode* del gestor o `x`) lo desactiva sin tocar ninguna ventana. Requiere Hyprland.

## Gestor de gastos

`Super+G` abre `tools/expenses_tui.py` (también el widget de escritorio **Money** y Settings → **Finances**, que
concentra la gestión: cuentas, categorías, cotizaciones, import y export). Guarda lo mismo que una app de finanzas
como Money Manager: cuentas (efectivo, banco, tarjeta de crédito con día de cierre y vencimiento, inversiones…),
categorías de gasto e ingreso con presupuesto mensual (y uno distinto por mes), gastos, ingresos, transferencias
(también entre monedas) y ajustes de saldo, **compras en cuotas** (cada cuota es un movimiento con fecha futura),
**gastos fijos** que se generan solos al llegar la fecha, y el resumen de cada tarjeta (cerrado, ciclo en curso,
cuotas que vienen y deuda; `s` lo carga como lo muestra el banco y `p` registra el pago).

**Cierres dinámicos** (`d` en Cards): la fecha real de cierre (y de vencimiento) que trae un resumen. Reemplaza al
cierre por día fijo más cercano (±15 días) solo en ese resumen; los demás siguen con el día de siempre, y un cierre
sin vencimiento usa la distancia cierre→vencimiento del último que la tenga. Ciclos, resumen a pagar, vencimientos,
el widget Money y la proyección de resúmenes futuros salen de `Database.card_schedule`; sin cierres cargados da lo
mismo que el día fijo. Con vencimiento `-` se borra ese cierre.

En el modo de sesión GUI (Quickshell), `Super+G` abre una app de finanzas propia (`config/quickshell/Finance.qml`,
datos por vista desde `tools/gui/sections/expenses.py`): barra lateral con patrimonio, activos/deuda y cuentas (clic
en una cuenta filtra sus movimientos; clic en el monto abre *Set balance*: el saldo real de hoy, la diferencia queda
como ajuste) y ocho vistas (`1`-`8`; `←`/`→` o `h`/`l` cambian de mes, `n` gasto nuevo): **Overview**,
**Transactions**, **Budgets** (con la línea de ritmo del mes), **Cards** (resúmenes cerrados, el abierto y 6 que
vienen; cierres dinámicos), **Installments**, **Scheduled**, **Reports** y **Manage** (la sección Finances). Los
formularios y validaciones son los de la TUI.

| Página | Qué muestra |
|---|---|
| `1` Overview | Mes en curso (`h`/`l` cambia de mes): patrimonio, cuentas, presupuesto por categoría y movimientos |
| `2` Installments | Compras en cuotas: avance, cuota, lo que falta |
| `3` Recurring | Gastos/ingresos fijos (`space` pausa, `p` genera los vencidos) |
| `4` Cards | Tarjetas de crédito: resumen, ciclo, cuotas futuras y deuda |

- **Datos**: `~/.local/state/dotfiles/expenses/expenses.db` (SQLite; otra ruta con `EXPENSES_DB`). Esquema en
  `tools/expenses_db.py`.
- **Moneda y cotizaciones**: la principal sale de `EXPENSES_CURRENCY` (o del locale). Al abrir la TUI se cotizan
  las de `EXPENSES_RATES` en un hilo aparte (`tools/expenses_rates.py`): por defecto
  [open.er-api.com](https://open.er-api.com) (gratis, sin clave, una vez por día); si la principal es ARS, el
  dólar y el euro van con [DolarAPI](https://dolarapi.com) (oficial por defecto; en `$` se elige MEP, blue,
  tarjeta, CCL…). Sin red quedan las últimas. Un gasto en otra moneda guarda el monto original y el convertido.
- **Montos y fechas** se escriben como uno quiera: `15999,50`, `15.999,50`, `$ 1,500.00`; `11/10/2026`,
  `11/10`, `hoy`, `2026-10-11`.
- **Importar de Money Manager** (Realbyte): en la app, backup como `.sqlite`; en la TUI o en Settings → Finances,
  `i`. Muestra antes de aplicar lo nuevo, lo que parece un duplicado de algo cargado a mano (no se marca y se
  vincula) y lo que cambió en la app desde el último import (no se marca: la TUI manda). Lo desmarcado no se
  vuelve a ofrecer y antes de aplicar se guarda `expenses.db.bak-…`. También por línea de comandos:
  `python3 tools/expenses_import.py backup.sqlite [--apply]`.

## Spotify

`Super+Y` abre `tools/spotify_tui.py`, un reproductor con la estética de las TUIs: lo que suena con carátula
(protocolo gráfico de kitty), la biblioteca en dos modos (`m`: **Music** — Liked songs, Queue, álbumes guardados,
Top tracks, playlists favoritas y el resto — y **Podcasts**), búsqueda y dispositivos. Teclas: `space` play/pausa,
`n`/`b`, `←`/`→` adelanta/atrasa, `-`/`+` volumen, `s` shuffle, `r` repeat, `l` like, `enter` reproduce el tema,
`p` la lista entera, `/` filtra la lista abierta (o busca en Spotify desde Library), `f` marca la playlist como
favorita, `d` pasa la reproducción a otro dispositivo, `R` recarga.

La TUI habla directo con la **Web API** de Spotify. No reproduce sola:
[spotify_player](https://github.com/aome510/spotify-player) (paquete `spotify-player`) corre como daemon
(`spotify_player -d`), es el dispositivo de Spotify Connect que suena, publica MPRIS (lo ve el widget de
música) y renueva el token de la Web API en su cache, que la TUI solo lee. Si no está corriendo, la TUI lo arranca.
No se usa la CLI de spotify_player para los pedidos: devuelve las respuestas grandes corruptas (UDP en pedazos de
4 KB) y no informa los errores de reproducción.

**Settings → Spotify** es la gestión, como Finances con la TUI de gastos (detalle en [settings.md](settings.md)):
daemon (arrancar, parar, reiniciar), **Start on login** (off por defecto: `tools/spotify_api.py --autostart` corre
en el exec-once de Hyprland y solo arranca el daemon si se prendió acá), los dos logins, el Client ID, la cuenta y
su plan, la config de spotify_player (`~/.config/spotify-player/app.toml`: nombre y tipo del dispositivo, volumen
inicial, bitrate, normalización, autoplay, cache de audio, notificaciones; se edita conservando comentarios y el
daemon la lee al arrancar, `r` la aplica) y el orden de las playlists favoritas.

**Login (una sola vez; requiere Spotify Premium):**

1. **App propia** en https://developer.spotify.com/dashboard: Redirect URI `http://127.0.0.1:8989/login`, API
   *Web API* y tu cuenta en *User Management* (development mode). Su Client ID va en Settings → Spotify → Client ID.
   Sin app propia spotify_player usa el client de ncspot, compartido y limitado (errores `429`).
2. **Web API**: Settings → Spotify → Web API login (`spotify_player authenticate`): aceptar el **primer** link en
   el navegador. El segundo ("ncspot fallback client") falla (`redirect_uri: Not matching configuration`): cortarlo
   con `ctrl+c`. Con un client ID propio, spotify_player 0.25 exige igual un token del client de ncspot como
   respaldo; antes de arrancar el daemon la TUI renueva el token propio y lo copia con ese nombre, así nunca lo pide.
3. **Streaming** (librespot): Settings → Spotify → Streaming login (o `a` en la TUI) abre `spotify_player`
   interactivo, que pide solo este login. Salir con `q`.

Límites de development mode: `/search` y los álbumes de un artista dan hasta 10 resultados por pedido, el top de
un artista da 403 y las playlists de otros usuarios no muestran sus temas ("Not your playlist"; `p` la reproduce
igual).

- **Archivos**: `tools/spotify_tui.py` (`SpotifyView`, el reproductor, y `SpotifySettingsView`),
  `tools/spotify_api.py` (backend sin Textual), `~/.config/spotify-player/app.toml`,
  `~/.config/dotfiles/spotify-tui.conf` (`autostart=on|off`), favoritas en
  `~/.local/state/dotfiles/spotify-tui/favorites.json`, carátulas en `~/.cache/spotify-tui/covers/`.
- **Probar sin tocar lo real**: `SPOTIFY_TUI_API` (otra URL base, p. ej. un `http.server` que conteste JSON),
  `SPOTIFY_PLAYER_CACHE`, `SPOTIFY_PLAYER_BIN`, `XDG_CONFIG_HOME`, `SPOTIFY_TUI_CONF` y `SPOTIFY_TUI_STATE`; en un
  `bwrap --unshare-pid` para no ver ni tocar un daemon real.

## Backup en Proton Drive

Respaldo incremental de carpetas locales en Proton Drive con el CLI oficial (`proton-drive`, paquete AUR
`proton-drive-cli-bin`; también `gawk` y `script` de util-linux). Se maneja desde **Settings → Backup** (una TUI en una
ventana flotante, clase `proton-backup`). Inicia sesión una vez con `proton-drive auth login` (guarda la sesión en el keyring
vía Secret Service) o con `L` desde la TUI si venció.

Las carpetas viven en `~/.config/dotfiles/proton-backup.conf`, fuera del repo (formato en
[`proton-backup.conf.example`](../proton-backup.conf.example)): `id|ícono|nombre|ruta local|ruta remota|exclusiones`. Se
agregan con `a` en la TUI. Por defecto no hay ninguna.

- **Cómo sube**: compara contra el manifiesto de la última subida (`<id>.files`: ruta, tamaño, mtime), copia **solo lo nuevo o
  modificado** a un stage y lo sube con `-d merge -f create-new-revision` (un archivo modificado queda como nueva revisión). Lo
  que borraste en local va a la **papelera** de Proton (30 días). Las exclusiones se aplican en el stage (el CLI no las tiene);
  un patrón con `/` es relativo a la raíz de la carpeta, si no se compara contra el nombre (`.git`). Los symlinks no se suben.
- **Segundo plano**: corre con `setsid`, sigue aunque cierres la TUI y avisa con `notify-send`. Hay un lock: una transferencia (subida o descarga) a la vez.
- **Avance**: el CLI solo dibuja su barra con una terminal, así que corre bajo `script` y un parser en `gawk` calcula bytes,
  velocidad y tiempo restante.
- **Estado**: `~/.local/state/dotfiles/proton-backup/` (manifiestos, avance, logs, descargas pendientes en `pull/` y papelera local en `trash/`). `PROTON_BACKUP_CONF` / `PROTON_BACKUP_STATE`
  apuntan a otras rutas.
- **Descarga (Proton → local)**: el espejo inverso de la subida, **solo manual** y de a una carpeta; deja la local igual a la de
  Proton Drive. Va en dos pasos para ver qué cambia antes de tocar nada:
  1. `D` baja la carpeta remota entera (no es incremental) a `pull/<id>` y arma un plan (`<id>.plan`: nuevos, distintos y
     locales que no están en Proton). La carpeta queda en *ready to apply* con esos números. Una descarga con algún archivo
     fallido, o de una carpeta remota vacía, se descarta (lo que faltara se tomaría como "sobra en local").
  2. `D` otra vez aplica (con confirmación; si la carpeta es el propio repo de dotfiles avisa que cambia el sistema en vivo). El
     plan se recalcula por si lo local cambió. Nuevos y distintos se reemplazan con `mv` (inode nuevo: un script en ejecución no
     se rompe) y conservan los permisos locales; lo pisado y lo que sobra va a la **papelera local**
     `trash/<id>/<fecha>/` (no se vacía sola); las **exclusiones** no se tocan. Al terminar reescribe el manifiesto, así que
     el próximo upload no vuelve a subir lo bajado. Aplicar no se puede cancelar a mitad.

  `x` con una descarga pendiente la descarta; subir esa carpeta también (quedaría vieja).

| Tecla (en la TUI) | Acción |
|---|---|
| `enter` / `u` | Sube la carpeta seleccionada / todas |
| `x` | Cancela la subida o descarga en curso (lo ya subido queda, lo bajado se descarta); sin nada en curso, descarta la descarga pendiente |
| `D` | Descarga la carpeta desde Proton; con la descarga lista, la aplica (confirmación) |
| `a` / `e` / `d` | Agrega / edita / deja de respaldar una carpeta (no borra nada en Proton) |
| `l` / `L` | Log de la última subida / `proton-drive auth login` |

Desde la terminal: `scripts/proton-backup.sh start|run [id...]|cancel|running|download <id>|apply <id>|discard <id>`.

La pestaña **Restic** de la misma consola (`2`) respalda a tu propio repositorio restic (rest-server, SFTP, S3 o disco local); guía en [restic-backup.md](restic-backup.md).

## Skills y agentes de IA

Settings → **AI Agents** administra qué skills y agentes cargan Claude Code y opencode. Config en
`~/.config/dotfiles/skills.conf` (fuera del repo; plantilla en [`skills.conf.example`](../skills.conf.example)):

```
dir=~/ai/mis-skills        # carpeta con SKILLS/<nombre>/SKILL.md (y AGENTS/, AGENTS-CLAUDE-CODE/)
off=una-skill              # desactivada
agent_off=un-agente        # agente desactivado
```

- `f` abre las carpetas (`a` agregar, `d` quitar, `K`/`J` prioridad: si un nombre se repite gana la primera).
  El popup también lista, solo lectura, lo que se detectó en los proveedores activos.
- En **Skills** y **Agents**, `enter` activa/desactiva y aplica al instante; `A`/`N` activan/desactivan todas
  las propias; `tab` cambia de panel.
- Al aplicar se rehacen symlinks: `~/.claude/skills/<n>`, `~/.claude/agents/<n>.md` (desde
  `AGENTS-CLAUDE-CODE/`) y `~/.config/opencode/agents/<n>.md` (desde `AGENTS/`). opencode lee
  `~/.claude/skills`, así que la selección vale para los dos. Solo se tocan symlinks que apuntan a una carpeta
  configurada: nada ajeno.
- **Propios de cada proveedor** (al activar uno en Providers aparecen sus skills y agentes): plugins de Claude
  Code (`enabledPlugins` de `settings.json`), skills y agentes de opencode (`opencode.json` junto a
  `opencode.jsonc`: `permission.skill.<n>="deny"`, `agent.<n>.disable`; los built-in `build/plan/general/explore`
  y las skills internas salen de `opencode debug skill`, cacheadas), skills de Codex (`[[skills.config]]` en
  `~/.codex/config.toml`). Lo que el proveedor no permite apagar (skills sincronizadas de claude.ai, sueltas) se
  ve como `● fixed`; Antigravity no tiene mecanismo.
- CLI sin Textual: `python3 tools/agent_skills.py status|apply|list|agents|dir`.

La sección tiene páginas: `tab` o `1`-`5` cambian entre **Usage**, **Skills**, **Agents**, **MCPs** y **LSPs**
(backend `tools/agent_tools.py`, sin Textual; CLI `agent_tools.py mcp|lsp|health`). Cada cosa se apaga con el
mecanismo de su proveedor:

| Qué | Se lee de | Cómo se apaga / prende |
|---|---|---|
| MCP de Claude Code (user) | `~/.claude.json` → `mcpServers` | Claude no tiene un "disabled" global: apagar guarda la config en `~/.local/state/dotfiles/agent-tools.json` (0600: puede tener tokens) y corre `claude mcp remove -s user`; prender, `claude mcp add-json -s user` |
| MCP de un plugin | `.mcp.json` / `plugin.json` del plugin | el plugin entero (`enabledPlugins`) |
| MCP local de un proyecto, conector de claude.ai | `~/.claude.json` | solo lectura |
| MCP de opencode | `opencode.json` → `mcp` (+ los del `opencode.jsonc` generado, solo lectura) | `"enabled"` en `opencode.json`, editado sin perder comentarios. El `.jsonc` se genera desde `config/opencode/opencode.jsonc.tpl`: un MCP definido ahí se cambia en la plantilla |
| LSP de Claude Code | plugins del marketplace con `lspServers` (`*-lsp`) | instalar (`claude plugin install -s user`, con confirmación) y después `enabledPlugins`; avisa si falta el binario del servidor (ej. `pyright-langserver`) |
| LSP de opencode | integrados (sacados del binario, cacheados por versión) + `lsp` de la config | `lsp.<id>.disabled = true` en `opencode.json` |

En **MCPs**, `enter` prende/apaga, `a` agrega (nombre, URL remota o comando local, en Claude Code y/o opencode, header
opcional como `Authorization: Bearer {env:TOKEN}`), `d` saca y `h` revisa la salud con `claude mcp list` y `opencode mcp
list`. Eso **levanta los servidores locales**, así que es solo a mano y queda cacheada. Un MCP de opencode con `type`
inválido (opencode solo acepta `local` o `remote`) se marca con ⚠: opencode lo ignora. `A`/`N` prenden/apagan todos; en
LSPs nunca instalan nada. Los cambios valen para las sesiones nuevas. Para probar sobre copias: `CLAUDE_JSON`,
`CLAUDE_BIN`, `OPENCODE_DIR`, `OPENCODE_BIN`, `AGENT_TOOLS_STATE`, `AGENTS_CACHE`.

Ejemplo de MCP remoto, gratis y sin autenticación: la documentación oficial de Microsoft
(`https://learn.microsoft.com/api/mcp`, Learn, Azure, Entra ID, Windows…), que se agrega con `a` o con
`claude mcp add --transport http --scope user microsoft-learn https://learn.microsoft.com/api/mcp`.

## Notificaciones push (ntfy)

Si tenés un servidor [ntfy](https://ntfy.sh) (propio o `ntfy.sh`), Settings → Notifications → panel **ntfy**
configura el cliente: servidor y token, topics, prioridad mínima por topic y cómo se traduce la prioridad a la
urgencia de dunst. Tu config queda en `~/.config/dotfiles/ntfy.json` (sin secretos; ejemplo en
[`ntfy.json.example`](../ntfy.json.example)) y el token solo en `~/.config/ntfy/client.yml` (600). Guía completa en
[ntfy.md](ntfy.md).

## Teclas de las TUIs

`~/.config/dotfiles/keymap.json` guarda las teclas de Settings y de las TUIs que reasignaste en
Settings → Shortcuts → Settings (`{"FirewallView.add": "n"}`; solo lo que cambiaste). Borrarlo
vuelve todo a los defaults.

## Cambiar la config de una app

Editá el archivo del repo (`config/<app>/...`); el symlink hace que el cambio aplique al
instante. Si el archivo tiene versión `.tpl`, **editá el `.tpl`** (el otro se regenera al
cambiar de tema y perdería tus cambios). Ver [themes.md](themes.md#plantillas).

## Integrar tus propias herramientas

El repo no incluye nada específico de trabajo ni de tus servicios. Para tus scripts, alias
o widgets, usá `local.zsh`, `hypr/*.conf` y tu propio repo/carpeta; el motor de temas
expone los colores en `~/.local/state/dotfiles/current_theme.json` para que tus scripts
combinen con el tema activo.
