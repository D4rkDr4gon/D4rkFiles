#!/usr/bin/env bash
# install-lab-ip-guard.sh — instala (o saca) el dispatcher de NetworkManager lab-ip-guard (usa sudo).
#
# Uso:
#   install-lab-ip-guard.sh            instala el dispatcher; el conf solo si todavía no existe
#   install-lab-ip-guard.sh --conf F   instala además F como /etc/NetworkManager/lab-ip-guard.conf (pisa el actual)
#   install-lab-ip-guard.sh --remove   saca el dispatcher y el conf
#   install-lab-ip-guard.sh --check IF lo corre ya sobre la interfaz IF, sin reconectar
#
# NetworkManager exige que los dispatchers sean de root: por eso se copia en vez de enlazar. Tras editar el script
# o el conf hay que volver a instalarlos. Doc: docs/netguard.md ("IP fuera del rango de tu red propia").
set -euo pipefail

SRC="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)/system/networkmanager"
DISPATCHER=/etc/NetworkManager/dispatcher.d/50-lab-ip-guard
CONF=/etc/NetworkManager/lab-ip-guard.conf

case "${1:-}" in
    --remove)
        sudo rm -fv "$DISPATCHER" "$CONF"
        ;;
    --check)
        [[ -n "${2:-}" ]] || { echo "Uso: $0 --check <interfaz>" >&2; exit 2; }
        sudo "$DISPATCHER" "$2" check
        ;;
    ""|--conf)
        command -v arping >/dev/null || echo "Aviso: falta arping (paquete iputils): sin él el guard no puede probar IPs libres" >&2
        sudo install -Dm755 "$SRC/lab-ip-guard" "$DISPATCHER"
        if [[ "${1:-}" == --conf ]]; then
            [[ -r "${2:-}" ]] || { echo "No se puede leer el conf: ${2:-}" >&2; exit 2; }
            sudo install -Dm644 "$2" "$CONF"
        elif [[ ! -e "$CONF" ]]; then
            sudo install -Dm644 "$SRC/lab-ip-guard.conf.example" "$CONF"
            echo "Se instaló la plantilla en $CONF: editala (subnet y reserved) y volvé a correr este script."
        fi
        echo "Dispatcher instalado en $DISPATCHER"
        ;;
    *)
        echo "Uso: $0 [--conf archivo | --remove | --check <interfaz>]" >&2
        exit 2
        ;;
esac
