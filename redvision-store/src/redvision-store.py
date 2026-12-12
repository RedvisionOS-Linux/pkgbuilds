#!/usr/bin/env python3
import sys, os, json, subprocess, urllib.request, urllib.parse
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QToolButton, QStackedWidget, QLineEdit, QScrollArea,
    QGridLayout, QFrame, QComboBox, QMessageBox
)
from PyQt6.QtGui import QIcon, QPainter, QPixmap, QPen, QColor
from PyQt6.QtCore import Qt, QSize, QThread, pyqtSignal

QSS_MS_STORE = """
QMainWindow, QWidget#MainBg { background-color: #141414; border: 1px solid #2E2E2E; color: #F5F5F5; font-family: 'Segoe UI', 'JetBrainsMono Nerd Font', sans-serif; font-size: 13px; }
QFrame#NavRail { background-color: #1C1C1C; border-right: 1px solid #2A2A2A; }
QToolButton#RailBtn { background-color: transparent; border: none; border-radius: 8px; padding: 10px 6px; color: #AAAAAA; font-size: 11px; }
QToolButton#RailBtn:hover { background-color: #2A2A2A; color: #FFFFFF; }
QToolButton#RailBtnActive { background-color: rgba(255, 44, 44, 0.18); border-left: 3px solid #FF2C2C; border-radius: 8px; padding: 10px 6px; color: #FFFFFF; font-weight: bold; font-size: 11px; }
QLineEdit#SearchBar { background-color: #222222; border: 1px solid #353535; border-bottom: 2px solid #555555; border-radius: 16px; padding: 7px 16px; color: #FFFFFF; font-size: 13px; }
QLineEdit#SearchBar:focus { border-bottom: 2px solid #FF2C2C; background-color: #262626; }
QFrame#HeroBanner { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3A0D0D, stop:0.6 #1E1414, stop:1 #181818); border: 1px solid #4A1C1C; border-radius: 14px; }
QFrame#AppCard { background-color: #1E1E1E; border: 1px solid #2C2C2C; border-radius: 10px; }
QFrame#AppCard:hover { background-color: #252525; border: 1px solid #FF2C2C; }
QLabel#BadgePacman { background-color: #1E3A5F; color: #66B2FF; border-radius: 4px; padding: 2px 6px; font-size: 10px; font-weight: bold; }
QLabel#BadgeAUR { background-color: #3D2B1F; color: #FFB366; border-radius: 4px; padding: 2px 6px; font-size: 10px; font-weight: bold; }
QLabel#BadgeFlatpak { background-color: #1F3D2B; color: #66FF99; border-radius: 4px; padding: 2px 6px; font-size: 10px; font-weight: bold; }
QPushButton#InstallBtn { background-color: #FF2C2C; border: none; border-radius: 6px; padding: 6px 14px; color: #FFFFFF; font-weight: bold; }
QPushButton#InstallBtn:hover { background-color: #E02222; }
QPushButton#SecondaryBtn { background-color: #2B2B2B; border: 1px solid #3D3D3D; border-radius: 6px; padding: 6px 14px; color: #FFFFFF; }
QPushButton#SecondaryBtn:hover { background-color: #383838; }
"""

FEATURED_APPS = [
    {"name": "Steam", "pkg": "steam", "src": "Pacman", "cat": "Игры", "desc": "Крупнейшая игровая платформа и Proton для Linux"},
    {"name": "Discord", "pkg": "discord", "src": "Pacman", "cat": "Общение", "desc": "Голосовой и текстовый чат для геймеров"},
    {"name": "Telegram Desktop", "pkg": "telegram-desktop", "src": "Pacman", "cat": "Общение", "desc": "Быстрый мессенджер с облачной синхронизацией"},
    {"name": "OBS Studio", "pkg": "obs-studio", "src": "Pacman", "cat": "Медиа", "desc": "Запись экрана и стриминг с аппаратным кодированием"},
    {"name": "Heroic Games", "pkg": "heroic-games-launcher-bin", "src": "AUR", "cat": "Игры", "desc": "Лаунчер для Epic Games, GOG и Amazon Games"},
    {"name": "PortProton", "pkg": "portproton", "src": "AUR", "cat": "Игры", "desc": "Запуск Windows-игр и лаунчеров в один клик"},
    {"name": "VLC Media Player", "pkg": "vlc", "src": "Pacman", "cat": "Медиа", "desc": "Универсальный видео- и аудиоплеер"},
    {"name": "GIMP", "pkg": "gimp", "src": "Pacman", "cat": "Графика", "desc": "Мощный редактор растровой графики"},
    {"name": "Spotify", "pkg": "com.spotify.Client", "src": "Flatpak", "cat": "Медиа", "desc": "Стриминг музыки и подкастов"},
]

