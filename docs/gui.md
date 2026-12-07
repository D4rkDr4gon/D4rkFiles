# Modo GUI (Quickshell)

Settings → Appearance → **Session mode** elige cómo se abren las herramientas propias. Es un interruptor global y no
depende del tema:

- **TUI** (por defecto): Textual dentro de kitty.
- **GUI**: ventanas propias hechas con [Quickshell](https://quickshell.org) (Qt6/QML), con las mismas secciones y
  acciones que las TUIs. Lo que no tiene GUI **sigue abriéndose como TUI**, así que ningún atajo queda muerto.

Quickshell es opcional y el instalador no lo trae: `sudo pacman -S quickshell`. Si elegís GUI sin tenerlo instalado,
Settings lo rechaza con un aviso.

## Cómo se decide qué abrir

| Pieza | Qué hace |
|---|---|
| `~/.config/dotfiles/ui.conf` | `mode=tui\|gui` (`UI_CONF` apunta a una copia en las pruebas) |
| `scripts/ui-mode.sh` | Imprime el modo. Devuelve `tui` si falta el archivo o el valor no es válido |
| `tools/gui/uimode.py` | Lee y escribe el modo desde Settings, y arranca (`gui`) o detiene (`tui`) el daemon |
| `tools/gui/registry.conf` | `clase\|target IPC` de cada herramienta que tiene GUI. Una clase que no figura se abre como TUI. `exec:<cmd>` abre una app en lugar de una ventana propia: Spotify abre la app oficial |
| `scripts/gui-dispatch.sh <clase> [--drawer]` | Lo llaman `center-tui-launch.sh` y `float-tui-launch.sh` antes de abrir kitty. Si hay GUI hace `qs ipc call <target> toggle` (`drop <x\|right> <alto de la barra>` con `--drawer`) y sale; si no, sigue la TUI. `qs ipc call` sale con código 0 aunque el daemon no haya atendido ("Not ready", sin instancia), así que también lee la salida y en esos casos sigue la TUI. `GUI_DISPATCH_DRY=1` imprime el comando sin ejecutarlo |
| `config/quickshell/launch.sh` | Daemon de Quickshell (`qs -p config/quickshell -d`). `hyprland.lua` lo lanza con exec-once y solo arranca en modo gui. Para saber si ya corre usa `qs ipc show`, porque `qs list` sale con 0 aunque solo queden instancias muertas. Si el daemon queda trabado en "Not ready" unos segundos, lo reinicia |
| `config/gui/theme.json` | Colores y forma de la GUI. Lo genera `theme-switch.sh` desde `theme.json.tpl`: no se edita a mano ni se versiona. `Theme.qml` lo relee al cambiar y anima los colores, sin cerrar las ventanas abiertas |

Lo que se abre desde waybar sale como **cajón** que baja de la barra, debajo del módulo clickeado (`ToolWindow.qml`).
Los atajos de teclado abren la ventana centrada.

## Settings en modo GUI

`Super+Shift+Space` y el logo de waybar abren `config/quickshell/Settings.qml`, un overlay centrado con blur. El menú
sale de `CATEGORIES` de `tools/settings/settings_tui.py`, que `tools/gui/bridge.py` lee con `ast` sin cargar Textual,
así que la TUI y la GUI tienen las mismas secciones en el mismo orden. Todas las secciones tienen GUI propia.
`GUI_FORCE_TUI=1` abre Settings en TUI desde la GUI sin que el despachador vuelva a mandarlo a la GUI.
Al pasar de GUI a TUI se apaga el daemon, que cierra la ventana, y Settings se reabre como TUI en Appearance.

**Paridad.** Todo lo que se hace en una TUI se hace igual en su GUI: cada dato, acción, formulario y confirmación.
Al cambiar una TUI se cambia también su módulo GUI, que normalmente reusa las funciones de la TUI.
`L.tui_module("<sección>")` carga `tools/settings/sections/<sección>.py` sin montar la vista. Las únicas terminales
que se siguen abriendo son de apps de terceros: hyprmon, impala, bluetui, lnav, `sudo nvim -d` para fusionar un
`.pacnew` y los logins interactivos.

## Motor de secciones

Cada `tools/gui/sections/<id>.py` expone `get()`, `set_value(key, valor)` y `act(key, texto)`.
`config/quickshell/SectionPage.qml` dibuja lo que devuelven y actualiza las filas en el lugar, sin saltos de scroll.
Formularios, confirmaciones y el visor de texto los dibuja `FormLayer.qml`. Para agregar una sección con GUI alcanza
con crear un módulo en esa carpeta: se detecta solo. El gestor de gastos es la única herramienta con QML propio
(`Finance.qml`), porque un tablero de finanzas no entra en una lista de filas; su módulo (`sections/expenses.py`)
devuelve datos por vista.

Helpers de `tools/gui/sections/_lib.py`:

| Pieza | Uso |
|---|---|
| `L.page(título, subtítulo, grupos, refresh=s)` | Página. `refresh` = segundos entre `get()` (0 = solo al volver) |
| `p["tabs"]`, `p["search"]` | Pestañas y buscador. Lo elegido llega en `UI["tab"]` y `UI["search"]` |
| filas `toggle`, `choice`, `slider`, `button`, `info`, `item`, `field` | `item(key, label, sub, right, glyph, image, on, actions, color)`: un clic llama a `act(key)`; cada `L.action(key, nombre, peligro)` es un botón |
| `L.form(key, título, campos, error=, hint=)` | Formulario con campos de texto, `secret` o `choices`. `act(key, json)` recibe los valores. Para un error de validación se devuelve el mismo formulario con `error=` |
| `L.confirm(key, título, mensaje)` | Confirmación. Al aceptar llega `act(key, "yes")` |
| `L.text_view(título, cuerpo)` | Visor de texto largo: logs, diffs, detalle |
| `{"close": true}` | Cierra la ventana |
| `on_ui(nombre)` / `on_leave()` | Hooks opcionales: cambió `tab` o `search`; la página dejó de mostrar la sección |

La GUI habla con un proceso persistente, `bridge.py serve`: una petición JSON por línea, cada una en su hilo.
`Backend.qml` lo comparte entre ventanas y lo apaga 3 minutos después de cerrar la última. Los módulos quedan
importados, así que cambiar de sección es instantáneo. Lo lento va en hilos del módulo. Nada sondea comandos que
puedan pedir polkit.

## Root sin terminal

Lo que en la TUI pasa por `sudo` en la misma ventana, en la GUI pasa por `tools/gui/rootd.py`. La primera vez que una
ventana necesita root, `L.root_run` lo arranca con `pkexec`, y polkit pide la contraseña o la huella **una sola vez**.
Después queda vivo mientras viva el backend. Mientras polkit pregunta, las ventanas GUI se ocultan para no tapar el
diálogo.

- rootd solo corre los binarios de su lista `ALLOWED`, resueltos en una ruta fija (`SAFE_PATH`) y sin shell.
- Los trabajos largos, como una actualización, van con `L.job_start` y muestran el log en vivo.
- Para el AUR, `yay` usa `tools/gui/rootshim.py` como `sudo`. rootshim solo pasa comandos de `pacman` a rootd.

## Probarlo sin tocar la sesión

```sh
printf 'mode=gui\n' > /tmp/ui.conf
UI_CONF=/tmp/ui.conf GUI_DISPATCH_DRY=1 scripts/gui-dispatch.sh settings   # imprime el qs ipc call
python3 tools/gui/bridge.py section notifications get                      # JSON de una sección
```

Después de editar un módulo de `tools/gui/sections/`, reiniciá el backend: `pkill -f "[b]ridge.py serve"`.
