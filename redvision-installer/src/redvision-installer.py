import sys, os, json, subprocess, time, urllib.request
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QComboBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QLineEdit, QCheckBox, QProgressBar,
    QMessageBox, QFrame, QTextEdit, QFileDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

QSS = """
QMainWindow, QWidget#MainBg { background-color: #181818; color: #F3F3F3; font-family: 'JetBrainsMono Nerd Font', 'Segoe UI', sans-serif; font-size: 13px; }
QFrame#Sidebar { background-color: #202020; border-right: 1px solid #2D2D2D; }
QLabel#BrandTitle { font-size: 18px; font-weight: bold; color: #FF2C2C; }
QLabel#PageTitle { font-size: 21px; font-weight: bold; color: #FFFFFF; }
QLabel#PageSub { font-size: 13px; color: #AAAAAA; }
QLabel#StepItem { padding: 9px 12px; border-radius: 6px; color: #999999; }
QLabel#StepItemActive { padding: 9px 12px; border-radius: 6px; background-color: rgba(255,44,44,0.16); border-left: 3px solid #FF2C2C; color: #FFFFFF; font-weight: bold; }
QComboBox, QLineEdit { background-color: #252525; border: 1px solid #3A3A3A; border-bottom: 2px solid #555; border-radius: 5px; padding: 7px 10px; color: #FFF; }
QTableWidget { background-color: #202020; border: 1px solid #323232; border-radius: 6px; gridline-color: #2C2C2C; selection-background-color: rgba(255,44,44,0.28); color: #FFF; }
QHeaderView::section { background-color: #262626; color: #CCC; padding: 7px; border: none; font-weight: bold; }
QPushButton { background-color: #2B2B2B; border: 1px solid #3D3D3D; border-radius: 6px; padding: 8px 16px; color: #FFF; }
QPushButton:hover { background-color: #363636; }
QPushButton#PrimaryBtn { background-color: #FF2C2C; border: 1px solid #FF2C2C; font-weight: bold; }
QProgressBar { background-color: #2A2A2A; border-radius: 4px; height: 8px; }
QProgressBar::chunk { background-color: #FF2C2C; border-radius: 4px; }
QTextEdit#LogBox { background-color: #121212; border: 1px solid #2C2C2C; color: #BBB; font-size: 11px; }
"""

