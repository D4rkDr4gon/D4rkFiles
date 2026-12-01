#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────
# restic-backup.sh — backup de carpetas a un repositorio restic propio
# (rest-server, sftp, S3, disco local…). Lo usa la pestaña Restic de
# Settings → BACKUP (tools/restic_pane.py).
#
# Uso:
#   restic-backup.sh start [id...]          lanza la subida en segundo plano
#   restic-backup.sh run [id...]            la corre en primer plano
#   restic-backup.sh cancel                 corta lo que esté en curso
#   restic-backup.sh running                exit 0 si hay algo en curso
#   restic-backup.sh restore <id> [snap]    restaura un snapshot (latest por defecto) a un stage (2.º plano)
#   restic-backup.sh apply <id>             aplica ese stage sobre la carpeta local
#   restic-backup.sh discard <id>           descarta la restauración pendiente
#   restic-backup.sh check                  credenciales, red y repo (escribe _repo.status)
#   restic-backup.sh init                   inicializa el repo (una sola vez)
#   restic-backup.sh snapshots <id>         JSON de los snapshots de esa carpeta
#   RESTIC_BACKUP_FORCE=1 … start|run       backup con --force (relee todo; sigue deduplicando)
#
# Config: ~/.config/dotfiles/restic-backup.conf (plantilla restic-backup.conf.example):
# `repo=` (y `rest_user=` si el repo es rest:) más una línea por carpeta.
#
# Cada carpeta es un snapshot con --tag <id>; restic ya es incremental
# (deduplica), así que no hay manifiesto. Este script NUNCA llama a
# forget/prune (así sirve también contra un servidor append-only; la
# retención la decidís vos, en el servidor o a mano). Restaurar es el espejo
# de la descarga de proton-backup.sh: restic restore a pull/<id>, plan, y
# `apply` deja la carpeta local igual al snapshot; lo pisado o sobrante va a
# la papelera local trash/<id>/<fecha>.
#
# Secretos en gnome-keyring (se cargan desde la TUI/GUI), solo en el
# entorno de este proceso:
#   service=restic-backup key=rest   contraseña HTTP del rest-server (solo repos rest:)
#   service=restic-backup key=repo   contraseña de cifrado del repo
# Requiere restic, jq, secret-tool (libsecret) y util-linux.
# ──────────────────────────────────────────────────────────
set -uo pipefail

# shellcheck source=lib/env.sh
source "$(dirname "$(readlink -f "$0")")/lib/env.sh"
CONF="${RESTIC_BACKUP_CONF:-$DOTFILES_CONF_DIR/restic-backup.conf}"
STATE_DIR="${RESTIC_BACKUP_STATE:-$DOTFILES_STATE_DIR/restic-backup}"
PULL_ROOT="$STATE_DIR/pull"
TRASH_ROOT="$STATE_DIR/trash"
PIDFILE="$STATE_DIR/runner.pid"
LOG="$STATE_DIR/runner.log"
SELF="$(readlink -f "$0")"
KEYRING=(service restic-backup)

# Ajustes `clave=valor` del conf (las líneas de carpeta llevan |)
setting() { [[ -r "$CONF" ]] && sed -n "s/^[[:space:]]*$1=[[:space:]]*//p" "$CONF" | tail -1; }
REPO="${RESTIC_BACKUP_REPO:-$(setting repo)}"
REST_USER="${RESTIC_BACKUP_REST_USER:-$(setting rest_user)}"

mkdir -p "$STATE_DIR"

log() { printf '%s %s\n' "$(date '+%F %T')" "$*" >> "$LOG"; }

# Carpetas del conf: id|ícono|nombre|ruta local|exclusiones (los ajustes repo=… no cuentan)
entries() { [[ -r "$CONF" ]] && grep -E '^[^#|=[:space:]]+\|' "$CONF"; }
field() { entries | awk -F'|' -v id="$1" -v f="$2" '$1 == id {print $f; exit}'; }
all_ids() { entries | cut -d'|' -f1; }

