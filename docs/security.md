# Seguridad y datos personales

Este repo está pensado para ser **público y reutilizable**: no contiene credenciales,
rutas de usuario, nombres ni datos de una máquina concreta.

## Qué nunca se versiona

- Tokens, claves, contraseñas, certificados, perfiles VPN, configuración de servicios con
  autenticación (`.gitignore` bloquea `*.pem`, `*.key`, `*.ovpn`, `*.wg.conf`, `.env*`,
  `refresh_token`, `wayvnc/config`…).
- Tu `user.conf`, `local.zsh` y overrides de Hyprland (viven en `~/.config/dotfiles/`).
- Credenciales de ntfy: el token o la contraseña viven solo en `~/.config/ntfy/client.yml` (600, lo genera
  Settings); `~/.config/dotfiles/ntfy.json` no tiene secretos y Settings nunca los muestra ([ntfy.md](ntfy.md)).
- Estado de aplicaciones (bases de datos, sesiones, caches).
- Archivos generados desde plantillas.

## Dónde van tus credenciales

| Qué | Dónde |
|---|---|
| Password de wayvnc | `~/.config/dotfiles/wayvnc/config` (permisos 600; lo crea `wayvnc-toggle.sh init`) |
| API keys (opencode, MCP…) | Variables de entorno (`{env:MI_API_KEY}` en `opencode.jsonc`), en tu `~/.zshenv` |
| VPN | Perfiles en NetworkManager (`nmcli`); los archivos a importar, en `~/.config/dotfiles/vpn/` (nunca se versionan) |

## Cómo se verifica

- `scripts/dotfiles-doctor.sh repo`: busca archivos con nombre de secreto, patrones de
  credenciales conocidos, rutas absolutas de usuario y archivos versionados que `.gitignore`
  excluye.
- El CI corre las mismas comprobaciones en cada push (`.github/workflows/ci.yml`).

## Si se te cuela un secreto

1. **Revocá o rotá la credencial primero** (borrar el commit no alcanza: forks y clones la conservan).
2. `git rm --cached <archivo>` y agregalo a `.gitignore`.
3. Reescribí el historial (`git filter-repo --invert-paths --path <archivo>`) y forzá el push.
4. Si el repo fue público, asumí que la credencial ya estuvo expuesta.

## Cosas que el instalador NO toca sin preguntar

`/etc/pam.d/*` (el PAM de huella de SDDM es opt-in: `setup-sddm-theme.sh --with-fingerprint-pam`),
`/etc/sddm.conf.d`, `/usr/share/wayland-sessions`, tu shell por defecto y los servicios
opcionales (Ollama, webapps). Las zonas de red ([netguard.md](netguard.md)) son opcionales: netguard solo se instala con `--with-netguard`, si lo
aceptás en la etapa `optional` o desde Settings, y su helper con root y su policy de polkit los pone su propio setup, con sudo.
