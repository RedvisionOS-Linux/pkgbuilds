import sys
import os
import json
import subprocess
import time
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QComboBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QLineEdit, QCheckBox, QProgressBar,
    QMessageBox, QFrame, QTextEdit, QFileDialog, QGridLayout
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

QSS_STYLE = """
QMainWindow, QWidget#MainBg {
    background-color: #181818;
    color: #F3F3F3;
    font-family: 'JetBrainsMono Nerd Font', 'Segoe UI', sans-serif;
    font-size: 13px;
}
QFrame#Sidebar {
    background-color: #202020;
    border-right: 1px solid #2D2D2D;
}
QLabel#BrandTitle {
    font-size: 18px;
    font-weight: bold;
    color: #FF2C2C;
}
QLabel#PageTitle {
    font-size: 20px;
    font-weight: bold;
    color: #FFFFFF;
}
QLabel#PageSub {
    font-size: 12px;
    color: #AAAAAA;
}
QLabel#StepItem {
    padding: 9px 12px;
    border-radius: 6px;
    color: #999999;
    font-size: 13px;
}
QLabel#StepItemActive {
    padding: 9px 12px;
    border-radius: 6px;
    background-color: rgba(255, 44, 44, 0.16);
    border-left: 3px solid #FF2C2C;
    color: #FFFFFF;
    font-weight: bold;
    font-size: 13px;
}
QComboBox, QLineEdit {
    background-color: #252525;
    border: 1px solid #3A3A3A;
    border-bottom: 2px solid #555555;
    border-radius: 5px;
    padding: 7px 10px;
    color: #FFFFFF;
}
QComboBox:focus, QLineEdit:focus {
    border-bottom: 2px solid #FF2C2C;
}
QTableWidget {
    background-color: #202020;
    border: 1px solid #323232;
    border-radius: 6px;
    gridline-color: #2C2C2C;
    selection-background-color: rgba(255, 44, 44, 0.28);
    selection-color: #FFFFFF;
}
QHeaderView::section {
    background-color: #262626;
    color: #CCCCCC;
    padding: 7px;
    border: none;
    border-bottom: 1px solid #383838;
    font-weight: bold;
}
QPushButton {
    background-color: #2B2B2B;
    border: 1px solid #3D3D3D;
    border-radius: 5px;
    padding: 7px 16px;
    color: #FFFFFF;
}
QPushButton:hover {
    background-color: #353535;
}
QPushButton:disabled {
    color: #666666;
    background-color: #202020;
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
QPushButton#LangBtn {
    background-color: #262626;
    border: 1px solid #444444;
    border-radius: 4px;
    padding: 4px 10px;
    font-weight: bold;
    color: #FF2C2C;
}
QProgressBar {
    background-color: #2A2A2A;
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #FF2C2C;
    border-radius: 4px;
}
QTextEdit#LogBox {
    background-color: #121212;
    border: 1px solid #2C2C2C;
    border-radius: 5px;
    color: #BBBBBB;
    font-size: 11px;
}
QCheckBox {
    spacing: 8px;
    color: #E5E5E5;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #555555;
    background-color: #252525;
}
QCheckBox::indicator:checked {
    background-color: #FF2C2C;
    border-color: #FF2C2C;
}
"""