# Estado: $STATE_DIR/<id>.status, líneas clave=valor (el del repo es _repo)
st_set() {
    local id="$1" f="$STATE_DIR/$1.status" tmp; shift
    [[ -f "$f" ]] || : > "$f"
    tmp="$(mktemp "$STATE_DIR/.st.XXXXXX")"
    awk -F= -v kv="$(printf '%s\n' "$@")" '
        BEGIN { n = split(kv, a, "\n"); for (i = 1; i <= n; i++) if (a[i] != "") {
                    k = a[i]; sub(/=.*/, "", k); v = a[i]; sub(/^[^=]*=/, "", v); new[k] = v } }
        { k = $1; if (k in new) next; print }
        END { for (k in new) print k "=" new[k] }' "$f" 2>/dev/null > "$tmp"
    mv "$tmp" "$f"
}
st_get() { awk -F= -v k="$2" '$1 == k { sub(/^[^=]*=/, ""); print; exit }' "$STATE_DIR/$1.status" 2>/dev/null; }

running() {
    local pid
    pid="$(cat "$PIDFILE" 2>/dev/null)" || return 1
    [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null \
        && tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q 'restic-backup.sh run'
}

# ── Credenciales y conexión ───────────────────────────────

has_secret() { secret-tool lookup "${KEYRING[@]}" key "$1" >/dev/null 2>&1; }

# Deja el entorno listo para restic. Un RESTIC_PASSWORD* ya definido (pruebas
# contra un repo local) se respeta. Sale con 1 y CRED_MSG si falta algo.
CRED_MSG=""
load_creds() {
    [[ -n "$REPO" ]] || { CRED_MSG="No repository configured: set repo= in $CONF"; return 1; }
    export RESTIC_REPOSITORY="$REPO" RESTIC_PROGRESS_FPS=1
    if [[ -z "${RESTIC_PASSWORD:-}${RESTIC_PASSWORD_FILE:-}${RESTIC_PASSWORD_COMMAND:-}" ]]; then
        has_secret repo || { CRED_MSG="Repository password missing (or keyring locked): press L"; return 1; }
        export RESTIC_PASSWORD_COMMAND="secret-tool lookup service restic-backup key repo"
    fi
    if [[ "$REPO" == rest:* && -z "${RESTIC_REST_PASSWORD:-}" ]]; then
        local pw
        pw="$(secret-tool lookup "${KEYRING[@]}" key rest 2>/dev/null)" \
            || { CRED_MSG="HTTP password missing (or keyring locked): press L"; return 1; }
        [[ -n "$REST_USER" ]] && export RESTIC_REST_USERNAME="$REST_USER"
        export RESTIC_REST_PASSWORD="$pw"
    fi
}

# Un repo rest: en un host interno (LAN/VPN) puede no resolver fuera de esa red: se avisa antes de intentar
reachable() {
    local host
    [[ "$REPO" =~ ^rest:https?://([^/:]+) ]] || return 0
    host="${BASH_REMATCH[1]}"
    getent hosts "$host" >/dev/null 2>&1 \
        || { CRED_MSG="$host does not resolve: is the network/VPN up?"; return 1; }
}

# Traduce un fallo de restic a un mensaje (código + salida)
why_failed() {
    local code="$1" out="$2"
    case "$code" in
        10) echo "Repository not initialized: press I"; return ;;
        12) echo "Wrong repository password: press L"; return ;;
        11) echo "Repository is locked by another restic"; return ;;
        130) echo "Cancelled"; return ;;
    esac
    if grep -qiE '401|unauthorized' <<<"$out"; then echo "HTTP authentication failed: press L"
    elif grep -qiE 'no such host|connection refused|timeout|unreachable' <<<"$out"; then echo "Repository unreachable: $(grep -vE '^\s*$' <<<"$out" | tail -1)"
    else grep -vE '^\s*$' <<<"$out" | tail -1 | grep . || echo "restic exited with error $code"
    fi
}

cmd_check() {
    local now out code
    now=$(date +%s)
    if ! load_creds; then
        st_set _repo state=nocreds "msg=$CRED_MSG" checked="$now"; echo "$CRED_MSG"; return 1
    fi
    if ! reachable; then
        st_set _repo state=unreachable "msg=$CRED_MSG" checked="$now"; echo "$CRED_MSG"; return 1
    fi
    out="$(timeout 60 restic cat config --no-lock 2>&1 >/dev/null)"; code=$?
    case "$code" in
        0)  st_set _repo state=ok "msg=Connected to $REPO" checked="$now"; echo "Connected"; return 0 ;;
        10) st_set _repo state=uninit "msg=Repository not initialized: press I" checked="$now" ;;
        124) st_set _repo state=unreachable "msg=The repository did not answer in 60 s" checked="$now" ;;
        *)  st_set _repo state=error "msg=$(why_failed "$code" "$out")" checked="$now" ;;
    esac
    log "check failed ($code): $(st_get _repo msg)"
    st_get _repo msg
    return 1
}

