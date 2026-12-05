# Notificaciones push (ntfy)

Cliente de [ntfy](https://ntfy.sh): se suscribe a topics de un servidor ntfy (el público `ntfy.sh` o uno propio,
por ejemplo en tu homelab detrás de la LAN o Tailscale) y muestra cada mensaje en dunst. Se configura en
**Settings → Notifications**, panel **ntfy** (TUI y GUI, las mismas opciones).

Es opcional: instalá el cliente con `yay -S ntfysh-bin` (AUR). Sin él, el panel muestra "ntfy is not installed".
El paquete trae la unidad de usuario `ntfy-client.service`; el panel la prende y la apaga.

## Piezas

| Archivo | Qué es |
|---|---|
| `~/.config/dotfiles/ntfy.json` | Tu config, **sin secretos**: servidor, prioridad → urgencia y topics (on/off, prioridad mínima, título). La escribe Settings; ejemplo en [`ntfy.json.example`](../ntfy.json.example) |
| `~/.config/ntfy/client.yml` | La config que lee el cliente. **Generada** por Settings (directorio 700, archivo 600). Las credenciales viven **solo acá**: al regenerar se leen del archivo actual y se conservan |
| `~/.config/ntfy/client.yml.pre-dotfiles` | Copia de tu `client.yml` anterior, la primera vez que Settings lo reemplaza |
| `tools/ntfy_conf.py` | Backend sin Textual (lo usan la TUI y la GUI): leer y guardar, generar `client.yml`, servicio, salud del servidor, mensajes recientes, log y vista previa |
| `scripts/ntfy-notify.sh` | El comando que corre el cliente por cada mensaje: `notify-send -a ntfy` con la urgencia según la prioridad |

Si ya tenías un `client.yml` hecho a mano, la primera vez que abrís el panel se toman de ahí el servidor y los
topics. Cada cambio guarda `ntfy.json`, regenera `client.yml` (temporal + reemplazo atómico) y reinicia el
cliente si estaba corriendo.

## El panel

| Fila | Qué hace |
|---|---|
| Client | Prende o apaga `ntfy-client` (también al iniciar sesión). A la derecha, si el servidor responde (`/v1/health`) |
| Server & credentials | URL y autenticación: token de acceso, usuario + contraseña o ninguna (topics públicos). Los campos de secretos van ocultos, nunca se muestran, y si los dejás vacíos se conserva lo actual |
| Priority → urgency | `high` (high y urgent → critical), `urgent` (solo urgent → critical) u `off` (todo normal). min y low → low |
| Preview a priority | Muestra un popup local con esa prioridad, sin pasar por el servidor |
| Client log | `journalctl --user -u ntfy-client` |
| Topics | `enter` on/off (apagado queda en la lista pero no se suscribe), `e` editar (nombre, prioridad mínima → filtro `if: priority:` de ntfy, título si el mensaje no trae), `r` mensajes de las últimas 24 h, `d` borrar, `a` agregar |

En la GUI los topics son filas con botones (Turn on/off, Edit, Recent, Delete) y "Add a topic…" al final.

## Prioridad → urgencia

`scripts/ntfy-notify.sh <modo> [título]`:

| Prioridad de ntfy | `high` | `urgent` | `off` |
|---|---|---|---|
| 1 min · 2 low | low | low | normal |
| 3 default | normal | normal | normal |
| 4 high | **critical** | normal | normal |
| 5 urgent | **critical** | **critical** | normal |

En dunst `critical` no se cierra sola y lleva el resaltado del tema. Para tus propias reglas de dunst:
`appname = ntfy` y `category = ntfy.<min|low|default|high|urgent>`; el topic viaja en el hint `x-ntfy-topic`.

## Seguridad

- `ntfy.json` no tiene secretos; el token o la contraseña viven solo en `~/.config/ntfy/client.yml` (600).
- Settings nunca muestra las credenciales: solo dice qué tipo hay (token, usuario o ninguna).
- Para solo recibir alcanza con un token de **solo lectura** en el servidor. La vista previa es local, así que no
  hace falta permiso de escritura.

## Comandos

```bash
python3 tools/ntfy_conf.py status   # estado en JSON, sin secretos
python3 tools/ntfy_conf.py render   # regenerar client.yml desde ntfy.json
systemctl --user restart ntfy-client
journalctl --user -u ntfy-client
```

Para probar sin tocar tu cliente: `NTFY_CONF` y `NTFY_CLIENT_YML` apuntando a copias y un `systemctl` falso en
el `PATH` (si no, guardar reinicia el cliente real).
