import sys
import os
import re
import pwd
import subprocess
from PyQt6.QtWidgets import (QGraphicsBlurEffect, 
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QListWidget, QLineEdit,
    QCheckBox, QMessageBox, QFrame, QTextEdit, QRadioButton, QButtonGroup
)
from PyQt6.QtGui import QPainter, QColor, QPixmap
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QPoint

QSS_STYLE = """
QMainWindow { background-color: #0E0E0E; } QWidget#MainBg { background-color: rgba(24, 24, 24, 0.90); border: 1px solid rgba(255, 44, 44, 0.35); border-radius: 12px; color: #F3F3F3; font-family: 'JetBrainsMono Nerd Font', 'Segoe UI', sans-serif; font-size: 13px; }
QFrame#Sidebar { background-color: #202020; border-right: 1px solid #2D2D2D; }
QLabel#BrandTitle { font-size: 18px; font-weight: bold; color: #FF2C2C; }
QLabel#PageTitle { font-size: 21px; font-weight: bold; color: #FFFFFF; }
QLabel#PageSub { font-size: 13px; color: #AAAAAA; }
QPushButton#NavBtn { text-align: left; padding: 8px 14px; border: none; border-radius: 6px; background-color: transparent; color: #AAAAAA; }
QPushButton#NavBtn:hover { background-color: #2A2A2A; color: #FFFFFF; }
QPushButton#NavBtnActive { text-align: left; padding: 8px 14px; border: none; border-left: 3px solid #FF2C2C; border-radius: 6px; background-color: rgba(255, 44, 44, 0.16); color: #FFFFFF; font-weight: bold; }
QLineEdit, QListWidget, QTextEdit { background-color: #222222; border: 1px solid #363636; border-bottom: 2px solid #505050; border-radius: 5px; padding: 8px; color: #FFFFFF; }
QLineEdit:focus { border-bottom: 2px solid #FF2C2C; }
QPushButton { background-color: #2B2B2B; border: 1px solid #3D3D3D; border-radius: 6px; padding: 9px 18px; color: #FFFFFF; min-height: 20px; }
QPushButton:hover { background-color: #383838; border-color: #555555; }
QPushButton:pressed { background-color: #222222; }
QPushButton#PrimaryBtn { background-color: #FF2C2C; border: 1px solid #FF2C2C; font-weight: bold; color: #FFFFFF; }
QPushButton#PrimaryBtn:hover { background-color: #E02222; border-color: #E02222; }
QPushButton#PrimaryBtn:pressed { background-color: #B81818; }
QCheckBox, QRadioButton { color: #F3F3F3; spacing: 8px; padding: 4px 0px; }
QCheckBox::indicator, QRadioButton::indicator { width: 16px; height: 16px; }
"""

PENDING_FLAG = os.path.expanduser("~/.config/redvision-oobe-pending")

