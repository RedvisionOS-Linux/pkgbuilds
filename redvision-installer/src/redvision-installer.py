import sys
import os
import json
import subprocess
import time
import urllib.request
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QComboBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QLineEdit, QCheckBox, QProgressBar,
    QMessageBox, QFrame, QTextEdit, QFileDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

QSS_STYLE = """
QMainWindow, QWidget#MainBg { background-color: #181818; color: #F3F3F3; font-family: 'JetBrainsMono Nerd Font', 'Segoe UI', sans-serif; font-size: 13px; }
QFrame#Sidebar { background-color: #202020; border-right: 1px solid #2D2D2D; }
QLabel#BrandTitle { font-size: 18px; font-weight: bold; color: #FF2C2C; }
QLabel#PageTitle { font-size: 21px; font-weight: bold; color: #FFFFFF; }
QLabel#PageSub { font-size: 13px; color: #AAAAAA; }
QLabel#StepItem { padding: 9px 12px; border-radius: 6px; color: #999999; font-size: 13px; }
QLabel#StepItemActive { padding: 9px 12px; border-radius: 6px; background-color: rgba(255, 44, 44, 0.16); border-left: 3px solid #FF2C2C; color: #FFFFFF; font-weight: bold; font-size: 13px; }
QComboBox, QLineEdit { background-color: #252525; border: 1px solid #3A3A3A; border-bottom: 2px solid #555555; border-radius: 5px; padding: 7px 10px; color: #FFFFFF; }
QComboBox:focus, QLineEdit:focus { border-bottom: 2px solid #FF2C2C; }
QTableWidget { background-color: #202020; border: 1px solid #323232; border-radius: 6px; gridline-color: #2C2C2C; selection-background-color: rgba(255, 44, 44, 0.28); selection-color: #FFFFFF; }
QHeaderView::section { background-color: #262626; color: #CCCCCC; padding: 7px; border: none; border-bottom: 1px solid #383838; font-weight: bold; }
QPushButton { background-color: #2B2B2B; border: 1px solid #3D3D3D; border-radius: 6px; padding: 8px 16px; color: #FFFFFF; }
QPushButton:hover { background-color: #363636; }
QPushButton#PrimaryBtn { background-color: #FF2C2C; border: 1px solid #FF2C2C; font-weight: bold; color: #FFFFFF; }
QPushButton#PrimaryBtn:hover { background-color: #E02222; }
QProgressBar { background-color: #2A2A2A; border: none; border-radius: 4px; height: 8px; }
QProgressBar::chunk { background-color: #FF2C2C; border-radius: 4px; }
QTextEdit#LogBox { background-color: #121212; border: 1px solid #2C2C2C; border-radius: 5px; color: #BBBBBB; font-size: 11px; }
"""