def has_net():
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
        self.cfg, self.preview = cfg, preview

    def run_cmd(self, cmd, check=True):
        if self.preview:
            self.log_msg.emit(f"[PREVIEW] $ {cmd}")
            time.sleep(0.1)
            return
        self.log_msg.emit(f"$ {cmd}")
        p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in p.stdout:
            if line.strip(): self.log_msg.emit(line.strip())
        p.wait()
        if check and p.returncode != 0:
            raise RuntimeError(f"Ошибка ({p.returncode}): {cmd}")

    def run(self):
        try:
            c = self.cfg
            dev, fs = c["target_dev"], c["fs_type"]
            self.progress.emit(5, "Подготовка разделов...")
            self.run_cmd("umount -R /mnt 2>/dev/null || true", False)
            if c["mode"] == "wipe_disk":
                self.run_cmd(f"parted -s {dev} mklabel gpt && parted -s {dev} mkpart BIOS 1MiB 3MiB && parted -s {dev} set 1 bios_grub on && parted -s {dev} mkpart EFI fat32 3MiB 515MiB && parted -s {dev} set 2 esp on && parted -s {dev} mkpart ROOT {fs} 515MiB 100%")
                if not self.preview: time.sleep(1.5)
                sep = "p" if ("nvme" in dev or "mmcblk" in dev) else ""
                efi, root = f"{dev}{sep}2", f"{dev}{sep}3"
                self.run_cmd(f"mkfs.fat -F32 {efi}")
            else:
                root, efi = dev, c.get("efi_dev", "")

            self.progress.emit(15, f"Форматирование ({fs.upper()})...")
            if fs == "btrfs":
                self.run_cmd(f"mkfs.btrfs -f {root} && mount {root} /mnt")
                for sub in ["@", "@home", "@cache", "@log"]: self.run_cmd(f"btrfs subvolume create /mnt/{sub}")
                self.run_cmd("umount /mnt")
                o = "noatime,compress=zstd:3,space_cache=v2"
                self.run_cmd(f"mount -o {o},subvol=@ {root} /mnt && mkdir -p /mnt/home /mnt/var/cache /mnt/var/log")
                self.run_cmd(f"mount -o {o},subvol=@home {root} /mnt/home && mount -o {o},subvol=@cache {root} /mnt/var/cache && mount -o {o},subvol=@log {root} /mnt/var/log")
            else:
                self.run_cmd(f"mkfs.ext4 -F {root} && mount {root} /mnt")

            if efi:
                self.run_cmd(f"mkdir -p /mnt/boot/efi && mount {efi} /mnt/boot/efi")

            self.progress.emit(30, "Распаковка Redvision OS...")
            sfs = "/run/archiso/bootmnt/arch/x86_64/airootfs.sfs"
            if not self.preview and not os.path.exists(sfs): raise RuntimeError(f"Нет образа: {sfs}")
            self.run_cmd(f"unsquashfs -f -d /mnt {sfs}")

            self.progress.emit(55, "Ядро и fstab...")
            self.run_cmd("cp -f /run/archiso/bootmnt/arch/boot/x86_64/vmlinuz-linux-zen /mnt/boot/vmlinuz-linux-zen && genfstab -U /mnt >> /mnt/etc/fstab")

            if c["swap_gb"] > 0:
                self.progress.emit(62, f"Swapfile ({c['swap_gb']} ГБ)...")
                if fs == "btrfs":
                    self.run_cmd(f"arch-chroot /mnt btrfs filesystem mkswapfile --size {c['swap_gb']}g --uuid clear /swapfile")
                else:
                    self.run_cmd(f"dd if=/dev/zero of=/mnt/swapfile bs=1M count={c['swap_gb']*1024} && chmod 600 /mnt/swapfile && mkswap /mnt/swapfile")
                self.run_cmd("echo '/swapfile none swap defaults 0 0' >> /mnt/etc/fstab")

            self.progress.emit(70, "Настройка сессии OOBE...")
            self.run_cmd(f"arch-chroot /mnt ln -sf /usr/share/zoneinfo/{c['timezone']} /etc/localtime && arch-chroot /mnt hwclock --systohc")
            self.run_cmd(f"sed -i 's/^#{c['locale']}/{c['locale']}/; s/^#en_US.UTF-8/en_US.UTF-8/' /mnt/etc/locale.gen && arch-chroot /mnt locale-gen")
            if not self.preview:
                open("/mnt/etc/locale.conf", "w").write(f"LANG={c['locale']}\n")
                open("/mnt/etc/hostname", "w").write("redvision-pc\n")

            self.run_cmd("arch-chroot /mnt userdel -r liveuser 2>/dev/null || true", False)
            self.run_cmd("rm -f /mnt/etc/skel/Desktop/redvision-installer.desktop /mnt/home/redvision-setup/Desktop/redvision-installer.desktop", False)
            self.run_cmd("arch-chroot /mnt useradd -m -G wheel -s /bin/bash redvision-setup && arch-chroot /mnt passwd -d redvision-setup")
            if not self.preview:
                os.makedirs("/mnt/etc/sudoers.d", exist_ok=True)
                open("/mnt/etc/sudoers.d/99-redvision-oobe", "w").write("redvision-setup ALL=(ALL) NOPASSWD: ALL\n")
                os.chmod("/mnt/etc/sudoers.d/99-redvision-oobe", 0o440)
                os.makedirs("/mnt/home/redvision-setup/.config", exist_ok=True)
                open("/mnt/home/redvision-setup/.config/redvision-oobe-pending", "w").write("1\n")
                os.makedirs("/mnt/home/redvision-setup/.config/autostart", exist_ok=True)
                open("/mnt/home/redvision-setup/.config/autostart/redvision-oobe.desktop", "w").write("[Desktop Entry]\nName=Redvision OOBE\nExec=redvision-oobe --autostart\nType=Application\n")
                os.makedirs("/mnt/etc/sddm.conf.d", exist_ok=True)
                open("/mnt/etc/sddm.conf.d/autologin.conf", "w").write("[Autologin]\nUser=redvision-setup\nSession=plasma\n")
            self.run_cmd("arch-chroot /mnt chown -R redvision-setup:redvision-setup /home/redvision-setup")

            if c["extra_pkgs"] and (self.preview or has_net()):
                self.progress.emit(80, "Установка пакетов...")
                self.run_cmd(f"arch-chroot /mnt pacman -Sy --noconfirm --needed {' '.join(c['extra_pkgs'])}", False)

            self.progress.emit(88, "Initramfs и GRUB...")
            if c["gpu_driver"] == "nvidia":
                self.run_cmd("sed -i 's/^MODULES=(/MODULES=(nvidia nvidia_modeset nvidia_uvm nvidia_drm /' /mnt/etc/mkinitcpio.conf")
                self.run_cmd("mkdir -p /mnt/etc/modprobe.d && echo 'options nvidia NVreg_PreserveVideoMemoryAllocations=1 NVreg_TemporaryFilePath=/var/tmp' > /mnt/etc/modprobe.d/nvidia-power.conf")
                self.run_cmd("arch-chroot /mnt systemctl enable nvidia-suspend.service nvidia-hibernate.service nvidia-resume.service 2>/dev/null || true", False)
            if c["zram"]:
                self.run_cmd("arch-chroot /mnt systemctl enable systemd-zram-setup@zram0.service 2>/dev/null || true", False)
            self.run_cmd("arch-chroot /mnt mkinitcpio -P")

            if c["osprober"]:
                self.run_cmd("sed -i 's/^#GRUB_DISABLE_OS_PROBER=false/GRUB_DISABLE_OS_PROBER=false/' /mnt/etc/default/grub")
            self.run_cmd("sed -i 's/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR=\"Redvision OS\"/' /mnt/etc/default/grub")
            if self.preview or os.path.isdir("/sys/firmware/efi"):
                self.run_cmd("arch-chroot /mnt grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=RedvisionOS --removable")
            else:
                bd = dev.rstrip("0123456789")[:-1] if dev.rstrip("0123456789").endswith("p") else dev.rstrip("0123456789")
                self.run_cmd(f"arch-chroot /mnt grub-install --target=i386-pc {bd}")
            self.run_cmd("grep -q '^GRUB_THEME=' /mnt/etc/default/grub || echo 'GRUB_THEME=\"/usr/share/grub/themes/redvision/theme.txt\"' >> /mnt/etc/default/grub")
            self.run_cmd("grep -q '^GRUB_GFXMODE=' /mnt/etc/default/grub || echo 'GRUB_GFXMODE=1920x1080,auto' >> /mnt/etc/default/grub")
            self.run_cmd("arch-chroot /mnt grub-mkconfig -o /boot/grub/grub.cfg && arch-chroot /mnt systemctl enable NetworkManager sddm bluetooth")
            self.run_cmd("if ls /sys/class/power_supply/BAT* >/dev/null 2>&1; then arch-chroot /mnt pacman -Sy --noconfirm --needed power-profiles-daemon && arch-chroot /mnt systemctl enable power-profiles-daemon.service; fi", False)

            self.progress.emit(100, "Готово!")
            self.run_cmd("umount -R /mnt 2>/dev/null || true", False)
            self.finished.emit(True, "Установка завершена! Перезагрузите ПК для настройки профиля в OOBE.")
        except Exception as e:
            self.finished.emit(False, str(e))

