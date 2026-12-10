import sys
import os
import subprocess
import configparser
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QListWidget, QListWidgetItem,
    QLineEdit, QCheckBox, QRadioButton, QButtonGroup, QFrame,
    QMessageBox, QProgressBar
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

QSS_STYLE = """
QMainWindow, QWidget#MainBg {
    background-color: #161616;
    color: #F3F3F3;
    font-family: 'JetBrainsMono Nerd Font', 'Segoe UI', sans-serif;
    font-size: 13px;
}
QFrame#CardBox {
    background-color: #202020;
    border: 1px solid #2E2E2E;
    border-radius: 10px;
}
QLabel#BrandBadge {
    color: #FF2C2C;
    font-weight: bold;
    font-size: 13px;
    letter-spacing: 1px;
}
QLabel#PageTitle {
    font-size: 24px;
    font-weight: bold;
    color: #FFFFFF;
}
QLabel#PageSub {
    font-size: 13px;
    color: #AAAAAA;
}
QListWidget {
    background-color: #1A1A1A;
    border: 1px solid #333333;
    border-radius: 6px;
    padding: 4px;
    color: #FFFFFF;
}
QListWidget::item {
    padding: 8px 10px;
    border-radius: 4px;
}
QListWidget::item:selected {
    background-color: rgba(255, 44, 44, 0.25);
    border-left: 3px solid #FF2C2C;
}
QLineEdit {
    background-color: #1A1A1A;
    border: 1px solid #3A3A3A;
    border-bottom: 2px solid #555555;
    border-radius: 5px;
    padding: 8px 10px;
    color: #FFFFFF;
}
QLineEdit:focus {
    border-bottom: 2px solid #FF2C2C;
}
QRadioButton, QCheckBox {
    spacing: 8px;
    padding: 6px;
    color: #EEEEEE;
}
QRadioButton::indicator, QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #555555;
    background-color: #1A1A1A;
}
QRadioButton::indicator {
    border-radius: 8px;
}
QRadioButton::indicator:checked, QCheckBox::indicator:checked {
    background-color: #FF2C2C;
    border: 1px solid #FF2C2C;
}
QPushButton {
    background-color: #2B2B2B;
    border: 1px solid #3D3D3D;
    border-radius: 6px;
    padding: 9px 20px;
    color: #FFFFFF;
}
QPushButton:hover {
    background-color: #363636;
}
QPushButton#PrimaryBtn {
    background-color: #FF2C2C;
    border: none;
    font-weight: bold;
    color: #FFFFFF;
}
QPushButton#PrimaryBtn:hover {
    background-color: #E02222;
}
QProgressBar {
    background-color: #2A2A2A;
    border: none;
    border-radius: 4px;
    height: 6px;
}
QProgressBar::chunk {
    background-color: #FF2C2C;
    border-radius: 4px;
}
"""


class SetupWorker(QThread):
    status_signal = pyqtSignal(str)
    done_signal = pyqtSignal(bool, str)

    def __init__(self, preset_idx, extra_pkgs, preview=False):
        super().__init__()
        self.preset_idx = preset_idx
        self.extra_pkgs = extra_pkgs
        self.preview = preview

    def apply_start_preset(self):
        applets_rc = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
        if not os.path.exists(applets_rc):
            return
        cp = configparser.ConfigParser(strict=False)
        cp.optionxform = str
        cp.read(applets_rc, encoding="utf-8")

        target_section = None
        for sec in cp.sections():
            if cp.get(sec, "plugin", fallback="") == "org.custom.win11start":
                parts = sec.split("]")
                if len(parts) >= 2:
                    target_section = parts[0] + "][Configuration][General]"
                break

        if target_section:
            if target_section not in cp:
                cp.add_section(target_section)
            cp.set(target_section, "layoutPreset", str(self.preset_idx))
            with open(applets_rc, "w", encoding="utf-8") as f:
                cp.write(f, space_around_delimiters=False)

    def run(self):
        try:
            self.status_signal.emit("Применение стиля меню Пуск и параметров KDE...")
            if not self.preview:
                self.apply_start_preset()

            if self.extra_pkgs:
                pkgs_str = " ".join(self.extra_pkgs)
                self.status_signal.emit(f"Установка выбранных программ: {pkgs_str}...")
                if not self.preview:
                    cmd = f"pkexec pacman -Sy --noconfirm --needed {pkgs_str}"
                    res = subprocess.run(cmd, shell=True)
                    if res.returncode != 0:
                        self.done_signal.emit(False, "Не удалось установить часть пакетов (проверьте интернет или пароль).")
                        return

            self.status_signal.emit("Завершение первоначальной настройки...")
            if not self.preview:
                pending_file = os.path.expanduser("~/.config/redvision-oobe-pending")
                autostart_file = os.path.expanduser("~/.config/autostart/redvision-oobe.desktop")
                if os.path.exists(pending_file):
                    os.remove(pending_file)
                if os.path.exists(autostart_file):
                    os.remove(autostart_file)
                subprocess.Popen(["systemctl", "--user", "restart", "plasma-plasmashell"])

            self.done_signal.emit(True, "Настройка завершена!")
        except Exception as e:
            self.done_signal.emit(False, str(e))