class RedvisionOOBE(QMainWindow):
    def __init__(self, preview=False, is_oobe=True):
        super().__init__()
        self.preview = preview
        self.is_oobe = is_oobe
        self.created_user = None
        self.setWindowTitle("Настройка Redvision OS [PREVIEW]" if preview else "Центр Redvision OS v2.2")
        self.setFixedSize(920, 600)

        central = QWidget()
        central.setObjectName("MainBg")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(250)
        side_l = QVBoxLayout(sidebar)
        side_l.setContentsMargins(16, 22, 16, 22)
        side_l.setSpacing(5)

        brand = QLabel("REDVISION OS")
        brand.setObjectName("BrandTitle")
        side_l.addWidget(brand)
        sub = QLabel("Первоначальная настройка" if is_oobe else "Центр управления v2.2")
        sub.setObjectName("PageSub")
        side_l.addWidget(sub)
        side_l.addSpacing(12)

        self.nav_buttons = []
        tabs = [
            "1. Приветствие",
            "2. Сеть и Wi-Fi",
            "3. Учётная запись",
            "4. Меню Пуск",
            "5. Игры и сеть",
            "6. Программы",
            "7. Твики и система", "8. Обслуживание"
        ]
        for idx, name in enumerate(tabs):
            btn = QPushButton(name)
            btn.setObjectName("NavBtn")
            btn.clicked.connect(lambda checked, i=idx: self.switch_page(i))
            side_l.addWidget(btn)
            self.nav_buttons.append(btn)
        side_l.addStretch()
        root.addWidget(sidebar)

        right = QWidget()
        right_l = QVBoxLayout(right)
        right_l.setContentsMargins(28, 20, 28, 20)
        right_l.setSpacing(12)

        top_bar = QHBoxLayout()
        top_bar.addStretch()
        btn_lang = QPushButton("⌨ Переключить раскладку")
        btn_lang.clicked.connect(self.toggle_layout)
        top_bar.addWidget(btn_lang)
        right_l.addLayout(top_bar)

        self.stack = QStackedWidget()
        right_l.addWidget(self.stack)

        # 0: Приветствие
        p0 = QWidget()
        l0 = QVBoxLayout(p0)
        t0 = QLabel("Добро пожаловать в Redvision OS")
        t0.setObjectName("PageTitle")
        l0.addWidget(t0)
        self.sysinfo_box = QTextEdit()
        self.sysinfo_box.setReadOnly(True)
        self.load_sysinfo()
        l0.addWidget(self.sysinfo_box)
        self.stack.addWidget(p0)

        # 1: Wi-Fi
        p1 = QWidget()
        l1 = QVBoxLayout(p1)
        t1 = QLabel("Подключение к сети Wi-Fi")
        t1.setObjectName("PageTitle")
        l1.addWidget(t1)
        self.wifi_list = QListWidget()
        l1.addWidget(self.wifi_list)
        w_row = QHBoxLayout()
        self.wifi_pass = QLineEdit()
        self.wifi_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.wifi_pass.setPlaceholderText("Пароль от Wi-Fi")
        w_row.addWidget(self.wifi_pass)
        btn_scan = QPushButton("Сканировать")
        btn_scan.clicked.connect(self.scan_wifi)
        w_row.addWidget(btn_scan)
        btn_conn = QPushButton("Подключиться")
        btn_conn.setObjectName("PrimaryBtn")
        btn_conn.clicked.connect(self.connect_wifi)
        w_row.addWidget(btn_conn)
        l1.addLayout(w_row)
        self.stack.addWidget(p1)

        # 2: Учётная запись
        p2 = QWidget()
        l2 = QVBoxLayout(p2)
        t2 = QLabel("Кто будет пользоваться этим компьютером?")
        t2.setObjectName("PageTitle")
        l2.addWidget(t2)
        l2.addWidget(QLabel("Имя пользователя (латиницей):"))
        self.edit_user = QLineEdit()
        self.edit_user.setPlaceholderText("например: user")
        l2.addWidget(self.edit_user)
        l2.addWidget(QLabel("Пароль (для входа, sudo и root):"))
        self.edit_pass = QLineEdit()
        self.edit_pass.setEchoMode(QLineEdit.EchoMode.Password)
        l2.addWidget(self.edit_pass)
        l2.addWidget(QLabel("Имя компьютера (Hostname):"))
        self.edit_host = QLineEdit("redvision-pc")
        l2.addWidget(self.edit_host)
        self.chk_autologin = QCheckBox("Автовход в KDE Plasma без запроса пароля")
        self.chk_autologin.setChecked(True)
        l2.addWidget(self.chk_autologin)
        btn_create = QPushButton("Создать пользователя и применить")
        btn_create.setObjectName("PrimaryBtn")
        btn_create.clicked.connect(self.create_user_account)
        l2.addWidget(btn_create)
        l2.addStretch()
        self.stack.addWidget(p2)

        # 3: Меню Пуск
        p3 = QWidget()
        l3 = QVBoxLayout(p3)
        t3 = QLabel("Стиль меню Пуск (win11start)")
        t3.setObjectName("PageTitle")
        l3.addWidget(t3)
        self.preset_group = QButtonGroup(self)
        for idx, (label, code) in enumerate([
            ("Классический Windows 11", "win11"),
            ("Плитки Windows 10", "win10"),
            ("Компактный список", "compact"),
            ("Минималистичный режим", "minimal")
        ]):
            rb = QRadioButton(label)
            rb.setProperty("preset_code", code)
            if idx == 0:
                rb.setChecked(True)
            self.preset_group.addButton(rb, idx)
            l3.addWidget(rb)
        btn_preset = QPushButton("Применить стиль меню Пуск")
        btn_preset.setObjectName("PrimaryBtn")
        btn_preset.clicked.connect(self.apply_start_preset)
        l3.addWidget(btn_preset)
        l3.addStretch()
        self.stack.addWidget(p3)
        # 4: Игры и сеть (Zapret, Proton, GPU)
        p4 = QWidget()
        l4 = QVBoxLayout(p4)
        l4.setSpacing(10)
        t4 = QLabel("Игры и оптимизация сети")
        t4.setObjectName("PageTitle")
        l4.addWidget(t4)
        s4 = QLabel("Настройка стабильного доступа к Discord/YouTube и оптимизация под современные игры.")
        s4.setObjectName("PageSub")
        l4.addWidget(s4)

        b_zapret = QPushButton("🌐 Установить и включить обход DPI (Zapret / nfqws)")
        b_zapret.clicked.connect(self.setup_zapret)
        l4.addWidget(b_zapret)

        b_gaming = QPushButton("🎮 Оптимизировать ядро и Vulkan под игры (Steam, GameMode, vm.max_map_count)")
        b_gaming.clicked.connect(self.setup_gaming_stack)
        l4.addWidget(b_gaming)

        b_nvidia = QPushButton("🚀 Установить утилиты NVIDIA / Vulkan 32-bit (для Proton и DXVK)")
        b_nvidia.clicked.connect(self.setup_gpu_vulkan)
        l4.addWidget(b_nvidia)
        l4.addStretch()
        self.stack.addWidget(p4)

        # 5: Программы
        p5 = QWidget()
        l5 = QVBoxLayout(p5)
        t5 = QLabel("Быстрая установка программ")
        t5.setObjectName("PageTitle")
        l5.addWidget(t5)
        self.pkg_checks = {}
        for label, pkgs in [
            ("Браузер Firefox", "firefox"),
            ("Мессенджер Discord", "discord"),
            ("Игровой набор (Steam + GameMode + MangoHud)", "steam gamemode mangohud"),
            ("Мультимедиа (VLC + OBS Studio)", "vlc obs-studio")
        ]:
            cb = QCheckBox(label)
            self.pkg_checks[pkgs] = cb
            l5.addWidget(cb)
        self.custom_pkg_edit = QLineEdit()
        self.custom_pkg_edit.setPlaceholderText("Другие пакеты через пробел")
        l5.addWidget(self.custom_pkg_edit)
        btn_apps = QPushButton("Установить выбранные")
        btn_apps.setObjectName("PrimaryBtn")
        btn_apps.clicked.connect(self.install_selected_apps)
        l5.addWidget(btn_apps)
        l5.addStretch()
        self.stack.addWidget(p5)

        # 7: Твики и система
        p_tw = QWidget()
        l_tw = QVBoxLayout(p_tw)
        l_tw.setSpacing(10)
        t_tw = QLabel("Системные твики и диагностика")
        t_tw.setObjectName("PageTitle")
        l_tw.addWidget(t_tw)

        b_nosleep = QPushButton("⚡ Отключить сон и гибернацию ПК (режим десктопа)")
        b_nosleep.clicked.connect(lambda: self.run_in_konsole("sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target"))
        l_tw.addWidget(b_nosleep)

        b_grub = QPushButton("🛠️ Пересобрать initramfs и меню GRUB (mkinitcpio + grub-mkconfig)")
        b_grub.clicked.connect(lambda: self.run_in_konsole("sudo mkinitcpio -P && sudo grub-mkconfig -o /boot/grub/grub.cfg"))
        l_tw.addWidget(b_grub)

        b_orphans = QPushButton("🧹 Удалить неиспользуемые зависимости (pacman -Qtdq)")
        b_orphans.clicked.connect(lambda: self.run_in_konsole("sudo pacman -Rns $(pacman -Qtdq)"))
        l_tw.addWidget(b_orphans)

        b_diag = QPushButton("📋 Сохранить диагностический отчёт на Рабочий стол")
        b_diag.clicked.connect(lambda: self.run_in_konsole("fastfetch --pipe > ~/Desktop/redvision-report.txt && journalctl -p 3 -xb >> ~/Desktop/redvision-report.txt && echo 'Сохранено в ~/Desktop/redvision-report.txt'"))
        l_tw.addWidget(b_diag)

        l_tw.addStretch()
        self.stack.addWidget(p_tw)

        # 6: Обслуживание
        p6 = QWidget()
        l6 = QVBoxLayout(p6)
        t6 = QLabel("Обслуживание Redvision OS")
        t6.setObjectName("PageTitle")
        l6.addWidget(t6)
        b_upd = QPushButton("🔄 Обновить систему (sudo pacman -Syu)")
        b_upd.clicked.connect(lambda: self.run_in_konsole("sudo pacman -Syu"))
        l6.addWidget(b_upd)
        b_clean = QPushButton("🧹 Очистить кэш пакетов (sudo pacman -Sc)")
        b_clean.clicked.connect(lambda: self.run_in_konsole("sudo pacman -Sc"))
        l6.addWidget(b_clean)

        b_mirrors = QPushButton("⚡ Оптимизировать зеркала Arch Linux (РФ / Европа)")
        b_mirrors.clicked.connect(lambda: self.run_in_konsole("sudo pacman -Sy --needed reflector && sudo reflector --country Russia,Germany,Finland --protocol https --latest 10 --sort rate --save /etc/pacman.d/mirrorlist"))
        l6.addWidget(b_mirrors)

        b_aur = QPushButton("📦 Установить помощник AUR (yay-bin)")
        b_aur.clicked.connect(lambda: self.run_in_konsole("sudo pacman -Sy --needed git base-devel && rm -rf /tmp/yay-bin && git clone https://archlinux.org /tmp/yay-bin && cd /tmp/yay-bin && makepkg -si --noconfirm"))
        l6.addWidget(b_aur)
        l6.addStretch()
        self.stack.addWidget(p6)

        bottom = QHBoxLayout()
        bottom.addStretch()
        self.btn_back = QPushButton("Назад")
        self.btn_back.clicked.connect(lambda: self.switch_page(max(0, self.stack.currentIndex() - 1)))
        bottom.addWidget(self.btn_back)
        self.btn_next = QPushButton("Далее")
        self.btn_next.setObjectName("PrimaryBtn")
        self.btn_next.clicked.connect(self.go_next)
        bottom.addWidget(self.btn_next)
        right_l.addLayout(bottom)

        root.addWidget(right)
        self.scan_wifi()
        if self.is_oobe:
            # В OOBE оставляем только 1..4
            for idx in [4, 5, 6, 7]:
                self.nav_buttons[idx].setVisible(False)
            self.switch_page(0)
        else:
            # В Центре управления оставляем 4..8
            for idx in [0, 1, 2]:
                self.nav_buttons[idx].setVisible(False)
            # Перенумеровываем видимые кнопки в Центре управления
            visible_names = ["1. Меню Пуск", "2. Игры и сеть", "3. Программы", "4. Твики и система", "5. Обслуживание"]
            for btn, name in zip(self.nav_buttons[3:], visible_names):
                btn.setText(name)
            self.btn_back.setVisible(False)
            self.btn_next.setVisible(False)
            self.switch_page(3)

    def switch_page(self, idx):
        old_idx = self.stack.currentIndex()
        self.stack.setCurrentIndex(idx)
        if old_idx != idx:
            page = self.stack.currentWidget()
            end_pos = page.pos()
            offset = 28 if idx > old_idx else -28
            self.anim_pos = QPropertyAnimation(page, b"pos")
            self.anim_pos.setDuration(220)
            self.anim_pos.setStartValue(QPoint(end_pos.x() + offset, end_pos.y()))
            self.anim_pos.setEndValue(end_pos)
            self.anim_pos.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.anim_pos.start()
        for i, btn in enumerate(self.nav_buttons):
            btn.setObjectName("NavBtnActive" if i == idx else "NavBtn")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if self.is_oobe:
            self.btn_back.setVisible(idx > 0)
            self.btn_next.setVisible(True)
            self.btn_next.setText("Завершить" if idx == 3 else "Далее")
        else:
            self.btn_back.setVisible(False)
            self.btn_next.setVisible(False)

    def go_next(self):
        idx = self.stack.currentIndex()
        if idx < (3 if self.is_oobe else self.stack.count() - 1):
            self.switch_page(idx + 1)
        else:
            self.finish_app()

    def toggle_layout(self):
        subprocess.run(["dbus-send", "--session", "--type=method_call", "--dest=org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts.switchToNextLayout"], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)

    def load_sysinfo(self):
        try:
            out = subprocess.check_output(["fastfetch", "--pipe"], text=True, stderr=subprocess.DEVNULL)
            self.sysinfo_box.setPlainText(out)
        except Exception:
            self.sysinfo_box.setPlainText("Redvision OS (Arch Linux x86_64 • Kernel linux-zen • KDE Plasma 6)")

    def scan_wifi(self):
        self.wifi_list.clear()
        try:
            out = subprocess.check_output(["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi"], text=True, stderr=subprocess.DEVNULL)
            seen = set()
            for line in out.splitlines():
                p = line.split(":")
                if p and p[0] and p[0] not in seen:
                    seen.add(p[0])
                    self.wifi_list.addItem(f"{p[0]}  [{p[1] if len(p)>1 else '?'}%]")
        except Exception:
            self.wifi_list.addItem("Wi-Fi адаптер не найден или используется проводная сеть")

    def connect_wifi(self):
        item = self.wifi_list.currentItem()
        if not item:
            return
        ssid = item.text().split("  [")[0]
        if self.preview:
            QMessageBox.information(self, "Preview", f"[PREVIEW] Подключение к Wi-Fi: {ssid}")
            return
        cmd = ["nmcli", "dev", "wifi", "connect", ssid] + (["password", self.wifi_pass.text()] if self.wifi_pass.text() else [])
        res = subprocess.run(cmd, capture_output=True, text=True)
        QMessageBox.information(self, "Сеть", f"Подключено к {ssid}!" if res.returncode == 0 else (res.stderr or "Ошибка"))

    def create_user_account(self):
        user = self.edit_user.text().strip()
        pw = self.edit_pass.text()
        host = self.edit_host.text().strip() or "redvision-pc"
        if not user or not user.isalnum() or not user[0].isalpha() or len(pw) < 3:
            QMessageBox.warning(self, "Ошибка", "Логин латиницей (от буквы) и пароль от 3 символов.")
            return
        if self.preview:
            QMessageBox.information(self, "Preview", f"[PREVIEW] Создан пользователь: {user}\nHostname: {host}")
            self.created_user = user
            return
        try:
            try:
                pwd.getpwnam(user)
            except KeyError:
                subprocess.run(["sudo", "useradd", "-m", "-G", "wheel", "-s", "/bin/bash", user], check=True)
            subprocess.run(["sudo", "chpasswd"], input=f"{user}:{pw}\nroot:{pw}\n", text=True, check=True)
            subprocess.run(["sudo", "hostnamectl", "set-hostname", host], check=False)
            if self.chk_autologin.isChecked():
                subprocess.run(["sudo", "mkdir", "-p", "/etc/sddm.conf.d"], check=True)
                subprocess.run(["sudo", "tee", "/etc/sddm.conf.d/autologin.conf"], input=f"[Autologin]\nUser={user}\nSession=plasma\n", text=True, stdout=subprocess.DEVNULL, check=True)
            else:
                subprocess.run(["sudo", "rm", "-f", "/etc/sddm.conf.d/autologin.conf"], check=False)
            self.created_user = user
            QMessageBox.information(self, "Готово", f"Учётная запись '{user}' создана!")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def patch_appletsrc_preset(self, path, preset):
        if not os.path.exists(path):
            return
        txt = open(path, "r", encoding="utf-8").read()
        if "layoutPreset=" in txt:
            txt = re.sub(r"layoutPreset=.*", f"layoutPreset={preset}", txt)
        else:
            # Находим ID апплета win11start и дописываем layoutPreset в его секцию [Configuration][General]
            m = re.search(r"\[Containments\]\[(\d+)\]\[Applets\]\[(\d+)\][^\[]*plugin=.*win11start", txt)
            if m:
                c_id, a_id = m.group(1), m.group(2)
                sec = f"[Containments][{c_id}][Applets][{a_id}][Configuration][General]"
                if sec in txt:
                    txt = txt.replace(sec, f"{sec}\nlayoutPreset={preset}", 1)
                else:
                    txt += f"\n{sec}\nlayoutPreset={preset}\n"
        open(path, "w", encoding="utf-8").write(txt)

    def apply_start_preset(self):
        btn = self.preset_group.checkedButton()
        if not btn:
            return
        preset = btn.property("preset_code")
        if self.preview:
            QMessageBox.information(self, "Preview", f"[PREVIEW] Стиль меню Пуск: {preset}")
            return

        targets = [os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")]
        if hasattr(self, "edit_user") and self.edit_user.text().strip():
            u = self.edit_user.text().strip()
            targets.append(f"/home/{u}/.config/plasma-org.kde.plasma.desktop-appletsrc")

        for cfg in targets:
            if os.path.exists(cfg):
                try:
                    self.patch_appletsrc_preset(cfg, preset)
                except PermissionError:
                    tmp_f = "/tmp/redvision-appletsrc.tmp"
                    subprocess.run(["sudo", "cp", cfg, tmp_f], check=False)
                    subprocess.run(["sudo", "chmod", "666", tmp_f], check=False)
                    self.patch_appletsrc_preset(tmp_f, preset)
                    subprocess.run(["sudo", "cp", tmp_f, cfg], check=False)

        if os.path.exists("/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc"):
            tmp_s = "/tmp/redvision-skel-appletsrc.tmp"
            subprocess.run(["sudo", "cp", "/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc", tmp_s], check=False)
            subprocess.run(["sudo", "chmod", "666", tmp_s], check=False)
            self.patch_appletsrc_preset(tmp_s, preset)
            subprocess.run(["sudo", "cp", tmp_s, "/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc"], check=False)

        subprocess.Popen(["systemctl", "--user", "restart", "plasma-plasmashell"])
        QMessageBox.information(self, "Готово", f"Стиль меню Пуск ({preset}) применён!")

    def setup_zapret(self):
        cmd = "sudo pacman -Sy --needed zapret && sudo systemctl enable --now zapret"
        self.run_in_konsole(cmd)

    def setup_gaming_stack(self):
        cmd = (
            "echo 'vm.max_map_count=2147483642' | sudo tee /etc/sysctl.d/99-redvision-gaming.conf && "
            "sudo sysctl --system && "
            "sudo pacman -Sy --needed steam gamemode lib32-gamemode mangohud lib32-mangohud"
        )
        self.run_in_konsole(cmd)

    def setup_gpu_vulkan(self):
        try:
            gpu = subprocess.check_output(["lspci"], text=True, stderr=subprocess.DEVNULL).lower()
        except Exception:
            gpu = ""
        if "nvidia" in gpu:
            pkgs = "nvidia-settings lib32-nvidia-utils vulkan-icd-loader lib32-vulkan-icd-loader"
        elif "amd" in gpu or "radeon" in gpu:
            pkgs = "vulkan-radeon lib32-vulkan-radeon vulkan-icd-loader lib32-vulkan-icd-loader"
        else:
            pkgs = "vulkan-intel lib32-vulkan-intel vulkan-icd-loader lib32-vulkan-icd-loader"
        self.run_in_konsole(f"sudo pacman -Sy --needed {pkgs}")

    def run_in_konsole(self, cmd):
        if self.preview:
            QMessageBox.information(self, "Preview", f"[PREVIEW] Команда:\n{cmd}")
            return
        subprocess.Popen(["konsole", "-e", "bash", "-c", f"{cmd}; echo; read -p 'Нажмите Enter...'"])

    def install_selected_apps(self):
        pkgs = [p for k, cb in self.pkg_checks.items() if cb.isChecked() for p in k.split()] + self.custom_pkg_edit.text().split()
        if pkgs:
            self.run_in_konsole(f"sudo pacman -Sy --needed {' '.join(pkgs)}")

    def finish_app(self):
        if not self.preview and os.path.exists(PENDING_FLAG):
            os.remove(PENDING_FLAG)
        if not self.preview and self.created_user and self.created_user != os.environ.get("USER"):
            if QMessageBox.question(self, "Вход", f"Перезапустить сессию для входа под '{self.created_user}'?") == QMessageBox.StandardButton.Yes:
                subprocess.Popen(["sudo", "systemctl", "restart", "sddm"])
        QApplication.quit()

if __name__ == "__main__":
    preview_mode = "--preview" in sys.argv
    if "--autostart" in sys.argv and not os.path.exists(PENDING_FLAG):
        sys.exit(0)
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_STYLE)
    is_oobe = os.path.exists(PENDING_FLAG) or preview_mode
    win = RedvisionOOBE(preview=preview_mode, is_oobe=is_oobe)
    if is_oobe:
        shell = QWidget()
        shell.setObjectName("FullShell")
        shell.setStyleSheet("QWidget#FullShell { background-color: #0E0E0E; }")

        bg_lbl = QLabel(shell)
        wall_paths = [
            "/usr/share/wallpapers/RedWay/contents/images/1920x1080.png",
            os.path.expanduser("~/Загрузки/RedWay.png"),
            os.path.expanduser("~/Downloads/RedWay.png")
        ]
        wp = next((x for x in wall_paths if os.path.exists(x)), None)
        if wp:
            screen_sz = app.primaryScreen().size()
            pix = QPixmap(wp).scaled(screen_sz, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            bg_lbl.setPixmap(pix)
            bg_lbl.setGeometry(0, 0, screen_sz.width(), screen_sz.height())
            blur = QGraphicsBlurEffect()
            blur.setBlurRadius(28)
            bg_lbl.setGraphicsEffect(blur)

            dim = QLabel(shell)
            dim.setGeometry(0, 0, screen_sz.width(), screen_sz.height())
            dim.setStyleSheet("background-color: rgba(10, 10, 10, 0.48);")

        lay = QVBoxLayout(shell)
        lay.addWidget(win, 0, Qt.AlignmentFlag.AlignCenter)
        shell.showFullScreen()
    else:
        win.show()
sys.exit(app.exec())