class RedvisionInstaller(QMainWindow):
    def __init__(self, preview=False):
        super().__init__()
        self.preview, self.disk_rows = preview, []
        self.setWindowTitle("Установка Redvision OS v2.1 [PREVIEW]" if preview else "Установка Redvision OS v2.1")
        self.setFixedSize(960, 590)

        cw = QWidget(); cw.setObjectName("MainBg"); self.setCentralWidget(cw)
        rl = QHBoxLayout(cw); rl.setContentsMargins(0,0,0,0); rl.setSpacing(0)

        sb = QFrame(); sb.setObjectName("Sidebar"); sb.setFixedWidth(235); sl = QVBoxLayout(sb)
        b = QLabel("REDVISION OS"); b.setObjectName("BrandTitle"); sl.addWidget(b)
        v = QLabel("Установщик v2.1 • Rolling"); v.setObjectName("PageSub"); sl.addWidget(v); sl.addSpacing(14)
        self.step_labels = []
        for s in ["1. Язык и регион", "2. Выбор диска", "3. Система и ФС", "4. Программы", "5. Сводка", "6. Установка"]:
            l = QLabel(s); l.setObjectName("StepItem"); sl.addWidget(l); self.step_labels.append(l)
        sl.addStretch(); rl.addWidget(sb)

        rp = QWidget(); rpl = QVBoxLayout(rp); rpl.setContentsMargins(28,20,28,20)
        self.stack = QStackedWidget(); rpl.addWidget(self.stack)

        # 0: Язык
        p0 = QWidget(); l0 = QVBoxLayout(p0)
        t0 = QLabel("Язык и регион"); t0.setObjectName("PageTitle"); l0.addWidget(t0)
        self.combo_lang = QComboBox(); self.combo_lang.addItem("Русский — ru_RU.UTF-8", "ru_RU.UTF-8"); self.combo_lang.addItem("English — en_US.UTF-8", "en_US.UTF-8"); l0.addWidget(self.combo_lang)
        self.combo_tz = QComboBox()
        for tz in ["Asia/Novosibirsk", "Europe/Moscow", "Asia/Yekaterinburg", "Asia/Krasnoyarsk", "UTC"]: self.combo_tz.addItem(tz, tz)
        l0.addWidget(self.combo_tz); l0.addStretch(); self.stack.addWidget(p0)

        # 1: Диск
        p1 = QWidget(); l1 = QVBoxLayout(p1)
        t1 = QLabel("Выбор диска или раздела"); t1.setObjectName("PageTitle"); l1.addWidget(t1)
        self.disk_table = QTableWidget(0, 4); self.disk_table.setHorizontalHeaderLabels(["Устройство", "Размер", "Режим", "ФС"])
        self.disk_table.verticalHeader().setVisible(False); self.disk_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.disk_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); self.disk_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.disk_table.itemSelectionChanged.connect(self.on_disk_sel); l1.addWidget(self.disk_table)
        er = QHBoxLayout(); er.addWidget(QLabel("EFI:")); self.combo_efi = QComboBox(); er.addWidget(self.combo_efi, 1)
        br = QPushButton("Обновить"); br.clicked.connect(self.load_disks); er.addWidget(br); l1.addLayout(er); self.stack.addWidget(p1)

        # 2: ФС и GPU
        p2 = QWidget(); l2 = QVBoxLayout(p2)
        t2 = QLabel("Файловая система и драйверы"); t2.setObjectName("PageTitle"); l2.addWidget(t2)
        self.combo_fs = QComboBox(); self.combo_fs.addItem("Btrfs (сабволюмы + zstd)", "btrfs"); self.combo_fs.addItem("EXT4", "ext4"); l2.addWidget(self.combo_fs)
        self.combo_swap = QComboBox(); self.combo_swap.addItem("Без Swapfile", 0); self.combo_swap.addItem("4 ГБ", 4); self.combo_swap.addItem("8 ГБ", 8); l2.addWidget(self.combo_swap)
        self.combo_gpu = QComboBox(); self.combo_gpu.addItem("NVIDIA (DKMS)", "nvidia"); self.combo_gpu.addItem("AMD / Intel / VM (Mesa)", "mesa"); l2.addWidget(self.combo_gpu)
        self.chk_zram = QCheckBox("Включить ZRAM"); self.chk_zram.setChecked(True); l2.addWidget(self.chk_zram)
        self.chk_osprober = QCheckBox("Добавить Windows в GRUB"); self.chk_osprober.setChecked(True); l2.addWidget(self.chk_osprober); l2.addStretch(); self.stack.addWidget(p2)

        # 3: Программы
        p3 = QWidget(); l3 = QVBoxLayout(p3)
        t3 = QLabel("Сетевая доустановка программ"); t3.setObjectName("PageTitle"); l3.addWidget(t3)
        self.chk_ff = QCheckBox("Firefox"); self.chk_ff.setChecked(True); l3.addWidget(self.chk_ff)
        self.chk_dc = QCheckBox("Discord"); l3.addWidget(self.chk_dc)
        self.chk_gm = QCheckBox("Steam + GameMode + MangoHud"); l3.addWidget(self.chk_gm)
        self.edit_pkgs = QLineEdit(); self.edit_pkgs.setPlaceholderText("Доп. пакеты через пробел"); l3.addWidget(self.edit_pkgs); l3.addStretch(); self.stack.addWidget(p3)

        # 4: Сводка
        p4 = QWidget(); l4 = QVBoxLayout(p4)
        t4 = QLabel("Сводка перед установкой"); t4.setObjectName("PageTitle"); l4.addWidget(t4)
        self.sum_lbl = QLabel(); self.sum_lbl.setWordWrap(True); l4.addWidget(self.sum_lbl); l4.addStretch(); self.stack.addWidget(p4)

        # 5: Установка
        p5 = QWidget(); l5 = QVBoxLayout(p5)
        self.st_lbl = QLabel("Подготовка..."); l5.addWidget(self.st_lbl)
        self.pct_lbl = QLabel("0%"); self.pct_lbl.setStyleSheet("font-size:28px;font-weight:bold;color:#FF2C2C;"); l5.addWidget(self.pct_lbl)
        self.pbar = QProgressBar(); l5.addWidget(self.pbar)
        self.log_box = QTextEdit(); self.log_box.setObjectName("LogBox"); self.log_box.setReadOnly(True); l5.addWidget(self.log_box)
        self.stack.addWidget(p5)

        nr = QHBoxLayout(); nr.addStretch()
        self.btn_back = QPushButton("Назад"); self.btn_back.clicked.connect(lambda: (self.stack.setCurrentIndex(max(0, self.stack.currentIndex()-1)), self.upd_ui())); nr.addWidget(self.btn_back)
        self.btn_next = QPushButton("Далее"); self.btn_next.setObjectName("PrimaryBtn"); self.btn_next.clicked.connect(self.go_next); nr.addWidget(self.btn_next)
        rpl.addLayout(nr); rl.addWidget(rp); self.detect_gpu(); self.load_disks(); self.upd_ui()

    def detect_gpu(self):
        try:
            out = subprocess.check_output(["lspci"], text=True, stderr=subprocess.DEVNULL).lower()
            if "nvidia" in out:
                self.combo_gpu.setCurrentIndex(0)
            else:
                self.combo_gpu.setCurrentIndex(1)
        except Exception:
            self.combo_gpu.setCurrentIndex(1)

    def load_disks(self):
        self.disk_table.setRowCount(0); self.disk_rows = []; self.combo_efi.clear(); self.combo_efi.addItem("Авто", "")
        out = subprocess.check_output(["lsblk", "-J", "-o", "NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINT"], text=True)
        for d in json.loads(out).get("blockdevices", []):
            if d.get("type") in ("disk", "part") and not d.get("name","").startswith(("loop","zram","sr")):
                self.add_row(d, False)
                for c in d.get("children", []): self.add_row(c, True)
        if self.disk_table.rowCount(): self.disk_table.selectRow(0)

    def add_row(self, d, p):
        path, sz, fs, mp = d.get("path",""), d.get("size",""), d.get("fstype") or "RAW", d.get("mountpoint") or ""
        if fs.lower() == "vfat" and p: self.combo_efi.addItem(f"{path} ({sz})", path)
        r = self.disk_table.rowCount(); self.disk_table.insertRow(r)
        self.disk_table.setItem(r,0,QTableWidgetItem(("└─ " if p else "💿 ")+path)); self.disk_table.setItem(r,1,QTableWidgetItem(sz))
        self.disk_table.setItem(r,2,QTableWidgetItem("Раздел" if p else "Диск")); self.disk_table.setItem(r,3,QTableWidgetItem(f"{fs} {mp}"))
        self.disk_rows.append({"path":path,"is_part":p,"mp":mp})

    def on_disk_sel(self):
        r = self.disk_table.selectionModel().selectedRows()
        if r: self.combo_efi.setEnabled(self.disk_rows[r[0].row()]["is_part"])

    def upd_ui(self):
        i = self.stack.currentIndex()
        for k, l in enumerate(self.step_labels): l.setObjectName("StepItemActive" if k==i else "StepItem"); l.style().unpolish(l); l.style().polish(l)
        self.btn_back.setVisible(0 < i < 5); self.btn_next.setVisible(i < 5); self.btn_next.setText("Установить" if i==4 else "Далее")

    def pkgs(self):
        p = []
        if self.chk_ff.isChecked(): p.append("firefox")
        if self.chk_dc.isChecked(): p.append("discord")
        if self.chk_gm.isChecked(): p.extend(["steam","gamemode","mangohud"])
        return p + self.edit_pkgs.text().split()

    def go_next(self):
        i = self.stack.currentIndex()
        if i == 1:
            r = self.disk_table.selectionModel().selectedRows()
            if not r: return
            if not self.preview and "/run/archiso" in self.disk_rows[r[0].row()]["mp"]: return QMessageBox.critical(self,"Ошибка","Нельзя на Live-носитель!")
        elif i == 3:
            s = self.disk_rows[self.disk_table.selectionModel().selectedRows()[0].row()]
            self.sum_lbl.setText(f"Устройство: {s['path']}\nФС: {self.combo_fs.currentData().upper()}\nПрофиль создаётся в OOBE после перезагрузки")
        elif i == 4:
            s = self.disk_rows[self.disk_table.selectionModel().selectedRows()[0].row()]
            self.stack.setCurrentIndex(5); self.upd_ui()
            cfg = {"mode":"partition" if s["is_part"] else "wipe_disk","target_dev":s["path"],"efi_dev":self.combo_efi.currentData(),"fs_type":self.combo_fs.currentData(),"swap_gb":self.combo_swap.currentData(),"gpu_driver":self.combo_gpu.currentData(),"zram":self.chk_zram.isChecked(),"extra_pkgs":self.pkgs(),"timezone":self.combo_tz.currentData(),"locale":self.combo_lang.currentData(),"osprober":self.chk_osprober.isChecked()}
            self.w = InstallWorker(cfg, self.preview)
            self.w.progress.connect(lambda v,t:(self.pbar.setValue(v),self.pct_lbl.setText(f"{v}%"),self.st_lbl.setText(t)))
            self.w.log_msg.connect(self.log_box.append); self.w.finished.connect(lambda ok,m: QMessageBox.information(self,"Готово",m) if ok else QMessageBox.critical(self,"Ошибка",m))
            self.w.start(); return
        self.stack.setCurrentIndex(i+1); self.upd_ui()

if __name__ == "__main__":
    app = QApplication(sys.argv); app.setStyleSheet(QSS)
    w = RedvisionInstaller("--preview" in sys.argv); w.show(); sys.exit(app.exec())