class InstallWorker(QThread):
    progress = pyqtSignal(int, str)
    log_msg = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, cfg, preview=False):
        super().__init__()
        self.cfg = cfg
        self.preview = preview

    def run_cmd(self, cmd, check=True):
        if self.preview:
            self.log_msg.emit(f"[PREVIEW] $ {cmd}")
            time.sleep(0.15)
            return
        self.log_msg.emit(f"$ {cmd}")
        proc = subprocess.Popen(
            cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        for line in proc.stdout:
            line = line.strip()
            if line:
                self.log_msg.emit(line)
        proc.wait()
        if check and proc.returncode != 0:
            raise RuntimeError(f"Ошибка выполнения команды ({proc.returncode}): {cmd}")

    def run(self):
        try:
            mode = self.cfg["mode"]
            target_dev = self.cfg["target_dev"]
            efi_dev = self.cfg.get("efi_dev", "")
            fs_type = self.cfg["fs_type"]
            swap_gb = self.cfg["swap_gb"]
            gpu_driver = self.cfg["gpu_driver"]
            use_zram = self.cfg["use_zram"]
            use_flatpak = self.cfg["use_flatpak"]
            extra_pkgs = self.cfg["extra_pkgs"]
            username = self.cfg["username"]
            password = self.cfg["password"]
            hostname = self.cfg["hostname"]
            timezone = self.cfg["timezone"]
            locale = self.cfg["locale"]
            autologin = self.cfg["autologin"]
            use_osprober = self.cfg["osprober"]

            self.progress.emit(5, "Подготовка разделов диска...")
            self.run_cmd("umount -R /mnt 2>/dev/null || true", check=False)

            if mode == "wipe_disk":
                self.run_cmd(f"parted -s {target_dev} mklabel gpt")
                self.run_cmd(f"parted -s {target_dev} mkpart EFI fat32 1MiB 513MiB")
                self.run_cmd(f"parted -s {target_dev} set 1 esp on")
                self.run_cmd(f"parted -s {target_dev} mkpart ROOT {fs_type} 513MiB 100%")
                if not self.preview:
                    time.sleep(1.5)
                sep = "p" if ("nvme" in target_dev or "mmcblk" in target_dev) else ""
                efi_part = f"{target_dev}{sep}1"
                root_part = f"{target_dev}{sep}2"
                self.run_cmd(f"mkfs.fat -F32 {efi_part}")
            else:
                root_part = target_dev
                efi_part = efi_dev

            self.progress.emit(14, f"Форматирование корневого раздела ({fs_type.upper()})...")
            if fs_type == "btrfs":
                self.run_cmd(f"mkfs.btrfs -f {root_part}")
                pass
                for sub in ["@", "@home", "@cache", "@log"]:
                    self.run_cmd(f"btrfs subvolume create /mnt/{sub}")
                self.run_cmd("umount /mnt")
                opts = "noatime,compress=zstd:3,space_cache=v2"
                self.run_cmd(f"mount -o {opts},subvol=@ {root_part} /mnt")
                self.run_cmd("mkdir -p /mnt/home /mnt/var/cache /mnt/var/log")
                self.run_cmd(f"mount -o {opts},subvol=@home {root_part} /mnt/home")
                self.run_cmd(f"mount -o {opts},subvol=@cache {root_part} /mnt/var/cache")
                self.run_cmd(f"mount -o {opts},subvol=@log {root_part} /mnt/var/log")
            else:
                self.run_cmd(f"mkfs.ext4 -F {root_part}")

            self.run_cmd(f"mount {root_part} /mnt")
            if efi_part:
                self.run_cmd("mkdir -p /mnt/boot/efi")
                self.run_cmd(f"mount {efi_part} /mnt/boot/efi")

            self.progress.emit(22, "Копирование файлов Redvision OS...")
            sfs_path = "/run/archiso/bootmnt/arch/x86_64/airootfs.sfs"
            if not self.preview and not os.path.exists(sfs_path):
                raise RuntimeError(f"Не найден образ системы: {sfs_path}")

            self.run_cmd(f"unsquashfs -f -d /mnt {sfs_path}")

            self.progress.emit(55, "Копирование ядра и генерация fstab...")
            self.run_cmd("cp -f /run/archiso/bootmnt/arch/boot/x86_64/vmlinuz-linux-zen /mnt/boot/vmlinuz-linux-zen")
            self.run_cmd("genfstab -U /mnt >> /mnt/etc/fstab")

            if swap_gb > 0:
                self.progress.emit(62, f"Создание файла подкачки ({swap_gb} ГБ)...")
                self.run_cmd(f"dd if=/dev/zero of=/mnt/swapfile bs=1M count={swap_gb * 1024} status=progress")
                self.run_cmd("chmod 600 /mnt/swapfile")
                self.run_cmd("mkswap /mnt/swapfile")
                self.run_cmd("echo '/swapfile none swap defaults 0 0' >> /mnt/etc/fstab")

            self.progress.emit(68, "Настройка учётной записи, локали и часового пояса...")
            self.run_cmd(f"arch-chroot /mnt ln -sf /usr/share/zoneinfo/{timezone} /etc/localtime")
            self.run_cmd("arch-chroot /mnt hwclock --systohc")
            self.run_cmd(f"sed -i 's/^#{locale}/{locale}/' /mnt/etc/locale.gen")
            self.run_cmd("sed -i 's/^#en_US.UTF-8/en_US.UTF-8/' /mnt/etc/locale.gen")
            self.run_cmd("arch-chroot /mnt locale-gen")

            if not self.preview:
                with open("/mnt/etc/locale.conf", "w") as f:
                    f.write(f"LANG={locale}\n")
                with open("/mnt/etc/hostname", "w") as f:
                    f.write(f"{hostname}\n")

            self.run_cmd("arch-chroot /mnt userdel -r liveuser 2>/dev/null || true", check=False)
            self.run_cmd("rm -f /mnt/etc/sddm.conf.d/autologin.conf")

            self.run_cmd(f"arch-chroot /mnt userdel -r {username} 2>/dev/null || true", check=False)
            self.run_cmd(f"arch-chroot /mnt useradd -m -G wheel -s /bin/bash {username}")
            self.run_cmd(f"echo '{username}:{password}' | arch-chroot /mnt chpasswd")
            self.run_cmd(f"echo 'root:{password}' | arch-chroot /mnt chpasswd")

            if autologin and not self.preview:
                os.makedirs("/mnt/etc/sddm.conf.d", exist_ok=True)
                with open("/mnt/etc/sddm.conf.d/autologin.conf", "w") as f:
                    f.write(f"[Autologin]\nUser={username}\nSession=plasma\n")

            pkgs_to_install = []
            if use_zram:
                pkgs_to_install.append("zram-generator")
            if use_flatpak:
                pkgs_to_install.append("flatpak")
            pkgs_to_install.extend(extra_pkgs)

            if pkgs_to_install:
                self.progress.emit(75, "Установка выбранных программ и пакетов...")
                pkg_str = " ".join(pkgs_to_install)
                self.run_cmd(f"arch-chroot /mnt pacman -Sy --noconfirm --needed {pkg_str}", check=False)

            if use_zram and not self.preview:
                os.makedirs("/mnt/etc/systemd", exist_ok=True)
                with open("/mnt/etc/systemd/zram-generator.conf", "w") as f:
                    f.write("[zram0]\nzram-size = ram / 2\ncompression-algorithm = zstd\n")

            self.progress.emit(85, "Сборка initramfs и настройка видеодрайвера...")
            if gpu_driver == "nvidia":
                self.run_cmd("sed -i 's/^MODULES=(/MODULES=(nvidia nvidia_modeset nvidia_uvm nvidia_drm /' /mnt/etc/mkinitcpio.conf")
            self.run_cmd("arch-chroot /mnt mkinitcpio -P")

            self.progress.emit(92, "Установка загрузчика GRUB...")
            if use_osprober:
                self.run_cmd("sed -i 's/^#GRUB_DISABLE_OS_PROBER=false/GRUB_DISABLE_OS_PROBER=false/' /mnt/etc/default/grub")
            self.run_cmd("sed -i 's/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR=\"Redvision OS\"/' /mnt/etc/default/grub")

            if os.path.isdir("/sys/firmware/efi"):
                self.run_cmd("arch-chroot /mnt grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=RedvisionOS --removable")
            else:
                base_disk = target_dev.rstrip("0123456789")
                if base_disk.endswith("p"):
                    base_disk = base_disk[:-1]
                self.run_cmd(f"arch-chroot /mnt grub-install --target=i386-pc {base_disk}")

            self.run_cmd("grep -q ^GRUB_COLOR_HIGHLIGHT /mnt/etc/default/grub || echo 'GRUB_COLOR_NORMAL=\"light-gray/black\"\nGRUB_COLOR_HIGHLIGHT=\"white/red\"\nGRUB_SAVEDEFAULT=true\nGRUB_DEFAULT=saved' >> /mnt/etc/default/grub")
            self.run_cmd("grep -q ^GRUB_THEME /mnt/etc/default/grub || echo 'GRUB_THEME=\"/usr/share/grub/themes/redvision/theme.txt\"\nGRUB_GFXMODE=1920x1080,auto' >> /mnt/etc/default/grub")
            self.run_cmd("arch-chroot /mnt grub-mkconfig -o /boot/grub/grub.cfg")
            self.run_cmd("arch-chroot /mnt systemctl enable NetworkManager sddm bluetooth")

            self.progress.emit(100, "Установка Redvision OS успешно завершена!")
            self.run_cmd("umount -R /mnt 2>/dev/null || true", check=False)
            self.finished.emit(True, "Система готова к работе. Вы можете перезагрузить компьютер.")
        except Exception as e:
            self.finished.emit(False, str(e))


class RedvisionInstaller(QMainWindow):
    def __init__(self, preview=False):
        super().__init__()
        self.preview = preview
        title = "Установка Redvision OS [PREVIEW MODE]" if preview else "Установка Redvision OS"
        self.setWindowTitle(title)
        self.setFixedSize(980, 600)
        self.disk_rows = []
        self.current_lang_code = "RU"

        central = QWidget()
        central.setObjectName("MainBg")
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Левая навигационная колонка
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(235)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(18, 22, 18, 22)
        side_layout.setSpacing(6)

        brand = QLabel("REDVISION OS")
        brand.setObjectName("BrandTitle")
        side_layout.addWidget(brand)

        ver_lbl = QLabel("Мастер установки • Rolling")
        ver_lbl.setObjectName("PageSub")
        side_layout.addWidget(ver_lbl)
        side_layout.addSpacing(18)

        self.step_labels = []
        steps_names = [
            "1. Язык и время",
            "2. Выбор диска",
            "3. Система и драйверы",
            "4. Программы и софт",
            "5. Учётная запись",
            "6. Сводка",
            "7. Установка"
        ]
        for s in steps_names:
            lbl = QLabel(s)
            lbl.setObjectName("StepItem")
            side_layout.addWidget(lbl)
            self.step_labels.append(lbl)

        side_layout.addStretch()
        if preview:
            prev_badge = QLabel("БЕЗОПАСНЫЙ ТЕСТ (--preview)")
            prev_badge.setStyleSheet("color: #FF9800; font-size: 11px; font-weight: bold;")
            side_layout.addWidget(prev_badge)

        root_layout.addWidget(sidebar)

        # Правая рабочая область
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(28, 22, 28, 20)
        right_layout.setSpacing(12)

        # Верхняя полоса с кнопкой переключения раскладки RU / EN
        top_bar = QHBoxLayout()
        top_bar.addStretch()
        self.btn_lang = QPushButton("Раскладка: RU")
        self.btn_lang.setObjectName("LangBtn")
        self.btn_lang.setToolTip("Переключить раскладку клавиатуры (RU / EN)")
        self.btn_lang.clicked.connect(self.toggle_keyboard_layout)
        top_bar.addWidget(self.btn_lang)
        right_layout.addLayout(top_bar)

        self.stack = QStackedWidget()
        right_layout.addWidget(self.stack)

        # Шаг 0: Язык и время
        p0 = QWidget()
        l0 = QVBoxLayout(p0)
        l0.setSpacing(12)
        t0 = QLabel("Выберите язык и региональные параметры")
        t0.setObjectName("PageTitle")
        l0.addWidget(t0)
        s0 = QLabel("Эти параметры будут применены к установленной системе Redvision OS.")
        s0.setObjectName("PageSub")
        l0.addWidget(s0)
        l0.addSpacing(8)

        l0.addWidget(QLabel("Язык системы:"))
        self.combo_lang = QComboBox()
        self.combo_lang.addItem("Русский (Россия) — ru_RU.UTF-8", "ru_RU.UTF-8")
        self.combo_lang.addItem("English (United States) — en_US.UTF-8", "en_US.UTF-8")
        l0.addWidget(self.combo_lang)

        l0.addWidget(QLabel("Часовой пояс:"))
        self.combo_tz = QComboBox()
        for tz in [
            "Asia/Novosibirsk", "Europe/Moscow", "Asia/Yekaterinburg",
            "Asia/Krasnoyarsk", "Asia/Irkutsk", "Asia/Vladivostok", "UTC"
        ]:
            self.combo_tz.addItem(tz, tz)
        l0.addWidget(self.combo_tz)
        l0.addStretch()
        self.stack.addWidget(p0)

        # Шаг 1: Выбор диска
        p1 = QWidget()
        l1 = QVBoxLayout(p1)
        l1.setSpacing(10)
        t1 = QLabel("Выберите место для установки Redvision OS")
        t1.setObjectName("PageTitle")
        l1.addWidget(t1)
        s1 = QLabel("Выберите целый диск (полная очистка с авторазметкой) или готовый раздел рядом с Windows.")
        s1.setObjectName("PageSub")
        s1.setWordWrap(True)
        l1.addWidget(s1)

        self.disk_table = QTableWidget(0, 4)
        self.disk_table.setHorizontalHeaderLabels(["Устройство", "Размер", "Режим / Тип", "ФС и метка"])
        self.disk_table.verticalHeader().setVisible(False)
        header = self.disk_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.disk_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.disk_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.disk_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.disk_table.itemSelectionChanged.connect(self.on_disk_selected)
        l1.addWidget(self.disk_table)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(8)
        opts_row.addWidget(QLabel("ФС:"))
        self.combo_fs = QComboBox()
        self.combo_fs.addItem("EXT4", "ext4")
        self.combo_fs.addItem("Btrfs", "btrfs")
        opts_row.addWidget(self.combo_fs)

        opts_row.addWidget(QLabel("EFI (для раздела):"))
        self.combo_efi = QComboBox()
        self.combo_efi.setMinimumWidth(210)
        opts_row.addWidget(self.combo_efi)

        btn_refresh = QPushButton("Обновить")
        btn_refresh.clicked.connect(self.load_disks)
        opts_row.addWidget(btn_refresh)
        l1.addLayout(opts_row)
        self.stack.addWidget(p1)

        # Шаг 2: Система и драйверы
        p2 = QWidget()
        l2 = QVBoxLayout(p2)
        l2.setSpacing(12)
        t2 = QLabel("Параметры системы и оборудования")
        t2.setObjectName("PageTitle")
        l2.addWidget(t2)
        s2 = QLabel("Настройте видеодрайверы, подкачку и системные модули Redvision OS.")
        s2.setObjectName("PageSub")
        l2.addWidget(s2)

        l2.addWidget(QLabel("Видеодрайвер по умолчанию:"))
        self.combo_gpu = QComboBox()
        self.combo_gpu.addItem("NVIDIA (проприетарный DKMS + Wayland DRM)", "nvidia")
        self.combo_gpu.addItem("AMD / Intel (открытый стек Mesa + Vulkan)", "mesa")
        l2.addWidget(self.combo_gpu)

        l2.addWidget(QLabel("Файл подкачки (Swapfile):"))
        self.combo_swap = QComboBox()
        self.combo_swap.addItem("Без файла подкачки (только ZRAM)", 0)
        self.combo_swap.addItem("4 ГБ Swapfile", 4)
        self.combo_swap.addItem("8 ГБ Swapfile", 8)
        self.combo_swap.addItem("16 ГБ Swapfile", 16)
        l2.addWidget(self.combo_swap)

        self.chk_zram = QCheckBox("Включить сжатие оперативной памяти ZRAM (рекомендуется)")
        self.chk_zram.setChecked(True)
        l2.addWidget(self.chk_zram)

        self.chk_flatpak = QCheckBox("Добавить поддержку Flatpak и Flathub")
        self.chk_flatpak.setChecked(True)
        l2.addWidget(self.chk_flatpak)

        self.chk_osprober = QCheckBox("Найти и добавить Windows / другие ОС в меню GRUB")
        self.chk_osprober.setChecked(True)
        l2.addWidget(self.chk_osprober)
        l2.addStretch()
        self.stack.addWidget(p2)

        # Шаг 3: Программы и софт
        p3 = QWidget()
        l3 = QVBoxLayout(p3)
        l3.setSpacing(10)
        t3 = QLabel("Дополнительные программы и утилиты")
        t3.setObjectName("PageTitle")
        l3.addWidget(t3)
        s3 = QLabel("Выберите приложения, которые будут автоматически установлены в систему:")
        s3.setObjectName("PageSub")
        l3.addWidget(s3)

        grid_apps = QGridLayout()
        grid_apps.setSpacing(10)
        self.chk_ayugram = QCheckBox("AyuGram Desktop (Telegram)")
        self.chk_discord = QCheckBox("Discord")
        self.chk_gaming = QCheckBox("Игровой набор (Steam + GameMode + MangoHud)")
        self.chk_media = QCheckBox("Мультимедиа (VLC + OBS Studio)")
        self.chk_office = QCheckBox("Офисный пакет (LibreOffice Fresh)")
        self.chk_zapret = QCheckBox("Утилиты обхода блокировок (Zapret)")

        grid_apps.addWidget(self.chk_ayugram, 0, 0)
        grid_apps.addWidget(self.chk_discord, 0, 1)
        grid_apps.addWidget(self.chk_gaming, 1, 0)
        grid_apps.addWidget(self.chk_media, 1, 1)
        grid_apps.addWidget(self.chk_office, 2, 0)
        grid_apps.addWidget(self.chk_zapret, 2, 1)
        l3.addLayout(grid_apps)

        l3.addSpacing(8)
        l3.addWidget(QLabel("Свои пакеты из репозиториев Arch / Redvision (через пробел):"))
        self.edit_custom_pkgs = QLineEdit()
        self.edit_custom_pkgs.setPlaceholderText("например: btop fastfetch neovim code")
        l3.addWidget(self.edit_custom_pkgs)
        l3.addStretch()
        self.stack.addWidget(p3)

        # Шаг 4: Учётная запись
        p4 = QWidget()
        l4 = QVBoxLayout(p4)
        l4.setSpacing(10)
        t4 = QLabel("Кто будет использовать этот компьютер?")
        t4.setObjectName("PageTitle")
        l4.addWidget(t4)
        s4 = QLabel("Создайте локальную учётную запись администратора.")
        s4.setObjectName("PageSub")
        l4.addWidget(s4)

        l4.addWidget(QLabel("Имя пользователя (латиницей, без пробелов):"))
        self.edit_user = QLineEdit()
        self.edit_user.setPlaceholderText("например: user")
        l4.addWidget(self.edit_user)

        l4.addWidget(QLabel("Пароль (используется также для sudo и root):"))
        self.edit_pass = QLineEdit()
        self.edit_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_pass.setPlaceholderText("Введите пароль")
        l4.addWidget(self.edit_pass)

        l4.addWidget(QLabel("Имя компьютера (Hostname):"))
        self.edit_host = QLineEdit("redvision-pc")
        l4.addWidget(self.edit_host)

        self.chk_autologin = QCheckBox("Входить автоматически без запроса пароля в SDDM")
        self.chk_autologin.setChecked(True)
        l4.addWidget(self.chk_autologin)
        l4.addStretch()
        self.stack.addWidget(p4)

        # Шаг 5: Сводка
        p5 = QWidget()
        l5 = QVBoxLayout(p5)
        l5.setSpacing(12)
        t5 = QLabel("Всё готово к установке")
        t5.setObjectName("PageTitle")
        l5.addWidget(t5)
        s5 = QLabel("Проверьте выбранные параметры перед началом записи на диск:")
        s5.setObjectName("PageSub")
        l5.addWidget(s5)

        self.summary_label = QLabel()
        self.summary_label.setStyleSheet("background-color: #222222; padding: 14px; border-radius: 6px; line-height: 155%;")
        self.summary_label.setWordWrap(True)
        l5.addWidget(self.summary_label)
        l5.addStretch()
        self.stack.addWidget(p5)

        # Шаг 6: Установка
        p6 = QWidget()
        l6 = QVBoxLayout(p6)
        l6.setSpacing(10)
        t6 = QLabel("Установка Redvision OS")
        t6.setObjectName("PageTitle")
        l6.addWidget(t6)

        self.status_lbl = QLabel("Подготовка...")
        self.status_lbl.setObjectName("PageSub")
        l6.addWidget(self.status_lbl)

        self.pct_lbl = QLabel("0%")
        self.pct_lbl.setStyleSheet("font-size: 32px; font-weight: bold; color: #FF2C2C;")
        self.pct_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l6.addWidget(self.pct_lbl)

        self.pbar = QProgressBar()
        self.pbar.setRange(0, 100)
        self.pbar.setValue(0)
        l6.addWidget(self.pbar)

        self.log_box = QTextEdit()
        self.log_box.setObjectName("LogBox")
        self.log_box.setReadOnly(True)
        l6.addWidget(self.log_box)
        self.stack.addWidget(p6)

        # Нижняя панель кнопок
        nav_row = QHBoxLayout()
        self.btn_save_log = QPushButton("Сохранить лог")
        self.btn_save_log.setVisible(False)
        self.btn_save_log.clicked.connect(self.save_log_file)
        nav_row.addWidget(self.btn_save_log)

        nav_row.addStretch()
        self.btn_back = QPushButton("Назад")
        self.btn_back.clicked.connect(self.go_back)
        nav_row.addWidget(self.btn_back)

        self.btn_next = QPushButton("Далее")
        self.btn_next.setObjectName("PrimaryBtn")
        self.btn_next.clicked.connect(self.go_next)
        nav_row.addWidget(self.btn_next)
        right_layout.addLayout(nav_row)

        root_layout.addWidget(right_panel)
        self.load_disks()
        self.update_ui_state()

    def toggle_keyboard_layout(self):
        self.current_lang_code = "EN" if self.current_lang_code == "RU" else "RU"
        self.btn_lang.setText(f"Раскладка: {self.current_lang_code}")
        subprocess.Popen(
            "qdbus6 org.kde.keyboard /Layouts switchToNextLayout 2>/dev/null || setxkbmap -layout us,ru -option grp:alt_shift_toggle 2>/dev/null || true",
            shell=True
        )

    def load_disks(self):
        self.disk_table.setRowCount(0)
        self.disk_rows = []
        self.combo_efi.clear()
        self.combo_efi.addItem("Не требуется / Авто", "")
        win_efi_idx = -1

        try:
            out = subprocess.check_output(["lsblk", "-b", "-J", "-o", "NAME,PATH,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINT"], text=True)
            data = json.loads(out)
            for dev in data.get("blockdevices", []):
                if dev.get("type") not in ("disk", "part"):
                    continue
                if dev.get("name", "").startswith(("loop", "zram", "sr")):
                    continue
                self.add_disk_row(dev, is_part=False)
                for ch in dev.get("children", []):
                    efi_added = self.add_disk_row(ch, is_part=True)
                    if efi_added and win_efi_idx == -1:
                        win_efi_idx = self.combo_efi.count() - 1
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось получить список дисков: {e}")

        if win_efi_idx != -1:
            self.combo_efi.setCurrentIndex(win_efi_idx)

        if self.disk_table.rowCount() > 0:
            self.disk_table.selectRow(0)

    def format_size(self, size_bytes):
        try:
            b = float(size_bytes)
            for unit in ["Б", "КБ", "МБ", "ГБ", "ТБ"]:
                if b < 1024.0:
                    return f"{b:.1f} {unit}"
                b /= 1024.0
        except Exception:
            pass
        return str(size_bytes)

    def add_disk_row(self, dev, is_part):
        path = dev.get("path", "")
        raw_bytes = int(dev.get("size") or 0)
        size_str = self.format_size(raw_bytes)
        dtype = "Раздел" if is_part else "Весь диск (GPT)"
        fstype = dev.get("fstype") or "Не размечен"
        label = dev.get("label") or ""
        mp = dev.get("mountpoint") or ""
        info = f"{fstype} {label} {mp}".strip()

        is_efi = False
        if fstype.lower() == "vfat" and is_part and raw_bytes < 2 * 1024**3:
            tag = " [EFI / Windows]" if ("/efi" in mp or raw_bytes >= 90 * 1024**2) else ""
            self.combo_efi.addItem(f"{path} ({size_str}){tag}", path)
            is_efi = True

        row = self.disk_table.rowCount()
        self.disk_table.insertRow(row)
        prefix = "  └─ " if is_part else "💿 "
        self.disk_table.setItem(row, 0, QTableWidgetItem(prefix + path))
        self.disk_table.setItem(row, 1, QTableWidgetItem(size_str))
        self.disk_table.setItem(row, 2, QTableWidgetItem(dtype))
        self.disk_table.setItem(row, 3, QTableWidgetItem(info))
        self.disk_rows.append({"path": path, "is_part": is_part, "mp": mp, "bytes": raw_bytes})
        return is_efi

    def on_disk_selected(self):
        rows = self.disk_table.selectionModel().selectedRows()
        if not rows:
            return
        info = self.disk_rows[rows[0].row()]
        self.combo_efi.setEnabled(info["is_part"])

    def update_ui_state(self):
        idx = self.stack.currentIndex()
        for i, lbl in enumerate(self.step_labels):
            lbl.setObjectName("StepItemActive" if i == idx else "StepItem")
            lbl.style().unpolish(lbl)
            lbl.style().polish(lbl)

        self.btn_back.setVisible(0 < idx < 6)
        self.btn_save_log.setVisible(idx == 6)

        if idx == 5:
            self.btn_next.setVisible(True)
            self.btn_next.setText("Установить")
        elif idx == 6:
            self.btn_next.setVisible(False)
        else:
            self.btn_next.setVisible(True)
            self.btn_next.setText("Далее")

    def go_back(self):
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
            self.update_ui_state()

    def collect_extra_packages(self):
        pkgs = []
        if self.chk_ayugram.isChecked():
            pkgs.append("ayugram-desktop")
        if self.chk_discord.isChecked():
            pkgs.append("discord")
        if self.chk_gaming.isChecked():
            pkgs.extend(["steam", "gamemode", "mangohud"])
        if self.chk_media.isChecked():
            pkgs.extend(["vlc", "obs-studio"])
        if self.chk_office.isChecked():
            pkgs.append("libreoffice-fresh")
        if self.chk_zapret.isChecked():
            pkgs.append("zapret")
        custom = self.edit_custom_pkgs.text().strip()
        if custom:
            pkgs.extend([p for p in custom.split() if p.isalnum() or "-" in p or "_" in p])
        return pkgs

    def go_next(self):
        idx = self.stack.currentIndex()
        if idx == 1:
            rows = self.disk_table.selectionModel().selectedRows()
            if not rows:
                QMessageBox.warning(self, "Внимание", "Выберите диск или раздел для установки.")
                return
            sel = self.disk_rows[rows[0].row()]
            if "/run/archiso" in sel["mp"] and not self.preview:
                QMessageBox.critical(self, "Ошибка", "Нельзя установить систему на саму загрузочную флешку!")
                return
            if sel["bytes"] > 0 and sel["bytes"] < 12 * 1024**3 and not self.preview:
                QMessageBox.warning(self, "Мало места", "Выбранный диск или раздел меньше 12 ГБ. Выберите раздел большего размера.")
                return
        elif idx == 4:
            user = self.edit_user.text().strip()
            pw = self.edit_pass.text()
            if not user or not user.isalnum():
                QMessageBox.warning(self, "Внимание", "Введите корректное имя пользователя (только латинские буквы и цифры).")
                return
            if len(pw) < 3:
                QMessageBox.warning(self, "Внимание", "Введите пароль (минимум 3 символа).")
                return
            self.build_summary()
        elif idx == 5:
            self.start_install()
            return

        self.stack.setCurrentIndex(idx + 1)
        self.update_ui_state()

    def build_summary(self):
        row = self.disk_table.selectionModel().selectedRows()[0].row()
        sel = self.disk_rows[row]
        mode_txt = "Полная очистка диска и авторазметка GPT (EFI + Корень)" if not sel["is_part"] else f"В раздел {sel['path']} (EFI: {self.combo_efi.currentData() or 'не выбран'})"
        extras = self.collect_extra_packages()
        extras_txt = ", ".join(extras) if extras else "Базовый набор"
        swap_val = self.combo_swap.currentData()
        swap_txt = f"{swap_val} ГБ" if swap_val > 0 else "Нет (только ZRAM)"

        self.summary_label.setText(
            f"<b>Целевое устройство:</b> {sel['path']} ({self.format_size(sel['bytes'])})<br>"
            f"<b>Режим разметки:</b> {mode_txt}<br>"
            f"<b>ФС / Swap:</b> {self.combo_fs.currentData().upper()} / {swap_txt}<br>"
            f"<b>Видеодрайвер:</b> {self.combo_gpu.currentText()}<br>"
            f"<b>Доп. пакеты:</b> {extras_txt}<br>"
            f"<b>Пользователь:</b> {self.edit_user.text().strip()} (ПК: {self.edit_host.text().strip()})<br>"
            f"<b>Локаль / Время:</b> {self.combo_lang.currentData()} / {self.combo_tz.currentData()}"
        )

    def start_install(self):
        if os.geteuid() != 0 and not self.preview:
            QMessageBox.critical(self, "Требуются права root", "Запустите установщик с правами администратора (sudo redvision-installer).")
            return

        row = self.disk_table.selectionModel().selectedRows()[0].row()
        sel = self.disk_rows[row]
        warn_prefix = "[РЕЖИМ ПРЕДПРОСМОТРА — ДИСК НЕ БУДЕТ ИЗМЕНЁН]\n\n" if self.preview else ""
        reply = QMessageBox.question(
            self, "Подтверждение",
            f"{warn_prefix}Все данные на {sel['path']} будут удалены!\nПродолжить установку Redvision OS?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.stack.setCurrentIndex(6)
        self.update_ui_state()

        cfg = {
            "mode": "partition" if sel["is_part"] else "wipe_disk",
            "target_dev": sel["path"],
            "efi_dev": self.combo_efi.currentData(),
            "fs_type": self.combo_fs.currentData(),
            "swap_gb": self.combo_swap.currentData(),
            "gpu_driver": self.combo_gpu.currentData(),
            "use_zram": self.chk_zram.isChecked(),
            "use_flatpak": self.chk_flatpak.isChecked(),
            "extra_pkgs": self.collect_extra_packages(),
            "username": self.edit_user.text().strip(),
            "password": self.edit_pass.text(),
            "hostname": self.edit_host.text().strip() or "redvision-pc",
            "timezone": self.combo_tz.currentData(),
            "locale": self.combo_lang.currentData(),
            "autologin": self.chk_autologin.isChecked(),
            "osprober": self.chk_osprober.isChecked(),
        }

        self.worker = InstallWorker(cfg, preview=self.preview)
        self.worker.progress.connect(self.on_progress)
        self.worker.log_msg.connect(self.log_box.append)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def on_progress(self, val, text):
        self.pbar.setValue(val)
        self.pct_lbl.setText(f"{val}%")
        self.status_lbl.setText(text)

    def save_log_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить лог установки", os.path.expanduser("~/redvision-install.log"), "Log Files (*.log *.txt)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.log_box.toPlainText())
            QMessageBox.information(self, "Сохранено", f"Лог сохранён в {path}")

    def on_finished(self, ok, msg):
        if ok:
            if self.preview:
                QMessageBox.information(self, "Тест завершён", "Тестовый прогон успешно дошёл до 100%! Все команды записаны в лог.")
                self.btn_back.setVisible(True)
                return
            res = QMessageBox.information(
                self, "Готово", msg + "\n\nПерезагрузить компьютер сейчас?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if res == QMessageBox.StandardButton.Yes:
                subprocess.Popen(["systemctl", "reboot"])
        else:
            QMessageBox.critical(self, "Ошибка установки", msg)
            self.btn_back.setVisible(True)


if __name__ == "__main__":
    is_preview = "--preview" in sys.argv or "--dry-run" in sys.argv
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_STYLE)
    win = RedvisionInstaller(preview=is_preview)
    win.show()
    sys.exit(app.exec())