class SearchWorker(QThread):
    results_ready = pyqtSignal(list)

    def __init__(self, query, source_filter):
        super().__init__()
        self.query = query.strip()
        self.source_filter = source_filter

    def run(self):
        items = []
        if not self.query:
            self.results_ready.emit(items)
            return

        if self.source_filter in ("Все", "Pacman"):
            try:
                out = subprocess.check_output(["pacman", "-Ss", self.query], text=True, stderr=subprocess.DEVNULL)
                lines = out.splitlines()
                for i in range(0, len(lines) - 1, 2):
                    header, desc = lines[i], lines[i + 1].strip()
                    if "/" in header:
                        pkg_name = header.split("/")[1].split()[0]
                        items.append({"name": pkg_name, "pkg": pkg_name, "src": "Pacman", "desc": desc})
                    if len(items) >= 150:
                        break
            except Exception:
                pass

        if self.source_filter in ("Все", "AUR"):
            try:
                url = "https://archlinux.org" + urllib.parse.quote(self.query)
                req = urllib.request.Request(url, headers={"User-Agent": "RedvisionStore/1.0"})
                data = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
                for r in data.get("results", [])[:150]:
                    items.append({
                        "name": r.get("Name", ""),
                        "pkg": r.get("Name", ""),
                        "src": "AUR",
                        "desc": r.get("Description") or "Пакет из пользовательского репозитория AUR"
                    })
            except Exception as e:
                items.append({"name": "Ошибка AUR", "pkg": "", "src": "AUR", "desc": str(e)})

        if self.source_filter in ("Все", "Flatpak"):
            try:
                out = subprocess.check_output(["flatpak", "search", "--columns=name,application,description", self.query], text=True, stderr=subprocess.DEVNULL)
                for line in out.splitlines()[:100]:
                    parts = line.split("\t")
                    if len(parts) >= 2:
                        items.append({
                            "name": parts[0].strip(),
                            "pkg": parts[1].strip(),
                            "src": "Flatpak",
                            "desc": parts[2].strip() if len(parts) > 2 else "Приложение Flatpak"
                        })
            except Exception:
                pass

        self.results_ready.emit(items)