cmd_init() {
    running && { echo "A transfer is in progress" >&2; return 1; }
    load_creds || { echo "$CRED_MSG"; return 1; }
    reachable || { echo "$CRED_MSG"; return 1; }
    local out code
    out="$(timeout 120 restic init 2>&1)"; code=$?
    if ((code != 0)); then
        log "init failed ($code): $out"
        grep -qi 'already' <<<"$out" && { echo "The repository already exists"; cmd_check >/dev/null; return 1; }
        why_failed "$code" "$out"; return 1
    fi
    log "repository initialized"
    cmd_check
}

cmd_snapshots() {
    local id="${1:-}"
    [[ -n "$id" && -n "$(field "$id" 1)" ]] || { echo "Unknown folder: $id" >&2; return 2; }
    load_creds || { echo "$CRED_MSG" >&2; return 1; }
    reachable || { echo "$CRED_MSG" >&2; return 1; }
    timeout 60 restic snapshots --json --no-lock --tag "$id"
}

# ── Parser de --json ──────────────────────────────────────
# restic escribe un JSON por línea; jq lo pasa a TSV y el bucle escribe el
# avance (<id>.progress, una vez por segundo con RESTIC_PROGRESS_FPS=1), los
# errores al log de la corrida y el resumen final a $SUMMARY.
JQ='fromjson? | if .message_type == "status" then
        ["S", ((.percent_done // 0) * 100 | floor), (.bytes_done // .bytes_restored // 0), (.total_bytes // 0),
         (.seconds_elapsed // 0), (.seconds_remaining // -1), (.files_done // .files_restored // 0),
         ((.current_files // [])[0] // "")] | @tsv
    elif .message_type == "summary" then
        ["E", (.snapshot_id // ""), (.files_new // .files_restored // 0), (.files_changed // 0),
         (.data_added // .bytes_restored // 0), (.total_files_processed // .total_files // 0),
         (.total_bytes_processed // .total_bytes // 0)] | @tsv
    elif .message_type == "error" then ["X", (.error.message // ""), (.item // "")] | @tsv
    elif .message_type == "exit_error" then ["F", (.message // "")] | @tsv
    else empty end'

parse() {
    local src="$1" progress="$2" runlog="$3" summary="$4" t a b c d e f g speed
    jq -rR --unbuffered "$JQ" | while IFS=$'\t' read -r t a b c d e f g; do
        case "$t" in
            S)  speed=0; ((d > 0)) && speed=$((b / d))
                printf 'pct=%s\ndone=%s\ntotal=%s\nspeed=%s\neta=%s\nfiles_done=%s\ncurrent=%s\n' \
                    "$a" "$b" "$c" "$speed" "$e" "$f" "${g#"$src"/}" > "$progress.tmp" && mv -f "$progress.tmp" "$progress" ;;
            E)  printf 'snap=%s\nnew=%s\nchanged=%s\nadded=%s\nfiles=%s\nbytes=%s\n' "$a" "$b" "$c" "$d" "$e" "$f" > "$summary" ;;
            X)  printf 'error: %s%s\n' "${b:+$b: }" "$a" >> "$runlog" ;;
            F)  printf '%s\n' "$a" >> "$runlog" ;;
        esac
    done
}

# Los errores de restic llegan por stderr también en JSON: se pasan a texto
# ("error: <ruta>: <mensaje>") para el log y para detectarlos al restaurar
errlog() {
    jq -rR --unbuffered '. as $l | try (fromjson | if .message_type == "error" then "error: \(.item // ""): \(.error.message // "")"
        elif .message_type == "exit_error" then (.message // "") else empty end) catch $l'
}

kvf() { awk -F= -v k="$2" '$1 == k { sub(/^[^=]*=/, ""); print; exit }' "$1" 2>/dev/null; }
human() { numfmt --to=iec --suffix=B "${1:-0}" 2>/dev/null || echo "${1:-0} B"; }

# ── Subida ────────────────────────────────────────────────

backup_one() {
    local id="$1" src excl pat
    src="$(field "$id" 4)"; excl="$(field "$id" 5)"
    local runlog="$STATE_DIR/$id.last.log" progress="$STATE_DIR/$id.progress" summary="$STATE_DIR/.$id.summary"
    : > "$runlog"; rm -f "$progress" "$summary"
    CUR_ID="$id"
    # Subir deja vieja una restauración pendiente de aplicar
    drop_pull "$id"; st_set "$id" pull_new= pull_changed= pull_removed= pull_snap=

    if [[ ! -d "$src" ]]; then
        st_set "$id" state=error "msg=Local folder not found: $src" finished="$(date +%s)"
        log "[$id] not found: $src"; return 1
    fi

    # Mismo significado que en Proton: con / es relativo a la raíz, si no es un nombre
    local args=(backup --json --tag "$id")
    # RESTIC_BACKUP_FORCE=1: relee todos los archivos en vez de confiar en tamaño/fecha del snapshot anterior
    [[ ${RESTIC_BACKUP_FORCE:-} == 1 ]] && args+=(--force)
    for pat in $excl; do
        if [[ "$pat" == */* ]]; then args+=(--exclude "$src/$pat"); else args+=(--exclude "$pat"); fi
    done
    st_set "$id" state=uploading "msg=Connecting to the repository" started="$(date +%s)" finished=
    log "[$id] backup $src"
    restic "${args[@]}" "$src" 2> >(errlog >> "$runlog") < /dev/null | parse "$src" "$progress" "$runlog" "$summary"
    local status=${PIPESTATUS[0]} now
    wait   # que errlog termine de escribir el log
    now=$(date +%s)

    # 3 = snapshot creado pero con archivos que no se pudieron leer
    if ((status != 0 && status != 3)) || [[ ! -s "$summary" ]]; then
        local why
        why="$(why_failed "$status" "$(cat "$runlog")")"
        st_set "$id" state=error "msg=$why" finished="$now"
        log "[$id] backup failed ($status): $why"
        rm -f "$summary"; return 1
    fi
    local snap new changed added files bytes msg
    snap="$(kvf "$summary" snap)"; new="$(kvf "$summary" new)"; changed="$(kvf "$summary" changed)"
    added="$(kvf "$summary" added)"; files="$(kvf "$summary" files)"; bytes="$(kvf "$summary" bytes)"
    rm -f "$summary"
    msg="$new new, $changed changed, $(human "$added") added"
    ((new == 0 && changed == 0)) && msg="No changes"
    if ((status == 3)); then
        st_set "$id" state=error "msg=Some files could not be read (see the log with l)" finished="$now" \
            last_ok="$now" last_files="$files" last_bytes="$bytes" last_snap="${snap:0:8}"
        log "[$id] snapshot ${snap:0:8} incomplete: $msg"
        return 1
    fi
    st_set "$id" state=ok "msg=$msg" finished="$now" last_ok="$now" last_files="$files" last_bytes="$bytes" \
        last_snap="${snap:0:8}"
    log "[$id] ok: snapshot ${snap:0:8}, $msg"
}

# ── Restaurar (snapshot → local, manual) ──────────────────

scan() {
    local src="$1" excl="$2" kind="$3" pat prune=()
    for pat in $excl; do
        if [[ "$pat" == */* ]]; then prune+=(-path "$src/$pat" -o); else prune+=(-name "$pat" -o); fi
    done
    if [[ "$kind" == d ]]; then
        find "$src" -mindepth 1 \( "${prune[@]}" -false \) -prune -o -type d -printf '%P\n'
    else
        find "$src" -mindepth 1 \( "${prune[@]}" -false \) -prune -o -type f -printf '%P\n'
    fi | LC_ALL=C sort
}

drop_pull() {
    rm -rf "${PULL_ROOT:?}/$1" "$STATE_DIR/$1.plan"
}

# Plan para dejar $src igual a $got: N nuevo, R distinto, X sobra en local,
# M carpeta a crear, E carpeta local que no está (se borra solo si quedó vacía)
make_plan() {
    local src="$1" got="$2" excl="$3" lf rf ld rd p
    lf="$(mktemp "$STATE_DIR/.lf.XXXXXX")"; rf="$(mktemp "$STATE_DIR/.rf.XXXXXX")"
    ld="$(mktemp "$STATE_DIR/.ld.XXXXXX")"; rd="$(mktemp "$STATE_DIR/.rd.XXXXXX")"
    scan "$src" "$excl" f > "$lf"; scan "$got" "$excl" f > "$rf"
    scan "$src" "$excl" d > "$ld"; scan "$got" "$excl" d > "$rd"
    LC_ALL=C comm -13 "$ld" "$rd" | sed 's/^/M\t/'
    LC_ALL=C comm -13 "$lf" "$rf" | sed 's/^/N\t/'
    LC_ALL=C comm -12 "$lf" "$rf" | while IFS= read -r p; do
        cmp -s "$src/$p" "$got/$p" || printf 'R\t%s\n' "$p"
    done
    LC_ALL=C comm -23 "$lf" "$rf" | sed 's/^/X\t/'
    LC_ALL=C comm -23 "$ld" "$rd" | sed 's/^/E\t/'
    rm -f "$lf" "$rf" "$ld" "$rd"
}

plan_count() { grep -c "^$1"$'\t' "$2" 2>/dev/null; }

restore_one() {
    local id="$1" snap="${2:-latest}" src excl
    src="$(field "$id" 4)"; excl="$(field "$id" 5)"
    local pull="$PULL_ROOT/$id" plan="$STATE_DIR/$id.plan"
    local runlog="$STATE_DIR/$id.last.log" progress="$STATE_DIR/$id.progress" summary="$STATE_DIR/.$id.summary"
    : > "$runlog"; rm -f "$progress" "$summary"
    CUR_ID="$id"; CUR_PULL="$pull"
    drop_pull "$id"
    st_set "$id" pull_new= pull_changed= pull_removed= pull_snap=

    if [[ ! -d "$src" ]]; then
        st_set "$id" state=error "msg=Local folder not found: $src" finished="$(date +%s)"
        log "[$id] not found: $src"; return 1
    fi

    st_set "$id" state=downloading "msg=Restoring snapshot $snap" started="$(date +%s)" finished=
    log "[$id] restore $snap of $src"
    mkdir -p "$pull"
    local args=(restore --json --target "$pull")
    [[ "$snap" == latest ]] && args+=(--tag "$id" --path "$src")
    restic "${args[@]}" "$snap:$src" 2> >(errlog >> "$runlog") < /dev/null | parse "$pull" "$progress" "$runlog" "$summary"
    local status=${PIPESTATUS[0]} why
    wait   # que errlog termine de escribir el log
    rm -f "$summary"

    # Una restauración incompleta no se aplica: lo que faltara se tomaría como "sobra en local"
    if ((status != 0)) || grep -q '^error: ' "$runlog"; then
        why="$(why_failed "$status" "$(cat "$runlog")")"
        grep -q '^error: ' "$runlog" && why="$(grep -c '^error: ' "$runlog") files failed to restore (see the log with l)"
        st_set "$id" state=error "msg=$why" finished="$(date +%s)"
        log "[$id] restore failed ($status): $why"
        drop_pull "$id"; return 1
    fi
    if [[ -z "$(find "$pull" -mindepth 1 -print -quit)" ]]; then
        st_set "$id" state=error "msg=The snapshot is empty: nothing to restore" finished="$(date +%s)"
        log "[$id] restore skipped: empty snapshot"; drop_pull "$id"; return 1
    fi

    st_set "$id" state=planning "msg=Comparing with the local folder"
    make_plan "$src" "$pull" "$excl" > "$plan"
    local n r x now
    n=$(plan_count N "$plan"); r=$(plan_count R "$plan"); x=$(plan_count X "$plan"); now=$(date +%s)
    if ((n + r + x == 0)); then
        drop_pull "$id"
        st_set "$id" state=ok "msg=Already identical to snapshot $snap" finished="$now"
        log "[$id] restore: already identical"
        return 0
    fi
    st_set "$id" state=review "msg=$n new, $r changed, $x to remove: press D to review and apply" \
        finished="$now" pull_new="$n" pull_changed="$r" pull_removed="$x" pull_snap="$snap"
    log "[$id] restore ready ($snap): $n new, $r changed, $x to remove"
}

to_trash() {
    mkdir -p "$3/$(dirname "$2")" && mv -f "$1/$2" "$3/$2"
}

apply_one() {
    local id="$1" src excl
    src="$(field "$id" 4)"; excl="$(field "$id" 5)"
    local got="$PULL_ROOT/$id" plan="$STATE_DIR/$id.plan"
    CUR_ID="$id"

    if [[ "$(st_get "$id" state)" != review || ! -d "$got" ]]; then
        st_set "$id" state=error "msg=Nothing to apply: press D to restore first" finished="$(date +%s)"
        log "[$id] apply: nothing to apply"; return 1
    fi
    if [[ ! -d "$src" ]]; then
        st_set "$id" state=error "msg=Local folder not found: $src" finished="$(date +%s)"
        log "[$id] not found: $src"; return 1
    fi

    st_set "$id" state=applying "msg=Applying the restore" started="$(date +%s)" finished=
    make_plan "$src" "$got" "$excl" > "$plan"
    local trash t p dir tmp n=0 r=0 x=0 bad=0
    trash="$TRASH_ROOT/$id/$(date +%F_%H%M%S)"
    while IFS=$'\t' read -r t p; do
        case "$t" in
            M) mkdir -p "$src/$p" || bad=$((bad + 1)) ;;
            N|R)
                # Temporal al lado + mv: inode nuevo (un script que corre no se rompe).
                # restic guarda permisos y fechas: se copian con -p
                dir="$(dirname "$src/$p")"; tmp="$dir/.zb-pull.$$.${p##*/}"
                if ! { mkdir -p "$dir" && cp -p "$got/$p" "$tmp"; }; then
                    rm -f "$tmp"; bad=$((bad + 1)); log "[$id] apply: could not copy $p"; continue
                fi
                if [[ "$t" == R ]] && ! to_trash "$src" "$p" "$trash"; then
                    rm -f "$tmp"; bad=$((bad + 1)); log "[$id] apply: could not move $p to the trash"; continue
                fi
                if mv -f "$tmp" "$src/$p"; then
                    [[ "$t" == R ]] && r=$((r + 1)) || n=$((n + 1))
                else
                    rm -f "$tmp"; bad=$((bad + 1)); log "[$id] apply: could not write $p"
                fi
                ;;
            X)
                if to_trash "$src" "$p" "$trash"; then x=$((x + 1))
                else bad=$((bad + 1)); log "[$id] apply: could not move $p to the trash"; fi
                ;;
        esac
    done < "$plan"
    grep $'^E\t' "$plan" | cut -f2- | LC_ALL=C sort -r | while IFS= read -r p; do
        rmdir "$src/$p" 2>/dev/null
    done
    rmdir "$trash" 2>/dev/null
    drop_pull "$id"

    local now msg
    now=$(date +%s)
    msg="$n new, $r replaced, $x moved to the local trash"
    if ((bad > 0)); then
        st_set "$id" state=error "msg=$bad items could not be applied (see the log with l)" finished="$now" \
            pull_new= pull_changed= pull_removed= pull_snap=
        log "[$id] apply finished with $bad errors: $msg"
        return 1
    fi
    st_set "$id" state=ok "msg=Restored: $msg" finished="$now" pull_new= pull_changed= pull_removed= pull_snap=
    log "[$id] ok: restored, $msg"
    ((r + x > 0)) && log "[$id] local trash: $trash"
}

# ── Comandos ──────────────────────────────────────────────

cmd_run() {
    local mode=up snap=""
    case "${1:-}" in --restore) mode=restore; snap="${3:-latest}"; set -- "$2" ;; --apply) mode=apply; shift ;; esac
    local ids=("$@") id ok=0 bad=0 names=()
    ((${#ids[@]})) || mapfile -t ids < <(all_ids)
    exec 9>"$STATE_DIR/lock"
    flock -n 9 || { echo "A transfer is already in progress" >&2; exit 1; }
    echo $$ > "$PIDFILE"
    CUR_ID=""; CUR_PULL=""
    if [[ "$mode" == apply ]]; then
        trap '' TERM INT
    else
        trap 'trap - TERM INT; [[ -n "$CUR_ID" ]] && st_set "$CUR_ID" state=cancelled "msg=Cancelled" finished="$(date +%s)";
              for i in "${ids[@]}"; do [[ "$(st_get "$i" state)" == queued ]] && st_set "$i" state=idle msg=; done;
              [[ -n "$CUR_PULL" ]] && rm -rf "$CUR_PULL";
              rm -f "$PIDFILE"; log "cancelled"; exit 130' TERM INT
    fi
    log "start ($mode): ${ids[*]}"
    # Sin credenciales o sin red no tiene sentido intentar carpeta por carpeta
    if [[ "$mode" != apply ]] && ! { load_creds && reachable; }; then
        for id in "${ids[@]}"; do st_set "$id" state=error "msg=$CRED_MSG" finished="$(date +%s)"; done
        log "aborted: $CRED_MSG"; rm -f "$PIDFILE"
        notify-send -u critical -a "Restic Backup" "Backup not started" "$CRED_MSG" 2>/dev/null
        exit 1
    fi
    for id in "${ids[@]}"; do
        case "$mode" in
            up)      backup_one "$id" ;;
            restore) restore_one "$id" "$snap" ;;
            apply)   apply_one "$id" ;;
        esac && ok=$((ok + 1)) || { bad=$((bad + 1)); names+=("$(field "$id" 3)"); }
    done
    rm -f "$PIDFILE"
    local title body
    case "$mode:$((bad > 0))" in
        up:1)      title="Backup finished with errors"; body="Failed: ${names[*]}" ;;
        up:0)      title="Backup complete"; body="$ok folder(s) saved to the repository" ;;
        restore:1) title="Restore failed"; body="${names[*]}: $(st_get "${ids[0]}" msg)" ;;
        restore:0) title="Restore ready"; body="$(field "${ids[0]}" 3): $(st_get "${ids[0]}" msg)" ;;
        apply:1)   title="Restore applied with errors"; body="${names[*]}: $(st_get "${ids[0]}" msg)" ;;
        apply:0)   title="Restore applied"; body="$(field "${ids[0]}" 3) now matches the snapshot" ;;
    esac
    local urg=()
    ((bad)) && urg=(-u critical)
    notify-send "${urg[@]}" -a "Restic Backup" "$title" "$body" 2>/dev/null
}

