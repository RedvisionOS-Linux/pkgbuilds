# Redvision OS — пакеты и PKGBUILD

Здесь собраны PKGBUILD'ы всех собственных пакетов Redvision OS. Каждый пуш в `main` запускает
GitHub Actions (`.github/workflows/build.yml`), который собирает новые и обновлённые пакеты,
удаляет устаревшие версии из репозитория и публикует обновлённую базу в репозиторий
[`RedvisionOS-Linux/repo`](https://github.com/RedvisionOS-Linux/repo).

## Пакеты

| Пакет | Описание | Исходники |
| :--- | :--- | :--- |
| `redvision-branding` | Обои RedWay/RedNya, темы Plasma (look-and-feel), оформление окон Aurorae, цветовая схема, логотип | `redvision-branding/src/` |
| `redvision-os-release` | Файл `/usr/lib/os-release` (через install-скрипт и alpm-хук), ASCII-арт и конфиг fastfetch | `redvision-os-release/` |
| `redvision-settings` | Настройки Plasma по умолчанию (`skel.tar.gz`), хук обновления кэша меню, промпт Starship в `/etc/profile.d` | `redvision-settings/` |
| `redvision-plasmoids` | Плазмоиды в стиле Windows 11: `win11start`, `win11tray`, `win11volume`, `win11clock` и др. | `redvision-plasmoids/plasmoids/` |
| `redvision-installer` | Графический установщик системы (Python + PyQt6) | `redvision-installer/src/` |
| `redvision-oobe` | Мастер первичной настройки после установки (Python + PyQt6) | `redvision-oobe/src/` |
| `redvision-store` | Графический менеджер пакетов (Pacman, AUR, Flatpak) | `redvision-store/src/` |
| `redvision-downloader` | Загрузчик ISO и запись загрузочной USB-флешки (также собирается для Windows) | `redvision-downloader/src/` |
| `redvision-grub-theme` | Тёмная красно-графическая тема GRUB2 (генерируется скриптом) | `redvision-grub-theme/src/` |
| `klassy` | Форк оформления окон Klassy для Redvision OS (фиксированный коммит) | `https://github.com/RedvisionOS-Linux/klassy` |

## Как собрать пакет локально

Требуется Arch Linux (или контейнер `archlinux:latest`) с `base-devel`:

```bash
cd <пакет>
BUILDDIR=/tmp/makepkg-build makepkg --syncdeps --needed --noconfirm --cleanbuild
```

- `BUILDDIR` обязателен: в этом репозитории каталоги `src/` содержат настоящие исходники пакетов,
  и без `BUILDDIR` makepkg создаст собственный `src/` рядом с ними.
- Пакеты с исходниками в `src/` (и `redvision-plasmoids` с `plasmoids/`) используют `source=()`
  и устанавливают файлы прямо из `$startdir/...`: makepkg не умеет ссылаться на локальные
  источники во вложенных каталогах.
- SHA-256 контрольные суммы обязательны для всех пакетов с непустым `source=()`
  (`redvision-os-release`, `redvision-settings`, `klassy` — для VCS-источника `SKIP`).

## Как выпустить обновление пакета

1. Внесите изменения в исходники/`PKGBUILD`.
2. Увеличьте `pkgrel` (или `pkgver` и сбросьте `pkgrel` в 1) — workflow пересобирает пакет,
   только если файла с новым именем ещё нет в `repo/x86_64`.
3. Если менялись файлы из `source=()`, обновите соответствующие `sha256sums`.
4. Закоммитьте и отправьте изменения в `main`. Workflow:
   - собирает пакеты через `makepkg --syncdeps` (зависимости проверяются и ставятся в контейнер);
   - при ошибке сборки любого пакета завершается с ошибкой и **не** обновляет репозиторий;
   - удаляет из `repo/x86_64` старые версии пакетов и пакеты, которых больше нет в `pkgbuilds`;
   - пересобирает `redvision.db`/`redvision.files` через `repo-add` и пушит изменения в `repo`.

После успешного обновления `repo` можно пересобрать ISO:
Actions → **Build Redvision OS ISO** → Run workflow в репозитории [`iso`](https://github.com/RedvisionOS-Linux/iso).

## Структура

```
<пакет>/PKGBUILD          — рецепт сборки
<пакет>/src/...           — исходники (не игнорируются git, см. .gitignore)
redvision-settings/skel.tar.gz — профиль пользователя по умолчанию
.github/workflows/build.yml    — сборка пакетов и обновление repo
```

## Лицензии

Пакеты распространяются под лицензиями, указанными в их `PKGBUILD` (в основном GPL-3.0-or-later и MIT).
