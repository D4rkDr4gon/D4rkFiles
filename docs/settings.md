# Settings

Panel central del entorno: una TUI (`tools/settings/settings_tui.py`) con el estilo común de
las TUIs ([design-system.md](design-system.md#tuis)). Los textos de la TUI están en inglés.

Se abre con `Mod + Shift + Space` o con un click en el logo de waybar. `config/waybar/scripts/settings-launch.sh` la abre en una kitty flotante **centrada**
en el monitor con foco, como un diálogo (clase `settings`, 1560×960 por `hl.window_rule`
`center`/`size` en `config/hypr/hyprland.lua`). Si ya está abierta, el mismo
atajo la enfoca o la cierra (`config/waybar/scripts/center-tui-launch.sh`).

## Nada de lo que cambia toca el repo

Settings escribe solo en tu configuración, fuera del clone (así `git pull` nunca choca con
tus ajustes):

| Qué | Dónde |
|---|---|
| Input (teclado, mouse, touchpad) y cursor | `~/.config/dotfiles/hypr/settings.conf`: líneas planas (`input:sensitivity = 0.2`, `env = XCURSOR_SIZE,24`). `config/hypr/hyprland.lua` los carga al final (con `lib/user_conf.lua`), así que ganan sobre el repo |
| Distribución de teclado | Además, `KB_LAYOUT` / `KB_VARIANT` de `~/.config/dotfiles/user.conf` (de ahí sale `config/hypr/env.lua`) |
| Apps de inicio propias | `~/.config/dotfiles/hypr/autostart.conf` |
| Temas editados (Theme editor, Appearance, Fonts) | `~/.config/dotfiles/themes/<tema>/`. Si el tema es del repo se copia ahí primero; `scripts/theme-switch.sh` busca primero ahí, así que tu copia reemplaza a la original ([themes.md](themes.md#temas-propios)) |
| Inactividad (Power) | `config/hypr/hypridle.conf`, generado e ignorado por git |
| Historial del Color picker | `~/.local/state/dotfiles/settings/colors.json` |

## Layout

- **Izquierda**: perfil (el logo de waybar, `config/waybar/logo.png`, con `textual-image`, y
  tu nombre: `USER_DISPLAY_NAME` de `user.conf`, o el de la cuenta) y el menú **Settings**
  agrupado por categoría: Connectivity, System, Tools, Hardware, Desktop y Look & feel. Abre en
  la primera sección (Wi-Fi), salvo `--section <id>`. Los encabezados no se seleccionan.
- **Derecha**: la sección seleccionada. Moverse por el menú cambia la sección al instante.

| Tecla | Acción |
|-------|--------|
| `j`/`k`, flechas | Moverse por el menú |
| `enter` / `tab` | Entrar a la sección |
| `esc` | Volver al menú (en el menú, cerrar) |
| `q` | Cerrar |

Dentro de una sección rigen sus propias teclas (al pie); las que tienen varios paneles
(Modes, Notifications, Shortcuts, VPN, Audio, Firewall, Displays, Update, Power, Workspaces, Fonts) usan
`tab` para cambiar de panel. Todas las teclas de Settings se pueden reasignar desde Shortcuts → Settings
(ver [Teclas reasignables](#teclas-reasignables)).

## Secciones

| Sección | Qué hace | Implementación |
|---|---|---|
| Wi-Fi | Estado (red, señal `▂▄▆█`, IP, canal/banda) y redes (conectada, guardadas, resto por señal); `enter` conecta (pide contraseña si hace falta), `d` desconecta, `f` olvida, `r` reescanea, `w` prende/apaga, `o` abre `impala` | `nmcli` |
| Bluetooth | Adaptador y dispositivos agrupados (Connected, Paired, Available) con batería; `enter` conecta/desconecta (empareja si hace falta), `s` escanea, `t` confianza, `x` olvida, `b` prende/apaga, `o` abre `bluetui` | `bluetoothctl` |
| VPN | Paneles vacíos de fábrica: NetworkManager (OpenConnect, L2TP…), WireGuard y OpenVPN (importa `.conf`/`.ovpn`), y **Tailscale** si está instalado: `n` lo configura la primera vez (habilita `tailscaled`, te deja como operator, login por URL), `enter` levanta/baja este equipo, usa otro de exit node o copia su IP, `d` cierra sesión | Vista de `tools/vpn_tui.py`; refresca en un worker |
| Firewall | Dos pestañas (`v`). **Zones**: las zonas de red de [netguard](netguard.md) (opcional; sin él, la primera fila lo instala): modo seguro/inseguro, kill switch, bypass/portal cautivo, redes conocidas (`enter` trusted/untrusted, `d` olvidar), pool de VPN (`enter` usar, `p` dentro/fuera, `K`/`J` orden, `i` importar `.ovpn`) y una fila que abre `netguard tui`. **Rules**: firewalld: on/off (y al arranque), zona por defecto, qué entra permitido (`a` un servicio o `puerto/proto`, `d` lo saca) y la zona de cada conexión de NetworkManager | `tools/settings/sections/firewall.py`; Zones en `netzones.py` sobre la CLI de netguard (`ngapi.py`); Rules por `systemctl`/`firewall-cmd` con `sudo` en la misma ventana |
| Network security | Sobre [netguard](netguard.md). Cuatro páginas (`tab`/`1`-`4`): **Hardening** (DNS cifrado, IPv6 y autoconexión en redes inseguras, evil twin, aviso de puertos; con sudo, sysctl de red y privacidad de MAC/IPv6; access points aprendidos), **Ports** (lo que escucha fuera de loopback y si está expuesto), **App firewall** (OpenSnitch con reglas de apps y sitios desde listas dinámicas, `A` aplica) e **History** | `tools/settings/sections/netsec.py`: `netguard … --json` para leer y sus comandos para cambiar (`ngapi.py`) |
| USB guard | USBGuard: **Protection** (`enter` lo instala y activa con una política que permite lo conectado en ese momento; apagarlo deja todo permitido) y **Connected devices** (`enter` permite/bloquea hasta desconectarlo, `p` lo permite siempre). Al enchufar algo bloqueado llega una notificación para permitirlo (click del medio) | `tools/settings/sections/usbguard.py`, `usbguard` (el usuario queda en `IPCAllowedUsers`); notificación: `scripts/usbguard-notify.py` (exec-once, sale si no hay usbguard) |
| Phone | Teléfono vinculado por KDE Connect: batería, hacer sonar, ping, mandar el portapapeles, compartir archivo o texto, ver sus notificaciones, bloquearlo (solo se listan las acciones cuyo plugin declara el teléfono). **Lock when it leaves**: bloquea la sesión si el teléfono queda fuera de alcance unos minutos (off por defecto; nunca sin red o con KDE Connect caído) | `kdeconnect-cli`, `busctl --user`; proximidad: `scripts/phone-proximity.py` (exec-once), config en `~/.config/dotfiles/phone.conf` |
| Network tools | Interfaz, IP, gateway, DNS, latencia y puertos escuchando; `i` IP pública y `s` test de velocidad (solo a pedido) | `ip`, `resolvectl`, `ping`, `ss`, `curl` |
| Services | Servicios de usuario conocidos que estén instalados (hypridle, battery-watch, wayvnc…): `enter` arranca/para, `e` al iniciar sesión, `l` logs | `systemctl --user` |
| Startup apps | Tus apps de inicio (`a` agrega, `enter` prende/apaga, `d` borra) y, de solo lectura, las del repo; `x` corre una ahora | `~/.config/dotfiles/hypr/autostart.conf` |
| Logs | Errores (o errores + warnings con `w`) del journal de este arranque o el anterior (`b`), filtro `/`, unidades fallidas; `l` abre el journal completo del arranque en `lnav` (filtros, búsqueda, SQL; Settings se suspende y vuelve al salir) | `journalctl -o json`, `lnav` |
| Snapshots | Snapshots de Timeshift; `n` crear, `enter` restaurar, `d` borrar, con `sudo` en la misma ventana | `<disco de Timeshift>/timeshift/snapshots` (modo rsync, el de `/etc/timeshift/timeshift.json` si está montado), `sudo timeshift` |
| etckeeper | `/etc` versionado con git: estado (instalado, repo, hook de pacman, timer diario; `enter` instala, inicializa o prende el timer), archivos sin commitear (`enter` diff, `x` descarta el cambio) e historial (`enter` detalle); `c` commitea. Al inicializar deja afuera claves de Wi-Fi, claves privadas de pacman y los certificados regenerados. `/etc/.git` es root-only (guarda `/etc/shadow`): se lee con `sudo -n` y, sin credencial, muestra la última foto; `u` autentica una vez. Nunca ofrece un remoto | `etckeeper`, `git -C /etc`, `etckeeper.timer`; foto en `~/.local/state/dotfiles/settings/etckeeper.json` |
| System | Cuatro páginas (`tab` o `1`-`4`): **Overview** (host, CPU, memoria, swap, discos, temperaturas, ventiladores y hardware), **Processes** (en vivo; `s` ordena, `k` termina, `K` mata, con confirmación), **Boot** (tiempo de arranque, unidades lentas, errores del journal) y **Doctor** (`scripts/dotfiles-doctor.sh` en segundo plano; `r` lo repite) | `tools/settings/sections/system.py`: `/proc`, `/sys/class/hwmon`, `systemd-analyze`, `journalctl` (solo lectura). Los repos de GitHub están en **Repositories** |
| Repositories | Gestión de repos de GitHub: clones propios y de terceros con su estado (cambios, por pushear, por bajar) y los de tu cuenta sin clonar. `m` commit (se niega a agregar archivos que parecen secretos), `P` push (con confirmación, nunca forzado), `p` pull `--ff-only`, `f`/`F` fetch, `c` clonar, `n` crear un repo en GitHub desde una carpeta, `b`/`B` ramas, `z`/`Z` stash, `d` diff, `l` log, `v` PRs e issues, `o` abrir en GitHub, `t` terminal, `r` reescanear | `tools/settings/sections/repos.py`: `git` y `gh` (tu sesión de `gh auth login`); busca clones en `~` y en `EXTRA_REPO_DIRS` de `user.conf` |
| Update | **System status** (pendientes de pacman + AUR, última actualización, último snapshot, kernel —avisa si hay que reiniciar—, vulnerabilidades y firmware; `enter` sobre una fila corre su acción), **Actions** agrupadas (Update · Safety · Maintenance · Security: audit y firmware) y a la derecha, con `v`, **Pending** o **Installed** al estilo pacseek: búsqueda (`/`), solo instalados a mano (`e`), orden por tamaño (`s`), detalles (dependencias, quién lo requiere) y `x` desinstalar mostrando antes la lista de `pacman -Rs --print` | `tools/settings/sections/update.py` → `scripts/dotfiles-update.sh <modo>` en la misma ventana; pendientes cacheados 15 min en `~/.local/state/dotfiles/settings/update.json` (`r` fuerza); `arch-audit`, `fwupdmgr --json`, `pacman -Qi` |
| Maintenance | **Health**: limpieza semanal de la caché de pacman (`paccache.timer`), descargas a medias de pacman, protección ante falta de memoria (earlyoom: instalar/prender). **Config files**: `.pacnew`/`.pacsave` (`enter` diff, `m` fusionar en `nvim -d`, `k` conservar el actual, `u` usar el nuevo dejando `.pacold`, avisando qué líneas activas tuyas se pierden y ofreciendo reactivarlas si el nuevo las trae comentadas; nunca se aplican solos). **Failed units** del sistema y del usuario (`enter` logs, `r` reiniciar, `m` enmascarar, `x` olvidar) | `tools/settings/sections/maintenance.py`: `pacdiff -o`, `systemctl --failed`, `journalctl`; cambios con `sudo` en la misma ventana. Ojo con `pam.d/sudo.pacnew` (saca la huella de sudo) y `mkinitcpio.conf.pacnew` (cambia hooks de arranque): conservar el actual salvo que sepas lo que hacés. `locale.gen.pacnew` (glibc) trae todos los locales comentados: aceptado tal cual, el próximo `locale-gen` borra tu locale (usar la opción de reactivar tus líneas) |
| Notifications | Historial de dunst y **Do Not Disturb**: on/off, **Focus mode** (DND + oculta widgets que distraen, `Super+Shift+D`), por tiempo y apps silenciadas. Panel **ntfy** (opcional): cliente on/off + salud del servidor, servidor y credenciales, prioridad → urgencia, vista previa, log y topics (`enter` on/off, `e` editar: prioridad mínima y título, `r` mensajes de 24 h, `d` borrar, `a` agregar) | `dunstctl` + subcomandos de `scripts/dnd.sh` (`--status`, `--on`, `--off`, `--timer`, `--app-toggle`, `--app-add`); ntfy: `tools/ntfy_conf.py` ([ntfy.md](ntfy.md)) |
| Clipboard | Historial con búsqueda y preview; `Ctrl+P` fija entradas de texto (quedan arriba y sobreviven al reinicio y al vaciado; se guardan en el disco, en `~/.local/state/clipboard/pins.json`, así que no fijes secretos) | Vista de `tools/clipboard_tui.py` |
| Screenshots | Capturar región / ventana / pantalla (Settings se esconde mientras) y galería con preview; grabar con `wf-recorder` si está. Aparte, `Super+Shift+O` hace OCR de una región (`scripts/ocr.sh`) | `grim`, `slurp`; carpeta `$(xdg-user-dir PICTURES)/Screenshots` |
| Color picker | Color de un píxel con historial; `enter` copia en hex/rgb/hsl | `slurp -p` + `grim` |
| AI Agents | Uso y contexto de Claude Code, opencode, Codex y Antigravity; panel **Providers** para mostrar u ocultar cada uno (también en waybar); páginas **Skills** y **Agents** para elegir cuáles se cargan (`enter` activa/desactiva, `A`/`N` todas/ninguna, `f` carpetas) e incluir los propios de cada proveedor activo; páginas **MCPs** (prender/apagar, `a` agregar, `d` sacar, `h` salud) y **LSPs** (instalar los de Claude Code, apagar los de opencode). `tab` o `1`-`5` cambian de página | Vista de `tools/agents_tui.py` (+ `tools/agent_skills.py`, `tools/provider_sources.py`, `tools/agent_tools.py`); config en `~/.config/dotfiles/agents.conf` y `~/.config/dotfiles/skills.conf` ([customization.md](customization.md#skills-y-agentes-de-ia)) |
| Spotify | Gestión de la [TUI de Spotify](customization.md#spotify) (escuchar va en `Super+Y`, `o` la abre): **Account & daemon** (spotify_player, daemon — `enter` arranca/para, `r` reinicia —, Start on login, logins de Web API y streaming, Client ID, cuenta y plan, cache de carátulas), **Playback** (`~/.config/spotify-player/app.toml`: dispositivo, volumen inicial, bitrate, normalización, autoplay, cache de audio, notificaciones; `r` aplica) y **Favorites** (`K`/`J` ordenan, `x` saca) | `SpotifySettingsView` de `tools/spotify_tui.py` + `tools/spotify_api.py` |
| Finances | Gestión del gestor de gastos: **Accounts** (alta; al editar se muestra el saldo de hoy y cambiarlo guarda un ajuste; tarjetas con cierre/vencimiento; ocultar), **Categories** (gasto/ingreso, presupuesto mensual) y **Exchange rates** (fuente o manual; `u` actualiza). `i` importa un backup de Money Manager, `c` exporta CSV, `o` abre la TUI (`Super+G`) | Vista `FinancesView` de `tools/expenses_tui.py` (comparte los formularios con la TUI) ([customization.md](customization.md#gestor-de-gastos)) |
| Backup | Consola con dos pestañas (`1`/`2`, `tab`): **Proton Drive** (respaldo incremental de carpetas: una fila por carpeta con barra de avance, velocidad y tiempo restante; `enter`/`u` sube, `D` baja desde Proton en dos pasos, `x` cancela, `a`/`e`/`d` agrega, edita o quita carpetas, `l` log, `L` inicia sesión) y **Restic** (backup a tu propio repositorio restic: `R` fija el repo, `L` las contraseñas, `c` revisa, `I` inicializa, `D`/`s` restauran) | Vista `BackupView` de `tools/backup_tui.py` sobre `scripts/proton-backup.sh` ([customization.md](customization.md#backup-en-proton-drive)) y `scripts/restic-backup.sh` ([restic-backup.md](restic-backup.md)) |
| Displays | Tarjetas (`tab`): **Monitors** (mapa con los monitores según su posición, `enter` abre `hyprmon`), **Night light** (barras de temperatura y brillo nocturno —`←/→`, `-/+` en vivo—, franja de 24 h con la hora actual, `enter` on/off, `s` horario, `l` al iniciar sesión) y **Tablet as monitor** (VNC; con firewalld, prenderla abre `VNC_PORT` solo a la subred de tu LAN —regla runtime, con sudo/rootd— y apagarla lo cierra: si no, la tablet ve "No route to host") | `tools/settings/sections/displays.py` + `nightlight.py`: `hyprctl monitors -j`; hyprsunset (`hyprsunset.service`, IPC `hyprctl hyprsunset`) con `config/hypr/hyprsunset.conf` generado (en `.gitignore`); `scripts/wayland/wayvnc-toggle.sh` (la primera vez: `init`) |
| Audio | Salidas y entradas: `enter` predeterminada, `←/→` volumen, `m` silenciar | `pw-dump`, `wpctl` |
| Input | Teclado, mouse y touchpad, en vivo y guardado; interruptor del OSD de Caps/Num lock (servicio de sistema, `sudo`) | en vivo con `hyprctl eval` + `settings.conf` (sin override muestra el valor vivo de Hyprland); `systemctl enable --now swayosd-libinput-backend` |
| Power | **Battery** (carga, estado, tiempo restante, consumo, salud), **Power profile**, **Brightness** de pantalla y teclado (`←/→`, `↑/↓` elige), **Idle actions** con línea de tiempo (hypridle on/off y minutos para bloquear, apagar pantalla, suspender) y **Session** (bloquear, suspender, cerrar sesión, reiniciar, apagar; los tres últimos con confirmación) | `tools/settings/sections/power.py`: `upower`, `powerprofilesctl`, `brightnessctl`; genera `config/hypr/hypridle.conf` (en `.gitignore`) |
| Battery | Carga, salud, ciclos, consumo y baterías de periféricos. `l` **tope de carga** (100/90/80/60 %, si el driver lo permite: deja de cargar ahí y retoma 5 puntos abajo) | `upower`; tope: `charge_control_end_threshold` en `/sys/class/power_supply/BAT*` + regla de udev `/etc/udev/rules.d/90-battery-charge-limit.rules` (100 % la borra), con sudo |
| Storage | Discos y pendrives con uso; `enter` monta/desmonta, `o` abre, `e` expulsa | `lsblk`, `udisksctl` |
| Modes | Modos de escritorio: aplicar, la fila *No mode* (o `x`) deja el escritorio sin modo (tras un reinicio no hay ninguno activo), crear, editar apps | Vista de `tools/modes_tui.py` ([customization.md](customization.md#modos-de-escritorio)) |
| Desktop widgets | Widgets de los workspaces vacíos: **Desktop widgets** (`enter` prende/apaga, `p` elige su zona en la grilla 3×3, `K`/`J` lo suben/bajan dentro de la zona; el pie dice si el daemon corre, `s` lo arranca), **Presets** (`enter` ubica todos: dashboard, columna izquierda/derecha, repartidos), **Placement** (mapa 3×3), **Options** (por widget, `enter` edita o alterna: Weather — ciudad y unidades —, Agenda — fuente `.ics`/Obsidian, URLs o vault, días —, Pomodoro — minutos y No molestar —, Phone — dispositivo de KDE Connect —, Network — IP pública —) y **Todo** (`a` agregar, `enter` tachar, `d` borrar, `c` limpiar hechas) | `tools/settings/sections/deskwidgets.py` + `config/desktop-widgets/dwlib.py`: escribe `~/.config/dotfiles/desktop-widgets.conf` y `~/.local/state/dotfiles/desktop-widgets/todo.json`; el daemon los vigila. Geocoding de Open-Meteo en un worker. Ver [components.md](components.md) |
| Workspaces | **Cuántos habilitar** (1–10; `←/→` y `enter`; si quedan ventanas en los que se deshabilitan, ofrece moverlas) y cada workspace con atajos, ventanas y título (`enter` va). **Session**: guardar ahora, restaurar (cada app en su workspace), autosave y restaurar al iniciar sesión | `tools/settings/sections/workspaces.py`; sesión: `config/hypr/scripts/hypr-session.py` (daemon exec-once; config `~/.config/dotfiles/session.conf`, estado en `~/.local/state/hypr-session/`). Además, escribe `~/.config/dotfiles/hypr/workspaces.conf` (`unbind` de los que sobran, bind del 10, `# count: N`), que leen el indicador de waybar, `config/hypr/scripts/workspace-cycle.sh` (Ctrl+Tab y rueda dan la vuelta en 1..N) y el selector de workspaces del lanzador; `hyprctl reload` + `configerrors` |
| Webapps | Abrir, crear, reinstalar y borrar webapps | Vista de `tools/webapps_tui.py` ([customization.md](customization.md#webapps)) |
| Default apps | Navegador, archivos, editor, PDF, imágenes, video, música, mail | `xdg-mime`, `xdg-settings` |
| Shortcuts | Cheatsheet y edición de atajos de Hyprland, kitty, herdr y LazyVim, y pestaña **Settings**: las teclas de Settings y de cada sección, reasignables | Vista de `tools/shortcuts_tui.py`; keymap en `~/.config/dotfiles/keymap.json` |
| Themes | Temas (los tuyos marcados *yours*) con preview y paleta; `enter` aplica. Al quedarte 0,35 s en un tema se **previsualiza en vivo** (borde de las ventanas y colores de kitty, sin escribir a disco); `v` lo apaga y al salir vuelve al tema aplicado | `scripts/theme-switch.sh` y `scripts/theme-preview.sh`; Settings se reabre sola para tomar los colores |
| Theme editor | Borrador de un tema con preview; `w` arma los colores desde un wallpaper (conserva la forma del tema base), `n` lo guarda como tema nuevo (con `preview.png` si salió de un wallpaper), `s` guarda el base (como copia tuya si es del repo) | `~/.config/dotfiles/themes/`; paleta: `tools/settings/sections/wallpalette.py` (PIL) |
| Appearance | Forma del tema activo en grupos: **Shape** (radio, grosor y estilo del borde —sólido, gradiente o giratorio—, ángulo, gaps), **Transparency** (opacidad, opacidad inactiva, oscurecer inactivas), **Blur** (tamaño, pasadas, ruido, contraste, brillo, vibrancia, popups), **Shadow** (dark/glow, alcance, caída) y **Motion** (preset de animaciones); arriba, **Session mode** (TUI / GUI, ver [gui.md](gui.md)); `r` vuelve al default | Copia del tema en `~/.config/dotfiles/themes/` + `theme-switch.sh` (campos en [themes.md](themes.md#themejson)) |
| Fonts & cursor | Ajustes agrupados (mono, tamaño base, fuente de interfaz GTK, íconos, cursor) y **vista previa real**: imagen con la fuente mono (código e íconos Nerd), la de interfaz, seis íconos del tema y el cursor, más el tamaño que queda en cada app | `tools/settings/sections/fonts.py`: `font_mono`/`font_size`/`font_ui`/`icon_theme` en la copia del tema; cursor en `settings.conf`; imagen con `python-pillow` (archivos de `fc-match`, íconos por `Inherits=`, cursor Xcursor), cacheada en `~/.local/state/dotfiles/settings/previews/` |
| Backgrounds | Imágenes de `EXTRA_WALLPAPER_DIRS`, `~/.local/share/backgrounds` y `assets/wallpapers` con preview; `enter` aplica | `scripts/wallpaper-set.sh` |

Las secciones viven una por archivo en `tools/settings/sections/` o dentro de
`settings_tui.py`; los helpers comunes (rutas, `user.conf`, overrides de Hyprland, temas
editables, `settings_hidden`) están en `tools/settings/sections/common.py`. Las TUIs de Modes,
Webapps, Shortcuts, VPN, Clipboard y AI Agents siguen existiendo sueltas (waybar, `Mod + K`,
`Mod + V`…): Settings monta las mismas vistas (`DView` de `tools/dtui.py`), y sus timers no
corren mientras la sección no se ve.

## Dependencias

`python-textual` (repos oficiales) y `python-textual-image` (AUR) para las previews con el
protocolo gráfico de kitty; sin este último la TUI anda igual, con un texto en lugar de la
imagen. Cada sección usa la herramienta de su fila y, si falta, lo avisa en vez de fallar.

## Teclas reasignables

Cada tecla de Settings y de sus secciones (y de las TUIs sueltas: VPN, Modes, Webapps,
Clipboard, AI Agents, Shortcuts, Spotify) se puede cambiar en **Shortcuts → Settings**, y las de finanzas (sección
Finances y la TUI de gastos, *Expenses TUI*) en **Shortcuts → Finances**. La pestaña Settings va agrupada con las categorías del menú
(General, Connectivity, System…) y la de Finances, por sección (`enter` sobre la
fila): se valida el formato (`a`, `ctrl+s`, `f5`, `slash`, `left`; varias con coma) y que no
choque con otra de la misma sección o con las globales; vacío vuelve al default.

- `tools/dtui.py` le da a cada `Binding` de una `DView`/`DApp` un id `Clase.acción`
  (`FirewallView.add`) y carga `~/.config/dotfiles/keymap.json` (solo lo que cambiaste) con
  `App.set_keymap`: en Settings se aplica al instante; las TUIs sueltas, al abrirse.
- Los atajos del pie se traducen solos a la tecla nueva. Una sección nueva no tiene que hacer
  nada para que sus teclas sean reasignables (conviene darles `description`).
- `DTUI_KEYMAP=<archivo>` apunta a otro keymap (para probar sin tocar el tuyo).

## Rendimiento

Lo que consulta procesos lentos (VPN, Firewall, Displays, Power, Update, la vista previa de Fonts)
corre en workers y las tablas se refrescan con `Table.set_rows()`, que redibuja solo si algo
cambió y conserva la selección: pasar por esas secciones no traba la interfaz.