class RedvisionStore(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Redvision Store")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.resize(1060, 680)
        self._drag_pos = None

        cw = QWidget()
        cw.setObjectName("MainBg")
        self.setCentralWidget(cw)
        root = QHBoxLayout(cw)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Левая панель навигации в стиле Microsoft Store (Navigation Rail)
        rail = QFrame()
        rail.setObjectName("NavRail")
        rail.setFixedWidth(92)
        rl = QVBoxLayout(rail)
        rl.setContentsMargins(8, 16, 8, 16)
        rl.setSpacing(8)

        self.rail_btns = []
        for idx, (icon_name, label) in enumerate([
            ("go-home", "Главная"),
            ("applications-games", "Игры"),
            ("edit-find", "Поиск"),
            ("folder-download", "Библиотека")
        ]):
            btn = QToolButton()
            btn.setText(label)
            btn.setIcon(QIcon.fromTheme(icon_name))
            btn.setIconSize(QSize(22, 22))
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setFixedSize(78, 62)
            btn.setObjectName("RailBtn")
            btn.clicked.connect(lambda _, i=idx: self.switch_tab(i))
            rl.addWidget(btn)
            self.rail_btns.append(btn)
        rl.addStretch()
        root.addWidget(rail)

        # Правая рабочая область
        main_area = QWidget()
        ml = QVBoxLayout(main_area)
        ml.setContentsMargins(24, 8, 16, 16)
        ml.setSpacing(12)

        # Кастомный тайтлбар в стиле Windows 11 / Redvision OS
        titlebar = QHBoxLayout()
        titlebar.setContentsMargins(0, 0, 0, 4)
        titlebar.setSpacing(4)
        app_ico = QLabel()
        app_ico.setPixmap(QIcon.fromTheme("redvision-logo", QIcon.fromTheme("system-software-install")).pixmap(18, 18))
        titlebar.addWidget(app_ico)
        tb_lbl = QLabel("  Redvision Store")
        tb_lbl.setStyleSheet("color: #CCCCCC; font-size: 12px; font-weight: bold;")
        titlebar.addWidget(tb_lbl)
        titlebar.addStretch()

        for kind, is_close, fn in [
            ("min", False, self.showMinimized),
            ("max", False, lambda: self.showNormal() if self.isMaximized() else self.showMaximized()),
            ("close", True, self.close)
        ]:
            b = QPushButton()
            b.setIcon(self.make_tb_icon(kind))
            b.setIconSize(QSize(14, 14))
            b.setFixedSize(38, 28)
            hover_bg = "#E81123" if is_close else "#2B2B2B"
            b.setStyleSheet(f"QPushButton {{ background: transparent; border: none; border-radius: 6px; }} QPushButton:hover {{ background-color: {hover_bg}; }}")
            b.clicked.connect(fn)
            if kind == "max":
                self.btn_max = b
            titlebar.addWidget(b)
        ml.addLayout(titlebar)

        # Верхняя панель поиска (Search Header)
        top_bar = QHBoxLayout()
        title_lbl = QLabel("REDVISION STORE")
        title_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #FF2C2C;")
        top_bar.addWidget(title_lbl)
        top_bar.addSpacing(20)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchBar")
        self.search_input.setPlaceholderText("Поиск приложений, игр и пакетов (Pacman, AUR, Flatpak)...")
        self.search_input.returnPressed.connect(self.trigger_search)
        top_bar.addWidget(self.search_input, 1)

        self.combo_src = QComboBox()
        self.combo_src.addItems(["Все", "Pacman", "AUR", "Flatpak"])
        self.combo_src.currentTextChanged.connect(self.on_source_changed)
        self.combo_src.setStyleSheet("QComboBox { background-color: #222222; border: 1px solid #353535; border-radius: 6px; padding: 6px 12px; color: #FFF; } QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 24px; border: none; } QComboBox::down-arrow { image: url(/usr/share/icons/breeze-dark/actions/16/arrow-down.svg); width: 12px; height: 12px; }")
        top_bar.addWidget(self.combo_src)

        btn_find = QPushButton("Найти")
        btn_find.setObjectName("InstallBtn")
        btn_find.clicked.connect(self.trigger_search)
        top_bar.addWidget(btn_find)
        ml.addLayout(top_bar)

        self.stack = QStackedWidget()
        ml.addWidget(self.stack)

        # Вкладка 0: Главная (Hero-баннер + Рекомендуемые карточки)
        self.page_home = self.build_scroll_page(self.populate_home)
        self.stack.addWidget(self.page_home)

        # Вкладка 1: Игры
        def build_games_page(lay):
            gw = QWidget(); g = QGridLayout(gw); g.setSpacing(12)
            self.fill_cards(g, [a for a in FEATURED_APPS if a["cat"] == "Игры"])
            lay.addWidget(gw)
        self.page_games = self.build_scroll_page(build_games_page)
        self.stack.addWidget(self.page_games)

        # Вкладка 2: Результаты поиска
        self.search_container = QWidget()
        self.search_grid = QGridLayout(self.search_container)
        self.search_grid.setSpacing(12)
        self.search_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.all_search_items = []
        self.shown_search_count = 0
        self.search_outer = QWidget()
        sol = QVBoxLayout(self.search_outer)
        sol.setContentsMargins(0, 0, 8, 0)
        sol.addWidget(self.search_container)
        self.btn_load_more = QPushButton("Показать ещё")
        self.btn_load_more.setObjectName("SecondaryBtn")
        self.btn_load_more.setVisible(False)
        self.btn_load_more.clicked.connect(self.load_more_results)
        sol.addWidget(self.btn_load_more, 0, Qt.AlignmentFlag.AlignCenter)
        sol.addStretch()

        self.search_scroll = QScrollArea()
        self.search_scroll.setWidgetResizable(True)
        self.search_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.search_scroll.setWidget(self.search_outer)
        self.search_scroll.verticalScrollBar().valueChanged.connect(self.on_search_scroll)
        self.stack.addWidget(self.search_scroll)

        # Вкладка 3: Библиотека и обновления
        p_lib = QWidget()
        ll = QVBoxLayout(p_lib)
        hdr_lib = QHBoxLayout()
        t_lib = QLabel("Библиотека и обновления системы")
        t_lib.setStyleSheet("font-size: 20px; font-weight: bold;")
        hdr_lib.addWidget(t_lib)
        hdr_lib.addStretch()
        btn_upd_all = QPushButton("Обновить всё (Pacman + Flatpak)")
        btn_upd_all.setObjectName("InstallBtn")
        btn_upd_all.clicked.connect(lambda: self.run_cmd("sudo pacman -Syu && (command -v flatpak >/dev/null && flatpak update -y || true)"))
        hdr_lib.addWidget(btn_upd_all)
        ll.addLayout(hdr_lib)

        self.lib_info = QLabel("Нажмите «Обновить список», чтобы посмотреть установленные пакеты.")
        self.lib_info.setStyleSheet("color: #AAAAAA;")
        ll.addWidget(self.lib_info)
        btn_ref_lib = QPushButton("Обновить список установленных")
        btn_ref_lib.setObjectName("SecondaryBtn")
        btn_ref_lib.clicked.connect(self.load_installed)
        ll.addWidget(btn_ref_lib)
        ll.addStretch()
        self.stack.addWidget(p_lib)

        # Вкладка 4: Кастомная страница деталей пакета (в стиле Microsoft Store)
        self.prev_tab_idx = 0
        self.page_details = QWidget()
        dl = QVBoxLayout(self.page_details)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(14)

        top_det = QHBoxLayout()
        btn_back_det = QPushButton("← Назад")
        btn_back_det.setObjectName("SecondaryBtn")
        btn_back_det.clicked.connect(lambda: self.switch_tab(self.prev_tab_idx))
        top_det.addWidget(btn_back_det)
        top_det.addStretch()
        dl.addLayout(top_det)

        det_hero = QFrame()
        det_hero.setObjectName("HeroBanner")
        dhl = QHBoxLayout(det_hero)
        dhl.setContentsMargins(24, 20, 24, 20)
        dhl.setSpacing(18)

        self.det_icon = QLabel()
        self.det_icon.setFixedSize(56, 56)
        dhl.addWidget(self.det_icon)

        dhl_left = QVBoxLayout()
        dhl_left.setSpacing(4)
        self.det_title = QLabel()
        self.det_title.setStyleSheet("font-size: 24px; font-weight: bold; color: #FFFFFF;")
        self.det_sub = QLabel()
        self.det_sub.setStyleSheet("color: #CCCCCC; font-size: 13px;")
        self.det_sub.setWordWrap(True)
        dhl_left.addWidget(self.det_title)
        dhl_left.addWidget(self.det_sub)
        dhl.addLayout(dhl_left, 1)

        self.det_action_btn = QPushButton("Установить")
        self.det_action_btn.setObjectName("InstallBtn")
        self.det_action_btn.setMinimumWidth(140)
        self.det_action_btn.setMinimumHeight(38)
        dhl.addWidget(self.det_action_btn)
        dl.addWidget(det_hero)

        # 4 карточки ключевых характеристик в ряд (Версия, Размер, Лицензия, Источник)
        tiles_row = QHBoxLayout()
        tiles_row.setSpacing(12)
        self.spec_cards = {}
        for key, title in [("ver", "Версия"), ("size", "Размер"), ("lic", "Лицензия"), ("repo", "Источник")]:
            tile = QFrame()
            tile.setObjectName("SpecTile")
            tile.setStyleSheet("QFrame#SpecTile { background-color: #1E1E1E; border: 1px solid #2C2C2C; border-radius: 10px; } QLabel { border: none; background: transparent; }")
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(14, 10, 14, 10)
            tl.setSpacing(2)
            kt = QLabel(title)
            kt.setStyleSheet("color: #888888; font-size: 11px;")
            kv = QLabel("—")
            kv.setStyleSheet("color: #FFFFFF; font-size: 14px; font-weight: bold;")
            kv.setWordWrap(True)
            tl.addWidget(kt)
            tl.addWidget(kv)
            tiles_row.addWidget(tile, 1)
            self.spec_cards[key] = kv
        dl.addLayout(tiles_row)

        lbl_specs = QLabel("Дополнительные сведения и зависимости")
        lbl_specs.setStyleSheet("font-size: 16px; font-weight: bold; color: #FFFFFF;")
        dl.addWidget(lbl_specs)

        self.det_info_box = QLabel()
        self.det_info_box.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.det_info_box.setStyleSheet("background-color: #1E1E1E; border: 1px solid #2C2C2C; border-radius: 10px; padding: 16px; color: #CCCCCC; font-size: 13px; line-height: 150%;")
        self.det_info_box.setWordWrap(True)
        self.det_info_box.setOpenExternalLinks(True)
        self.det_info_box.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)

        det_scroll = QScrollArea()
        det_scroll.setWidgetResizable(True)
        det_scroll.setMaximumHeight(240)
        det_scroll.setFrameShape(QFrame.Shape.NoFrame)
        det_scroll.setWidget(self.det_info_box)
        dl.addWidget(det_scroll)
        dl.addStretch()
        self.stack.addWidget(self.page_details)

        root.addWidget(main_area)
        self.switch_tab(0)

    def build_scroll_page(self, builder_fn):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        cont = QWidget()
        lay = QVBoxLayout(cont)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(16)
        builder_fn(lay)
        lay.addStretch()
        scroll.setWidget(cont)
        return scroll

    def populate_home(self, layout):
        # Крупный Hero-баннер сверху
        hero = QFrame()
        hero.setObjectName("HeroBanner")
        hero.setFixedHeight(165)
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(24, 20, 24, 20)
        ht = QLabel("Игры и приложения без ограничений")
        ht.setStyleSheet("font-size: 22px; font-weight: bold; color: #FFFFFF;")
        hs = QLabel("Единый каталог пакетов Arch Linux (Pacman), AUR и Flatpak в одном окне.")
        hs.setStyleSheet("color: #CCCCCC; font-size: 13px;")
        hb = QPushButton("Установить игровой набор (Steam + GameMode + MangoHud)")
        hb.setObjectName("InstallBtn")
        hb.adjustSize()
        hb.clicked.connect(lambda: self.run_cmd("sudo pacman -Sy --needed steam gamemode lib32-gamemode mangohud"))
        hl.addWidget(ht)
        hl.addWidget(hs)
        hl.addWidget(hb)
        layout.addWidget(hero)

        sec_lbl = QLabel("Популярные приложения")
        sec_lbl.setStyleSheet("font-size: 17px; font-weight: bold;")
        layout.addWidget(sec_lbl)

        grid_w = QWidget()
        self.home_grid = QGridLayout(grid_w)
        grid = self.home_grid
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        self.fill_cards(grid, FEATURED_APPS)
        layout.addWidget(grid_w)

    def get_installed_set(self):
        inst = set()
        try:
            inst.update(subprocess.check_output(["pacman", "-Qq"], text=True, stderr=subprocess.DEVNULL).splitlines())
        except Exception:
            pass
        try:
            inst.update(subprocess.check_output(["flatpak", "list", "--app", "--columns=application"], text=True, stderr=subprocess.DEVNULL).splitlines())
        except Exception:
            pass
        return inst

    def show_details(self, app):
        src, pkg = app["src"], app["pkg"]
        if not pkg:
            return
        if self.stack.currentIndex() != 4:
            self.prev_tab_idx = self.stack.currentIndex()

        self.det_icon.setPixmap(self.get_app_icon(pkg).pixmap(56, 56))
        self.det_title.setText(app["name"])
        self.det_sub.setText(app.get("desc", ""))
        self.spec_cards["repo"].setText(src)
        self.spec_cards["ver"].setText("Latest")
        self.spec_cards["size"].setText("—")
        self.spec_cards["lic"].setText("Open Source")

        is_inst = pkg in self.get_installed_set()
        self.det_action_btn.setText("Удалить" if is_inst else "Установить")
        self.det_action_btn.setObjectName("SecondaryBtn" if is_inst else "InstallBtn")
        self.det_action_btn.style().unpolish(self.det_action_btn)
        self.det_action_btn.style().polish(self.det_action_btn)
        try:
            self.det_action_btn.clicked.disconnect()
        except Exception:
            pass
        self.det_action_btn.clicked.connect(lambda: self.remove_app(app) if is_inst else self.install_app(app))

        extra_lines = [f"<b>Идентификатор пакета:</b> {pkg}"]
        try:
            if src == "Pacman":
                raw = subprocess.check_output(["pacman", "-Si", pkg], text=True, stderr=subprocess.DEVNULL)
                fields = {}
                last_k = ""
                for line in raw.splitlines():
                    if ":" in line and not line.startswith(" "):
                        k, v = line.split(":", 1)
                        last_k = k.strip()
                        fields[last_k] = v.strip()
                    elif last_k and line.startswith(" "):
                        fields[last_k] += " " + line.strip()
                self.spec_cards["ver"].setText(fields.get("Версия", fields.get("Version", "—")))
                self.spec_cards["size"].setText(fields.get("Установленный размер", fields.get("Installed Size", "—")))
                self.spec_cards["lic"].setText(fields.get("Лицензии", fields.get("Licenses", "—")))
                self.spec_cards["repo"].setText(f"Pacman ({fields.get('Репозиторий', fields.get('Repository', 'core'))})")
                url = fields.get("URL", "")
                deps = fields.get("Зависит от", fields.get("Depends On", "Нет"))
                opt = fields.get("Доп. зависимости", fields.get("Optional Deps", "Нет"))
                if url:
                    extra_lines.append(f"<b>Официальный сайт:</b> <a href='{url}' style='color:#FF4D4D; text-decoration:none;'>{url}</a>")
                extra_lines.append(f"<b>Зависимости:</b> {deps}")
                extra_lines.append(f"<b>Дополнительные компоненты:</b> {opt}")
            elif src == "AUR":
                url = "https://archlinux.org[]=" + urllib.parse.quote(pkg)
                req = urllib.request.Request(url, headers={"User-Agent": "RedvisionStore/1.0"})
                res = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8")).get("results", [])
                if res:
                    r = res[0]
                    self.spec_cards["ver"].setText(r.get("Version", "—"))
                    self.spec_cards["size"].setText(f"{r.get('NumVotes', 0)} голосов")
                    self.spec_cards["lic"].setText(", ".join(r.get("License", [])) or "—")
                    self.spec_cards["repo"].setText("AUR")
                    if r.get("URL"):
                        extra_lines.append(f"<b>Официальный сайт:</b> <a href='{r.get('URL')}' style='color:#FF4D4D; text-decoration:none;'>{r.get('URL')}</a>")
                    extra_lines.append(f"<b>Сопровождающий:</b> {r.get('Maintainer') or 'Нет (сирота)'}")
                    extra_lines.append(f"<b>Зависимости:</b> {', '.join(r.get('Depends', [])) or 'Нет'}")
            elif src == "Flatpak":
                raw = subprocess.check_output(["flatpak", "remote-info", "flathub", pkg], text=True, stderr=subprocess.DEVNULL)
                for line in raw.splitlines():
                    if ":" in line:
                        k, v = [x.strip() for x in line.split(":", 1)]
                        if k in ("Version", "Версия"): self.spec_cards["ver"].setText(v)
                        elif k in ("Installed", "Установлено"): self.spec_cards["size"].setText(v)
                        elif k in ("License", "Лицензия"): self.spec_cards["lic"].setText(v)
                        else: extra_lines.append(f"<b>{k}:</b> {v}")
        except Exception as e:
            extra_lines.append(str(e))

        self.det_info_box.setText("<br><br>".join(extra_lines))
        self.stack.setCurrentIndex(4)

    def get_app_icon(self, pkg):
        clean = pkg.replace("-bin", "").replace("-git", "").replace("-desktop", "").split(".")[-1].lower()
        for name in (pkg.lower(), clean, f"{clean}-desktop", "package-x-generic", "system-software-install"):
            ico = QIcon.fromTheme(name)
            if not ico.isNull():
                return ico
        return QIcon()

    def fill_cards(self, grid, apps):
        installed = self.get_installed_set()
        while grid.count():
            item = grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for idx, app in enumerate(apps):
            card = QFrame()
            card.setObjectName("AppCard")
            card.setFixedHeight(132)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)

            top = QHBoxLayout()
            if app["pkg"]:
                ico_lbl = QLabel()
                ico_lbl.setPixmap(self.get_app_icon(app["pkg"]).pixmap(28, 28))
                top.addWidget(ico_lbl)
            nl = QLabel(app["name"])
            nl.setStyleSheet("font-size: 15px; font-weight: bold; color: #FFFFFF;")
            badge = QLabel(app["src"])
            badge.setObjectName(f"Badge{app['src']}")
            top.addWidget(nl)
            top.addStretch()
            top.addWidget(badge)
            cl.addLayout(top)

            dl = QLabel(app.get("desc", ""))
            dl.setStyleSheet("color: #AAAAAA; font-size: 12px;")
            dl.setWordWrap(True)
            cl.addWidget(dl)

            bot = QHBoxLayout()
            if app["pkg"]:
                btn_info = QPushButton("Инфо")
                btn_info.setObjectName("SecondaryBtn")
                btn_info.clicked.connect(lambda _, a=app: self.show_details(a))
                bot.addWidget(btn_info)
            bot.addStretch()
            if app["pkg"]:
                is_inst = app["pkg"] in installed
                btn = QPushButton("Удалить" if is_inst else "Установить")
                btn.setObjectName("SecondaryBtn" if is_inst else "InstallBtn")
                btn.clicked.connect(lambda _, a=app, rem=is_inst: self.remove_app(a) if rem else self.install_app(a))
                bot.addWidget(btn)
            cl.addLayout(bot)

            grid.addWidget(card, idx // 3, idx % 3)

    def make_tb_icon(self, kind):
        pm = QPixmap(16, 16)
        pm.fill(Qt.GlobalColor.transparent)
        pt = QPainter(pm)
        pt.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#CCCCCC"))
        pen.setWidthF(1.3)
        pt.setPen(pen)
        if kind == "min":
            pt.drawLine(3, 8, 13, 8)
        elif kind == "max":
            pt.drawRect(3, 3, 10, 10)
        elif kind == "restore":
            pt.drawRect(3, 5, 8, 8)
            pt.drawLine(5, 5, 5, 3)
            pt.drawLine(5, 3, 13, 3)
            pt.drawLine(13, 3, 13, 11)
            pt.drawLine(13, 11, 11, 11)
        elif kind == "close":
            pt.drawLine(3, 3, 13, 13)
            pt.drawLine(13, 3, 3, 13)
        pt.end()
        return QIcon(pm)

    def switch_tab(self, idx):
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self.rail_btns):
            btn.setObjectName("RailBtnActive" if i == idx else "RailBtn")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def on_source_changed(self, src):
        if self.search_input.text().strip():
            self.trigger_search()
        elif self.stack.currentIndex() == 0:
            # Фильтруем карточки на Главной по выбранному источнику
            apps = FEATURED_APPS if src == "Все" else [a for a in FEATURED_APPS if a["src"] == src]
            self.fill_cards(self.home_grid, apps)

    def trigger_search(self):
        q = self.search_input.text().strip()
        if not q:
            return
        self.switch_tab(2)
        self.btn_load_more.setVisible(False)
        self.fill_cards(self.search_grid, [{"name": "Поиск...", "pkg": "", "src": "Pacman", "desc": f"Ищем «{q}» по выбранным репозиториям..."}])
        self.worker = SearchWorker(q, self.combo_src.currentText())
        self.worker.results_ready.connect(self.on_search_done)
        self.worker.start()

    def on_search_done(self, items):
        self.all_search_items = items
        self.shown_search_count = 0
        self.btn_load_more.setVisible(False)
        if not items:
            self.fill_cards(self.search_grid, [{"name": "Ничего не найдено", "pkg": "", "src": "Pacman", "desc": "Попробуйте изменить запрос или выбрать другой источник."}])
            return
        self.load_more_results()

    def load_more_results(self):
        if self.shown_search_count >= len(self.all_search_items):
            return
        self.shown_search_count = min(self.shown_search_count + 15, len(self.all_search_items))
        self.fill_cards(self.search_grid, self.all_search_items[:self.shown_search_count])
        rem = len(self.all_search_items) - self.shown_search_count
        if rem > 0:
            self.btn_load_more.setText(f"Показать ещё (осталось {rem})")
            self.btn_load_more.setVisible(True)
        else:
            self.btn_load_more.setVisible(False)

    def on_search_scroll(self, val):
        sb = self.search_scroll.verticalScrollBar()
        if sb.maximum() > 0 and val >= sb.maximum() - 40:
            self.load_more_results()

    def install_app(self, app):
        src = app["src"]
        pkg = app["pkg"]
        if src == "Pacman":
            self.run_cmd(f"sudo pacman -Sy --needed {pkg}")
        elif src == "AUR":
            self.run_cmd(f"if command -v yay >/dev/null; then yay -S --needed {pkg}; else echo 'Сначала установите yay в Центре Redvision OS!'; fi")
        elif src == "Flatpak":
            self.run_cmd(f"flatpak install -y flathub {pkg}")

    def remove_app(self, app):
        src, pkg = app["src"], app["pkg"]
        if src in ("Pacman", "AUR"):
            self.run_cmd(f"sudo pacman -Rns {pkg}")
        elif src == "Flatpak":
            self.run_cmd(f"flatpak uninstall -y {pkg}")

    def load_installed(self):
        try:
            pkgs = subprocess.check_output(["pacman", "-Qq"], text=True).splitlines()
            self.lib_info.setText(f"Установлено пакетов в системе: {len(pkgs)}\nПоследние 15: {', '.join(pkgs[-15:])}")
        except Exception as e:
            self.lib_info.setText(str(e))

    def run_cmd(self, cmd):
        subprocess.Popen(["konsole", "-e", "bash", "-c", f"{cmd}; echo; kbuildsycoca6 --noincremental 2>/dev/null || true; read -p 'Готово! Нажмите Enter для закрытия...'"])

    def changeEvent(self, e):
        super().changeEvent(e)
        if hasattr(self, "btn_max"):
            self.btn_max.setIcon(self.make_tb_icon("restore" if self.isMaximized() else "max"))

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() <= 44:
            self.showNormal() if self.isMaximized() else self.showMaximized()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() <= 44:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_MS_STORE)
    win = RedvisionStore()
    win.show()
    sys.exit(app.exec())