cmd_start() {
    running && { echo "A transfer is already in progress" >&2; exit 1; }
    local ids=("$@") id
    ((${#ids[@]})) || mapfile -t ids < <(all_ids)
    for id in "${ids[@]}"; do st_set "$id" state=queued "msg=Queued"; rm -f "$STATE_DIR/$id.progress"; done
    setsid -f bash "$SELF" run "${ids[@]}" >>"$LOG" 2>&1 < /dev/null
}

cmd_one() {
    local mode="$1" id="${2:-}" snap="${3:-latest}"
    [[ -n "$id" && -n "$(field "$id" 1)" ]] || { echo "Unknown folder: $id" >&2; exit 2; }
    running && { echo "A transfer is already in progress" >&2; exit 1; }
    if [[ "$mode" == --apply ]]; then
        [[ "$(st_get "$id" state)" == review ]] || { echo "Nothing to apply for $id" >&2; exit 1; }
        setsid -f bash "$SELF" run --apply "$id" >>"$LOG" 2>&1 < /dev/null
    else
        st_set "$id" state=queued "msg=Queued"; rm -f "$STATE_DIR/$id.progress"
        setsid -f bash "$SELF" run --restore "$id" "$snap" >>"$LOG" 2>&1 < /dev/null
    fi
}

cmd_discard() {
    local id="${1:-}"
    [[ -n "$id" && -n "$(field "$id" 1)" ]] || { echo "Unknown folder: $id" >&2; exit 2; }
    running && { echo "A transfer is already in progress" >&2; exit 1; }
    drop_pull "$id"
    st_set "$id" state=idle "msg=Restore discarded" pull_new= pull_changed= pull_removed= pull_snap=
    log "[$id] restore discarded"
}

cmd_cancel() {
    local pid
    running || return 0
    pid="$(cat "$PIDFILE")"
    # El runner es líder de su grupo (setsid): se corta junto con restic
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid"
}

case "${1:-}" in
    run)       shift; cmd_run "$@" ;;
    start)     shift; cmd_start "$@" ;;
    restore)   cmd_one --restore "${2:-}" "${3:-latest}" ;;
    apply)     cmd_one --apply "${2:-}" ;;
    discard)   cmd_discard "${2:-}" ;;
    cancel)    cmd_cancel ;;
    running)   running ;;
    check)     cmd_check ;;
    init)      cmd_init ;;
    snapshots) cmd_snapshots "${2:-}" ;;
    *) echo "Usage: $(basename "$0") start|run [id...] | restore <id> [snap] | apply|discard <id> | cancel | running | check | init | snapshots <id>" >&2; exit 2 ;;
esac