class RedvisionOOBE(QMainWindow):
    def __init__(self, preview=False):
        super().__init__()
        self.preview = preview
        title = "Добро пожаловать в Redvision OS"
        if preview:
            title += " [PREVIEW MODE]"
        self.setWindowTitle(title)
        self.setFixedSize(820, 520)

        central = QWidget()
        central.setObjectName("MainBg")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(16)

        # Верхняя панель с индикатором раскладки
        top_bar = QHBoxLayout()
        badge = QLabel("REDVISION OS • ПЕРВЫЙ ЗАПУСК")
        badge.setObjectName("BrandBadge")
        top_bar.addWidget(badge)
        top_bar.addStretch()

        self.btn_layout = QPushButton("Раскладка: RU / EN")
        self.btn_layout.setFixedHeight(30)
        self.btn_layout.clicked.connect(self.toggle_keyboard)
        top_bar.addWidget(self.btn_layout)
        main_layout.addLayout(top_bar)

        # Карточка с контентом
        card = QFrame()
        card.setObjectName("CardBox")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 24, 28, 24)

        self.stack = QStackedWidget()
        card_layout.addWidget(self.stack)
        main_layout.addWidget(card)

        # Шаг 0: Приветствие
        p0 = QWidget()
        l0 = QVBoxLayout(p0)
        l0.setSpacing(12)
        t0 = QLabel("Добро пожаловать в Redvision OS")
        t0.setObjectName("PageTitle")
        l0.addWidget(t0)
        s0 = QLabel(
            "Система успешно установлена на ваш компьютер.\n"
            "Давайте выполним быструю настройку сети, внешнего вида меню Пуск и базовых программ."
        )
        s0.setObjectName("PageSub")
        s0.setWordWrap(True)
        l0.addWidget(s0)
        l0.addStretch()

        btn_fastfetch = QPushButton("Открыть терминал с fastfetch для проверки системы")
        btn_fastfetch.clicked.connect(lambda: subprocess.Popen(["konsole", "-e", "bash", "-c", "fastfetch; exec bash"]))
        l0.addWidget(btn_fastfetch)
        self.stack.addWidget(p0)

        # Шаг 1: Сеть и Wi-Fi
        p1 = QWidget()
        l1 = QVBoxLayout(p1)
        l1.setSpacing(10)
        t1 = QLabel("Подключение к сети")
        t1.setObjectName("PageTitle")
        l1.addWidget(t1)
        s1 = QLabel("Выберите сеть Wi-Fi или пропустите этот шаг, если подключены по кабелю Ethernet.")
        s1.setObjectName("PageSub")
        s1.setWordWrap(True)
        l1.addWidget(s1)

        self.wifi_list = QListWidget()
        l1.addWidget(self.wifi_list)

        wifi_row = QHBoxLayout()
        self.wifi_pass = QLineEdit()
        self.wifi_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.wifi_pass.setPlaceholderText("Пароль от Wi-Fi (если требуется)")
        wifi_row.addWidget(self.wifi_pass)

        btn_scan = QPushButton("Обновить")
        btn_scan.clicked.connect(self.scan_wifi)
        wifi_row.addWidget(btn_scan)

        btn_conn = QPushButton("Подключить")
        btn_conn.setObjectName("PrimaryBtn")
        btn_conn.clicked.connect(self.connect_wifi)
        wifi_row.addWidget(btn_conn)
        l1.addLayout(wifi_row)
        self.stack.addWidget(p1)

        # Шаг 2: Персонализация меню Пуск
        p2 = QWidget()
        l2 = QVBoxLayout(p2)
        l2.setSpacing(10)
        t2 = QLabel("Выберите стиль меню Пуск")
        t2.setObjectName("PageTitle")
        l2.addWidget(t2)
        s2 = QLabel("Вы всегда сможете переключить этот режим позже кнопкой в самом меню Пуск.")
        s2.setObjectName("PageSub")
        l2.addWidget(s2)

        self.preset_group = QButtonGroup(self)
        presets = [
            (0, "Windows 11 — классическая сетка закреплённых приложений и строка поиска"),
            (1, "Windows 10 — список всех программ слева и живые плитки справа"),
            (2, "Компактный — быстрая навигация по категориям приложений"),
            (3, "Минималистичный — только закреплённые значки и поиск без лишних панелей")
        ]
        for idx, desc in presets:
            rb = QRadioButton(desc)
            if idx == 0:
                rb.setChecked(True)
            self.preset_group.addButton(rb, idx)
            l2.addWidget(rb)
        l2.addStretch()
        self.stack.addWidget(p2)

        # Шаг 3: Доустановка программ
        p3 = QWidget()
        l3 = QVBoxLayout(p3)
        l3.setSpacing(8)
        t3 = QLabel("Полезные программы и игры")
        t3.setObjectName("PageTitle")
        l3.addWidget(t3)
        s3 = QLabel("Отметьте приложения, которые нужно сразу доустановить из репозитория:")
        s3.setObjectName("PageSub")
        l3.addWidget(s3)

        self.pkg_checks = [
            (QCheckBox("Steam + GameMode + MangoHud (игровой набор)"), ["steam", "gamemode", "mangohud"]),
            (QCheckBox("Discord (общение и голосовые каналы)"), ["discord"]),
            (QCheckBox("VLC + OBS Studio (медиаплеер и запись экрана)"), ["vlc", "obs-studio"]),
            (QCheckBox("LibreOffice Fresh (офисный пакет)"), ["libreoffice-fresh"]),
        ]
        for chk, _ in self.pkg_checks:
            l3.addWidget(chk)

        l3.addSpacing(6)
        l3.addWidget(QLabel("Дополнительные пакеты через пробел (необязательно):"))
        self.custom_pkgs = QLineEdit()
        self.custom_pkgs.setPlaceholderText("например: btop telegram-desktop")
        l3.addWidget(self.custom_pkgs)
        l3.addStretch()
        self.stack.addWidget(p3)

        # Шаг 4: Применение настроек
        p4 = QWidget()
        l4 = QVBoxLayout(p4)
        l4.setSpacing(14)
        l4.addStretch()
        t4 = QLabel("Подготовка рабочего стола...")
        t4.setObjectName("PageTitle")
        t4.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l4.addWidget(t4)

        self.final_status = QLabel("Подождите немного, применяем ваши параметры...")
        self.final_status.setObjectName("PageSub")
        self.final_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l4.addWidget(self.final_status)

        self.pbar = QProgressBar()
        self.pbar.setRange(0, 0)
        l4.addWidget(self.pbar)
        l4.addStretch()
        self.stack.addWidget(p4)

        # Нижняя панель навигации
        nav = QHBoxLayout()
        self.step_indicator = QLabel("Шаг 1 из 4")
        self.step_indicator.setObjectName("PageSub")
        nav.addWidget(self.step_indicator)
        nav.addStretch()

        self.btn_back = QPushButton("Назад")
        self.btn_back.clicked.connect(self.go_back)
        nav.addWidget(self.btn_back)

        self.btn_next = QPushButton("Далее")
        self.btn_next.setObjectName("PrimaryBtn")
        self.btn_next.clicked.connect(self.go_next)
        nav.addWidget(self.btn_next)
        main_layout.addLayout(nav)

        self.scan_wifi()
        self.update_nav()

    def toggle_keyboard(self):
        subprocess.Popen(
            "qdbus6 org.kde.keyboard /Layouts switchToNextLayout 2>/dev/null || "
            "qdbus org.kde.keyboard /Layouts switchToNextLayout 2>/dev/null || true",
            shell=True
        )

    def scan_wifi(self):
        self.wifi_list.clear()
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi", "list"],
                text=True, stderr=subprocess.DEVNULL
            )
            seen = set()
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) >= 2 and parts[0] and parts[0] not in seen:
                    seen.add(parts[0])
                    sec = parts[2] if len(parts) > 2 and parts[2] else "Открытая"
                    item = QListWidgetItem(f"{parts[0]}   (Сигнал: {parts[1]}% • {sec})")
                    item.setData(Qt.ItemDataRole.UserRole, parts[0])
                    self.wifi_list.addItem(item)
        except Exception:
            pass
        if self.wifi_list.count() == 0:
            self.wifi_list.addItem("Wi-Fi сети не найдены или используется проводной интернет (Ethernet)")

    def connect_wifi(self):
        item = self.wifi_list.currentItem()
        if not item:
            return
        ssid = item.data(Qt.ItemDataRole.UserRole)
        if not ssid:
            return
        pw = self.wifi_pass.text()
        if self.preview:
            QMessageBox.information(self, "Preview", f"Имитация подключения к Wi-Fi: {ssid}")
            return
        cmd = ["nmcli", "dev", "wifi", "connect", ssid]
        if pw:
            cmd += ["password", pw]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            QMessageBox.information(self, "Сеть", f"Успешно подключено к {ssid}!")
        else:
            QMessageBox.warning(self, "Ошибка Wi-Fi", res.stderr or "Не удалось подключиться.")

    def update_nav(self):
        idx = self.stack.currentIndex()
        self.btn_back.setVisible(0 < idx < 4)
        if idx < 3:
            self.step_indicator.setText(f"Шаг {idx + 1} из 4")
            self.btn_next.setText("Далее")
            self.btn_next.setVisible(True)
        elif idx == 3:
            self.step_indicator.setText("Шаг 4 из 4")
            self.btn_next.setText("Завершить")
            self.btn_next.setVisible(True)
        else:
            self.step_indicator.setText("Применение параметров...")
            self.btn_next.setVisible(False)

    def go_back(self):
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
            self.update_nav()

    def go_next(self):
        idx = self.stack.currentIndex()
        if idx < 3:
            self.stack.setCurrentIndex(idx + 1)
            self.update_nav()
        elif idx == 3:
            self.finish_oobe()

    def finish_oobe(self):
        self.stack.setCurrentIndex(4)
        self.update_nav()

        preset_idx = self.preset_group.checkedId()
        pkgs = []
        for chk, plist in self.pkg_checks:
            if chk.isChecked():
                pkgs.extend(plist)
        extra = self.custom_pkgs.text().strip().split()
        pkgs.extend(extra)

        self.worker = SetupWorker(preset_idx, pkgs, preview=self.preview)
        self.worker.status_signal.connect(self.final_status.setText)
        self.worker.done_signal.connect(self.on_done)
        self.worker.start()

    def on_done(self, ok, msg):
        if ok:
            QMessageBox.information(self, "Redvision OS", "Первоначальная настройка завершена! Приятной работы.")
            self.close()
        else:
            QMessageBox.warning(self, "Ошибка", msg)
            self.stack.setCurrentIndex(3)
            self.update_nav()


if __name__ == "__main__":
    preview_mode = "--preview" in sys.argv
    pending = os.path.expanduser("~/.config/redvision-oobe-pending")
    if not preview_mode and not os.path.exists(pending):
        sys.exit(0)

    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_STYLE)
    win = RedvisionOOBE(preview=preview_mode)
    win.show()
    sys.exit(app.exec())