def has_internet():
    try:
        urllib.request.urlopen("https://archlinux.org", timeout=3)
        return True
    except Exception:
        return False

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
            time.sleep(0.12)
            return
        self.log_msg.emit(f"$ {cmd}")
        proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            line = line.strip()
            if line:
                self.log_msg.emit(line)
        proc.wait()
        if check and proc.returncode != 0:
            raise RuntimeError(f"Ошибка команды ({proc.returncode}): {cmd}")

    def run(self):
        try:
            mode = self.cfg["mode"]
            target_dev = self.cfg["target_dev"]
            efi_dev = self.cfg.get("efi_dev", "")
            fs_type = self.cfg["fs_type"]
            swap_gb = self.cfg["swap_gb"]
            gpu_driver = self.cfg["gpu_driver"]
            use_zram = self.cfg["zram"]
            extra_pkgs = self.cfg["extra_pkgs"]
            timezone = self.cfg["timezone"]
            locale = self.cfg["locale"]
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

            self.progress.emit(15, f"Форматирование ({fs_type.upper()})...")
            if fs_type == "btrfs":
                self.run_cmd(f"mkfs.btrfs -f {root_part}")
                self.run_cmd(f"mount {root_part} /mnt")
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

            self.progress.emit(28, "Копирование Redvision OS...")
            sfs_path = "/run/archiso/bootmnt/arch/x86_64/airootfs.sfs"
            if not self.preview and not os.path.exists(sfs_path):
                raise RuntimeError(f"Не найден образ: {sfs_path}")
            self.run_cmd(f"unsquashfs -f -d /mnt {sfs_path}")

            self.progress.emit(55, "Настройка ядра linux-zen и fstab...")
            self.run_cmd("cp -f /run/archiso/bootmnt/arch/boot/x86_64/vmlinuz-linux-zen /mnt/boot/vmlinuz-linux-zen")
            self.run_cmd("genfstab -U /mnt >> /mnt/etc/fstab")

            if swap_gb > 0:
                self.progress.emit(62, f"Создание файла подкачки ({swap_gb} ГБ)...")
                if fs_type == "btrfs":
                    self.run_cmd(f"arch-chroot /mnt btrfs filesystem mkswapfile --size {swap_gb}g --uuid clear /swapfile")
                else:
                    self.run_cmd(f"dd if=/dev/zero of=/mnt/swapfile bs=1M count={swap_gb * 1024} status=progress")
                    self.run_cmd("chmod 600 /mnt/swapfile && mkswap /mnt/swapfile")
                self.run_cmd("echo '/swapfile none swap defaults 0 0' >> /mnt/etc/fstab")

            self.progress.emit(70, "Подготовка сессии OOBE...")
            self.run_cmd(f"arch-chroot /mnt ln -sf /usr/share/zoneinfo/{timezone} /etc/localtime")
            self.run_cmd("arch-chroot /mnt hwclock --systohc")
            self.run_cmd(f"sed -i 's/^#{locale}/{locale}/' /mnt/etc/locale.gen")
            self.run_cmd("sed -i 's/^#en_US.UTF-8/en_US.UTF-8/' /mnt/etc/locale.gen")
            self.run_cmd("arch-chroot /mnt locale-gen")

            if not self.preview:
                with open("/mnt/etc/locale.conf", "w", encoding="utf-8") as f:
                    f.write(f"LANG={locale}\n")
                with open("/mnt/etc/hostname", "w", encoding="utf-8") as f:
                    f.write("redvision-pc\n")

            self.run_cmd("arch-chroot /mnt userdel -r liveuser 2>/dev/null || true", check=False)
            self.run_cmd("arch-chroot /mnt useradd -m -G wheel -s /bin/bash redvision-setup")
            self.run_cmd("arch-chroot /mnt passwd -d redvision-setup")

            if not self.preview:
                os.makedirs("/mnt/etc/sudoers.d", exist_ok=True)
                with open("/mnt/etc/sudoers.d/99-redvision-oobe", "w", encoding="utf-8") as f:
                    f.write("redvision-setup ALL=(ALL) NOPASSWD: ALL\n")
                os.chmod("/mnt/etc/sudoers.d/99-redvision-oobe", 0o440)
                os.makedirs("/mnt/home/redvision-setup/.config", exist_ok=True)
                with open("/mnt/home/redvision-setup/.config/redvision-oobe-pending", "w", encoding="utf-8") as f:
                    f.write("1\n")
                os.makedirs("/mnt/etc/sddm.conf.d", exist_ok=True)
                with open("/mnt/etc/sddm.conf.d/autologin.conf", "w", encoding="utf-8") as f:
                    f.write("[Autologin]\nUser=redvision-setup\nSession=plasma\n")

            self.run_cmd("arch-chroot /mnt chown -R redvision-setup:redvision-setup /home/redvision-setup")
        l4.addWidget(self.summary_label)
        l4.addStretch()
        self.stack.addWidget(p4)

        p5 = QWidget()
        l5 = QVBoxLayout(p5)
        t5 = QLabel("Установка Redvision OS")
        t5.setObjectName("PageTitle")
        l5.addWidget(t5)
        self.status_lbl = QLabel("Подготовка...")
        self.status_lbl.setObjectName("PageSub")
        l5.addWidget(self.status_lbl)
        self.pct_lbl = QLabel("0%")
        self.pct_lbl.setStyleSheet("font-size: 32px; font-weight: bold; color: #FF2C2C;")
        self.pct_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l5.addWidget(self.pct_lbl)
        self.pbar = QProgressBar()
        self.pbar.setRange(0, 100)
        l5.addWidget(self.pbar)
        self.log_box = QTextEdit()
        self.log_box.setObjectName("LogBox")
        self.log_box.setReadOnly(True)
        l5.addWidget(self.log_box)
        self.btn_save_log = QPushButton("Сохранить лог")
        self.btn_save_log.setVisible(False)
        self.btn_save_log.clicked.connect(self.save_log)
        l5.addWidget(self.btn_save_log)
        self.stack.addWidget(p5)

        nav_row = QHBoxLayout()
        nav_row.addStretch()
        self.btn_back = QPushButton("Назад")
        self.btn_back.clicked.connect(lambda: (self.stack.setCurrentIndex(max(0, self.stack.currentIndex() - 1)), self.update_ui_state()))
        nav_row.addWidget(self.btn_back)
        self.btn_next = QPushButton("Далее")
        self.btn_next.setObjectName("PrimaryBtn")
        self.btn_next.clicked.connect(self.go_next)
        nav_row.addWidget(self.btn_next)
        right_layout.addLayout(nav_row)

        root_layout.addWidget(right_panel)
        self.load_disks()
        self.update_ui_state()

    def load_disks(self):
        self.disk_table.setRowCount(0)
        self.disk_rows = []
        self.combo_efi.clear()
        self.combo_efi.addItem("Авто / Не выбран", "")
        try:
            out = subprocess.check_output(["lsblk", "-J", "-o", "NAME,PATH,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINT"], text=True)
            for dev in json.loads(out).get("blockdevices", []):
                if dev.get("type") not in ("disk", "part") or dev.get("name", "").startswith(("loop", "zram", "sr")):
                    continue
                self.add_disk_row(dev, False)
                for ch in dev.get("children", []):
                    self.add_disk_row(ch, True)
            if self.disk_table.rowCount() > 0:
                self.disk_table.selectRow(0)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
    def add_disk_row(self, dev, is_part):
        path = dev.get("path", "")
        size = dev.get("size", "")
        fstype = dev.get("fstype") or "Не размечен"
        mp = dev.get("mountpoint") or ""
        if fstype.lower() == "vfat" and is_part:
            self.combo_efi.addItem(f"{path} ({size})", path)
        row = self.disk_table.rowCount()
        self.disk_table.insertRow(row)
        self.disk_table.setItem(row, 0, QTableWidgetItem(("  └─ " if is_part else "💿 ") + path))
        self.disk_table.setItem(row, 1, QTableWidgetItem(size))
        self.disk_table.setItem(row, 2, QTableWidgetItem("Раздел" if is_part else "Весь диск"))
        self.disk_table.setItem(row, 3, QTableWidgetItem(f"{fstype} {dev.get('label') or ''} {mp}".strip()))
        self.disk_rows.append({"path": path, "is_part": is_part, "mp": mp})

    def on_disk_selected(self):
        rows = self.disk_table.selectionModel().selectedRows()
        if rows:
            self.combo_efi.setEnabled(self.disk_rows[rows[0].row()]["is_part"])

    def update_ui_state(self):
        idx = self.stack.currentIndex()
        for i, lbl in enumerate(self.step_labels):
            lbl.setObjectName("StepItemActive" if i == idx else "StepItem")
            lbl.style().unpolish(lbl)
            lbl.style().polish(lbl)
        self.btn_back.setVisible(0 < idx < 5)
        self.btn_next.setVisible(idx < 5)
        self.btn_next.setText("Установить" if idx == 4 else "Далее")

    def collect_packages(self):
        pkgs = []
        if self.chk_browser.isChecked(): pkgs.append("firefox")
        if self.chk_social.isChecked(): pkgs.append("discord")
        if self.chk_gaming.isChecked(): pkgs.extend(["steam", "gamemode", "mangohud"])
        if self.chk_media.isChecked(): pkgs.extend(["vlc", "obs-studio"])
        if self.chk_office.isChecked(): pkgs.append("libreoffice-fresh")
        if self.edit_custom_pkgs.text().strip(): pkgs.extend(self.edit_custom_pkgs.text().strip().split())
        return pkgs

    def go_next(self):
        idx = self.stack.currentIndex()
        if idx == 1:
            rows = self.disk_table.selectionModel().selectedRows()
            if not rows:
                QMessageBox.warning(self, "Внимание", "Выберите диск или раздел.")
                return
            if not self.preview and "/run/archiso" in self.disk_rows[rows[0].row()]["mp"]:
                QMessageBox.critical(self, "Ошибка", "Нельзя установить на загрузочную флешку!")
                return
        elif idx == 3:
            sel = self.disk_rows[self.disk_table.selectionModel().selectedRows()[0].row()]
            pkgs = ", ".join(self.collect_packages()) or "Только базовый образ"
            self.summary_label.setText(f"<b>Устройство:</b> {sel['path']}<br><b>ФС / Swap:</b> {self.combo_fs.currentData().upper()} / {self.combo_swap.currentData()} ГБ<br><b>GPU:</b> {self.combo_gpu.currentText()}<br><b>Пакеты:</b> {pkgs}<br><b>Профиль:</b> Создаётся в OOBE после перезагрузки")
        elif idx == 4:
            self.start_install()
            return
        self.stack.setCurrentIndex(idx + 1)
        self.update_ui_state()

    def start_install(self):
        if not self.preview and os.geteuid() != 0:
            QMessageBox.critical(self, "Нужен root", "Запустите через sudo redvision-installer.")
            return
        sel = self.disk_rows[self.disk_table.selectionModel().selectedRows()[0].row()]
        if not self.preview and QMessageBox.question(self, "Подтверждение", f"Данные на {sel['path']} будут удалены! Продолжить?") != QMessageBox.StandardButton.Yes:
            return
        self.stack.setCurrentIndex(5)
        self.update_ui_state()
        cfg = {"mode": "partition" if sel["is_part"] else "wipe_disk", "target_dev": sel["path"], "efi_dev": self.combo_efi.currentData(), "fs_type": self.combo_fs.currentData(), "swap_gb": self.combo_swap.currentData(), "gpu_driver": self.combo_gpu.currentData(), "zram": self.chk_zram.isChecked(), "extra_pkgs": self.collect_packages(), "timezone": self.combo_tz.currentData(), "locale": self.combo_lang.currentData(), "osprober": self.chk_osprober.isChecked()}
        self.worker = InstallWorker(cfg, preview=self.preview)
        self.worker.progress.connect(lambda v, t: (self.pbar.setValue(v), self.pct_lbl.setText(f"{v}%"), self.status_lbl.setText(t)))
        self.worker.log_msg.connect(self.log_box.append)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def on_finished(self, ok, msg):
        self.btn_save_log.setVisible(True)
        if ok:
            if self.preview:
                QMessageBox.information(self, "Preview", "Тест установщика v2.1 прошёл успешно!")
                return
            if QMessageBox.information(self, "Готово", msg + "\n\nПерезагрузить сейчас?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                subprocess.Popen(["systemctl", "reboot"])
        else:
            QMessageBox.critical(self, "Ошибка", msg)
            self.btn_back.setVisible(True)

    def save_log(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить лог", os.path.expanduser("~/redvision-install.log"), "Log (*.log)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.log_box.toPlainText())

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_STYLE)
    win = RedvisionInstaller(preview="--preview" in sys.argv)
    win.show()
    sys.exit(app.exec())
