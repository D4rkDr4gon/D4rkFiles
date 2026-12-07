# Estructura del repositorio

```
.
├── install.sh              Instalador (ver installation.md)
├── install/
│   ├── lib/common.sh       Utilidades: logging, dry-run, backups, enlaces
│   ├── steps/              Una etapa por archivo (preflight, packages, configure, links…)
│   └── packages/           Listas de paquetes por grupo
├── manifest/links.tsv      Qué se enlaza dónde (lo usan install.sh y el doctor)
├── config/                 Configs de cada app → ~/.config/<app>
├── home/zsh/               zshrc + módulos → ~/.zshrc
├── system/                 Lo que requiere root o systemd: sddm/, sessions/ (hyprland.desktop → sesión "Hyprland (dotfiles)"), systemd-user/, networkmanager/
├── scripts/                Herramientas (theme-switch, doctor, update, lock-screen…)
│   ├── lib/                env.sh (entorno) y theme.sh (motor de temas)
│   └── wayland/            wayvnc-toggle, notif-jump (click del medio en notificaciones)
├── tools/                  TUIs en Python (base común dtui.py, Settings, atajos, VPN, modos, webapps, portapapeles, agentes)
│   └── gui/                Backend del modo GUI (bridge, secciones, rootd); el QML está en config/quickshell/ (ver gui.md)
├── skills/d4rkfiles/       Skill de IA para Claude Code y opencode (la statusline va en config/claude/)
├── themes/                 theme.json + preview.png por tema; templates/ = apps externas (Firefox, HyprFM, cliamp)
├── assets/                 banner-art.txt, dragon.txt y wallpapers/ (generados por gen-assets.sh)
├── docs/                   Esta documentación (fuente de la wiki; docs/wiki/ = portada y menú)
├── user.conf.example       Plantilla de tu configuración por usuario
├── modes.conf.example      Ejemplo de modos de escritorio
├── webapps.conf.example    Ejemplo de webapps
├── ntfy.json.example       Ejemplo de la config del cliente de ntfy (notificaciones push)
└── .github/workflows/      CI
```

## Dónde va cada cosa

| Necesitás… | Editá |
|---|---|
| Un atajo de Hyprland | `config/hypr/hyprland.lua` (o tu `~/.config/dotfiles/hypr/*.conf` / `*.lua`) |
| Colores o forma de un tema | `themes/<tema>/theme.json` |
| Cómo se ve una app | su `*.tpl` en `config/<app>/` |
| Un paquete | `install/packages/*.txt` |
| Un enlace nuevo | `manifest/links.tsv` |
| Lo que sabe la skill de IA | `skills/d4rkfiles/SKILL.md` y `references/` |
| Lo tuyo (nombre, apps, teclado) | `~/.config/dotfiles/user.conf` |

## Archivos generados

Los archivos que dependen del tema o del usuario se generan desde una plantilla `.tpl`
y **no se versionan** (están en `.gitignore`). Ejemplos: `config/kitty/colors.conf`,
`config/waybar/style.css`, `config/hypr/theme.lua`, `config/hypr/env.lua`,
`config/dunst/dunstrc`, `system/sddm/dotfiles-ascii/Main.qml`.

Si un archivo que querés editar tiene un `.tpl` al lado, **editá el `.tpl`**.

## Rutas y estado (fuera del repo)

| Ruta | Contenido |
|---|---|
| `~/.local/share/dotfiles` | Symlink al repo (lo crea el instalador) |
| `~/.config/dotfiles/` | Tu `user.conf`, `ui.conf` (modo TUI/GUI), `local.zsh`, `hypr/*.conf`, `webapps.conf`, `modes.conf`, `vpn/`, config de wayvnc |
| `~/.local/state/dotfiles/` | Tema activo (`current_theme.json`), backups, logs, estado de No molestar y del modo de escritorio |
| `~/.local/share/backgrounds/` | Tus wallpapers |
