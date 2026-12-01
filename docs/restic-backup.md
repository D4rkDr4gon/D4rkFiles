# Backup con restic

Backup de carpetas a **tu propio repositorio [restic](https://restic.net)**: un servidor `rest-server`, un NAS por SFTP,
un bucket S3 o simplemente un disco. Se maneja desde **Settings → Backup → pestaña Restic** (`2`; la `1` es
[Proton Drive](customization.md#backup-en-proton-drive)). Restic ya cifra, deduplica y es incremental: cada carpeta es un
snapshot con su propio `--tag`, así que no hay manifiestos ni stage como en Proton.

| Archivo | Rol |
|---|---|
| `~/.config/dotfiles/restic-backup.conf` | Repositorio y carpetas (fuera del repo; plantilla en [`restic-backup.conf.example`](../restic-backup.conf.example)) |
| `scripts/restic-backup.sh` | Hace el trabajo (`start`/`run`/`cancel`/`running`/`restore`/`apply`/`discard`/`check`/`init`/`snapshots`) |
| `tools/restic_pane.py` | Pestaña Restic de la TUI (`ResticView`) |
| `tools/restic_lib.py` | Lógica sin Textual (config, estado, secretos), compartida con la GUI |
| `tools/gui/sections/_restic.py` | La misma pestaña en el modo GUI |
| `~/.local/state/dotfiles/restic-backup/` | Estado, avance, logs, restauraciones pendientes (`pull/`) y papelera local (`trash/`) |

## Puesta en marcha

1. Instalá lo necesario: `sudo pacman -S restic jq libsecret` (`secret-tool` viene con `libsecret`; hace falta un keyring
   con Secret Service, como gnome-keyring).
2. Tené a mano un repositorio. Ejemplos (el que restic acepte sirve):

   | Tipo | `repo=` | Notas |
   |---|---|---|
   | rest-server | `rest:https://mi-servidor.example/usuario/` | Contraseña HTTP en el keyring; usuario con `rest_user=` |
   | SFTP | `sftp:usuario@mi-servidor:/srv/restic/mi-pc` | Clave SSH sin contraseña (o agente) |
   | S3 | `s3:https://s3.example.com/mi-bucket` | `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` en el entorno |
   | Local | `/mnt/disco/restic` | Un disco o montaje |

3. En la pestaña Restic: **`R`** fija el repositorio (y el usuario HTTP si es un `rest:`). Queda en `restic-backup.conf`.
4. **`L`** carga las contraseñas en gnome-keyring: la de cifrado del repositorio y, solo para `rest:`, la HTTP. Nunca se
   escriben en archivos ni en logs. **Guardá la contraseña de cifrado también en tu gestor de contraseñas: sin ella los
   backups no se pueden leer.**
5. **`c`** revisa la conexión. Si el repositorio todavía no existe, la pestaña lo dice y **`I`** lo crea (una sola vez).
6. **`a`** agrega carpetas; `enter` sube la seleccionada y `u` todas.

A mano también sirve: copiá `restic-backup.conf.example` a `~/.config/dotfiles/restic-backup.conf`, completá `repo=` y
las carpetas, y guardá las contraseñas con `secret-tool store --label=… service restic-backup key repo`.

## Formato del conf

```
repo=rest:https://mi-servidor.example/usuario/
rest_user=usuario                      # solo repos rest:, opcional
docs|󰈙|Documentos|/home/tu-usuario/Documents|.git node_modules
```

Las líneas de carpeta son `id|ícono|nombre|ruta local|exclusiones`. El `id` es el `--tag` de los snapshots y no se cambia
a mano. Un patrón de exclusión con `/` es relativo a la raíz de la carpeta; si no, se compara contra el nombre (`.git`).
La TUI conserva los comentarios y los ajustes `repo=`/`rest_user=` al reescribir el archivo.

## Cómo funciona

- **Subida**: un `restic backup --tag <id>` por carpeta, en segundo plano (`setsid`), con lock (una operación a la vez) y
  aviso con `notify-send` al terminar. `RESTIC_BACKUP_FORCE=1 scripts/restic-backup.sh start` agrega `--force` (relee todos
  los archivos en vez de confiar en tamaño y fecha; sigue deduplicando).
- **Restaurar** (dos pasos, como la descarga de Proton): `D` restaura el último snapshot (o `s` abre la lista y elegís uno) a
  `pull/<id>` sin tocar nada local y arma un plan: nuevos, distintos y locales que sobran. `D` otra vez aplica, con
  confirmación: los archivos se reemplazan con `mv` (inode nuevo), y lo pisado o sobrante va a la **papelera local**
  `trash/<id>/<fecha>/` (no se vacía sola). Las exclusiones no se tocan. `x` descarta una restauración pendiente.
- **Nunca borra snapshots**: el script no llama a `forget` ni a `prune`. Sirve también contra un servidor *append-only*
  (que impide borrar aunque alguien se lo pida); la retención la decidís vos, desde el servidor o a mano con
  `restic forget --prune`.
- **Sin repositorio configurado** la pestaña lo avisa (`No repository configured`) y no intenta nada.

## Teclas (pestaña Restic)

| Tecla | Acción |
|---|---|
| `enter` / `u` | Sube la carpeta seleccionada / todas |
| `D` | Restaura el último snapshot; con la restauración lista, la aplica |
| `s` | Lista los snapshots de la carpeta y restaura el elegido |
| `x` | Cancela lo que esté en curso; sin nada en curso, descarta la restauración pendiente |
| `a` / `e` / `d` | Agrega / edita / quita una carpeta (no borra snapshots) |
| `l` | Log de la última corrida e historial |
| `R` | Fija el repositorio y el usuario HTTP |
| `L` | Carga las contraseñas en gnome-keyring |
| `c` / `I` | Revisa la conexión / inicializa el repositorio |
| `1` / `2`, `tab` | Cambia de pestaña (Proton / Restic) |

## Desde la terminal

```bash
scripts/restic-backup.sh check            # credenciales, red y repositorio
scripts/restic-backup.sh init             # una sola vez
scripts/restic-backup.sh start            # todas las carpetas, en segundo plano
scripts/restic-backup.sh run docs         # una, en primer plano
scripts/restic-backup.sh restore docs     # restaura a pull/docs y arma el plan (2.º plano)
scripts/restic-backup.sh apply docs       # o: discard docs
scripts/restic-backup.sh snapshots docs   # JSON de los snapshots
tail -f ~/.local/state/dotfiles/restic-backup/runner.log
```

## Probar sin tocar tu repositorio ni el keyring

```bash
export RESTIC_BACKUP_CONF=/tmp/rb/restic-backup.conf RESTIC_BACKUP_STATE=/tmp/rb/state
export RESTIC_PASSWORD=prueba           # un RESTIC_PASSWORD* ya definido se usa en vez del keyring
printf 'repo=/tmp/rb/repo\ndocs||Docs|/tmp/rb/src|\n' > "$RESTIC_BACKUP_CONF"
scripts/restic-backup.sh init && scripts/restic-backup.sh run
```

`RESTIC_BACKUP_REPO` y `RESTIC_BACKUP_REST_USER` pisan lo del conf.

## Problemas comunes

| Síntoma | Causa y solución |
|---|---|
| `No repository configured` | Falta `repo=`: `R` en la pestaña, o editá el conf |
| `Repository not initialized` | El repositorio no existe todavía: `I` (o `restic init`) |
| `Wrong repository password` | La contraseña del keyring no es la del repositorio: `L` |
| `Repository password missing (or keyring locked)` | Sin secreto cargado, o el keyring está bloqueado: desbloquealo y `L` |
| `HTTP authentication failed` | Usuario (`rest_user=`) o contraseña HTTP incorrectos: `R` / `L` |
| `Repository unreachable` / `does not resolve` | Sin red, o el servidor solo se ve desde tu LAN/VPN: conectá y `c` |
| `Repository is locked by another restic` | Otro restic lo usa (o quedó un lock): `restic unlock` |
