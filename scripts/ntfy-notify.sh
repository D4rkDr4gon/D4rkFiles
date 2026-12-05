#!/usr/bin/env bash
# ntfy-notify.sh — comando de ntfy-client para cada mensaje (lo escribe en client.yml
# tools/ntfy_conf.py). Muestra el mensaje en dunst (appname "ntfy") traduciendo la
# prioridad de ntfy a urgencia de notify-send, para que las alertas se distingan de las noticias.
#
#   ntfy-notify.sh <modo> [nombre]
#     modo:   high   → high/urgent = critical, min/low = low, default = normal
#             urgent → solo urgent = critical, min/low = low
#             off    → todo normal (como antes)
#     nombre: título si el mensaje no trae uno (si no, el topic)
#
# ntfy pasa el mensaje en variables de entorno: NTFY_TOPIC, NTFY_TITLE, NTFY_MESSAGE,
# NTFY_PRIORITY (1=min … 5=urgent), NTFY_TAGS (separados por coma).
# En dunst: appname = "ntfy", y la categoría es "ntfy.<prioridad>" (ej. ntfy.urgent) para reglas.

mode="${1:-high}"
label="${2:-}"
prio="${NTFY_PRIORITY:-3}"
case "$prio" in 1|2|3|4|5) ;; *) prio=3 ;; esac
names=(_ min low default high urgent)

urgency=normal
if [[ "$mode" != off ]]; then
    case "$prio" in
        1|2) urgency=low ;;
        4)   [[ "$mode" == high ]] && urgency=critical ;;
        5)   urgency=critical ;;
    esac
fi

title="${NTFY_TITLE:-${label:-$NTFY_TOPIC}}"
exec notify-send -a ntfy -u "$urgency" -c "ntfy.${names[$prio]}" \
    -h "string:x-ntfy-topic:${NTFY_TOPIC:-}" -- "$title" "${NTFY_MESSAGE:-}"
