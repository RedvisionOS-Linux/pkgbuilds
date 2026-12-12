#!/usr/bin/env python3
import sys, os, json, shutil, tempfile, subprocess, urllib.request
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QProgressBar, QMessageBox,
    QFileDialog, QStackedWidget
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QIcon, QPainter, QPen, QColor, QPixmap

IS_WIN = sys.platform.startswith("win")
GITHUB_API_LATEST = "https://" + "https://github.com" + "repos/RedvisionOS-Linux/iso/releases/latest"
ARCH_ISO_URL = "https://" + "https://pkgbuild.com" + "iso/latest/archlinux-x86_64.iso"


class PrepareIsoWorker(QThread):
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(bool, str, str)

    def __init__(self, source_type, custom_url):
        super().__init__()
        self.source_type = source_type
        self.custom_url = custom_url
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def download_file(self, url, dest, prefix_label=""):
        req = urllib.request.Request(url, headers={'User-Agent': 'Redvision-Downloader/1.0'})
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest, 'wb') as out:
            total = int(resp.headers.get('Content-Length', 0))
            downloaded = 0
            while not self._cancel:
                chunk = resp.read(1024 * 512)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if total > 0:
                    pct = int(downloaded * 100 / total)
                    mb_done = downloaded / (1024 * 1024)
                    mb_tot = total / (1024 * 1024)
                    self.progress.emit(pct, f"{prefix_label} {mb_done:.0f} / {mb_tot:.0f} МБ ({pct}%)")
                else:
                    self.progress.emit(0, f"{prefix_label} {downloaded/(1024*1024):.0f} МБ...")

    def run(self):
        work_dir = os.path.join(tempfile.gettempdir(), "redvision-dl")
        os.makedirs(work_dir, exist_ok=True)
        final_iso = os.path.join(work_dir, "prepared.iso")
        suggested_name = "redvision-os.iso"

        try:
            if self.source_type == "redvision_latest":
                self.progress.emit(0, "Поиск последнего релиза Redvision OS на GitHub...")
                req = urllib.request.Request(GITHUB_API_LATEST, headers={'User-Agent': 'Redvision-Downloader/1.0'})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    rel = json.loads(resp.read().decode("utf-8"))

                assets = rel.get("assets", [])
                iso_assets = [a for a in assets if a["name"].endswith(".iso")]
                part_assets = sorted([a for a in assets if ".iso.part." in a["name"]], key=lambda x: x["name"])

                if iso_assets:
                    a = iso_assets[0]
                    suggested_name = a["name"]
                    self.download_file(a["browser_download_url"], final_iso, f"Скачивание {a['name']}:")
                elif part_assets:
                    suggested_name = part_assets[0]["name"].split(".part.")[0]
                    part_paths = []
                    for idx, a in enumerate(part_assets, 1):
                        if self._cancel:
                            break
                        p_file = os.path.join(work_dir, a["name"])
                        self.download_file(a["browser_download_url"], p_file, f"Часть {idx}/{len(part_assets)} ({a['name']}):")
                        part_paths.append(p_file)

                    if not self._cancel:
                        total_b = sum(os.path.getsize(p) for p in part_paths)
                        merged = 0
                        with open(final_iso, "wb") as out:
                            for idx, p in enumerate(part_paths, 1):
                                with open(p, "rb") as src:
                                    while not self._cancel:
                                        buf = src.read(1024 * 1024 * 4)
                                        if not buf:
                                            break
                                        out.write(buf)
                                        merged += len(buf)
                                        pct = int(merged * 100 / total_b) if total_b > 0 else 0
                                        self.progress.emit(pct, f"Соединение частей в единый ISO ({idx}/{len(part_paths)}): {pct}%")
                                try:
                                    os.remove(p)
                                except OSError:
                                    pass
                else:
                    self.finished.emit(False, "В последнем релизе Redvision OS не найдены файлы образа.", "")
                    return
            else:
                suggested_name = os.path.basename(self.custom_url.split("?")[0]) or "distro.iso"
                self.download_file(self.custom_url, final_iso, "Скачивание образа:")

            if self._cancel:
                if os.path.exists(final_iso):
                    os.remove(final_iso)
                self.finished.emit(False, "Загрузка отменена пользователем.", "")
                return

            self.progress.emit(100, "Образ скачан и готов! Выберите дальнейшее действие.")
            self.finished.emit(True, final_iso, suggested_name)
        except Exception as e:
            self.finished.emit(False, f"Ошибка загрузки: {e}", "")


class FlashUsbWorker(QThread):
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(bool, str)

    def __init__(self, iso_path, dev_id):
        super().__init__()
        self.iso_path = iso_path
        self.dev_id = dev_id

    def run(self):
        try:
            if IS_WIN:
                self._flash_windows()
            else:
                self._flash_linux()
        except subprocess.CalledProcessError:
            self.finished.emit(False, "Ошибка при записи на USB или отмена прав администратора.")
        except PermissionError:
            self.finished.emit(False, "Запустите Redvision Downloader от имени Администратора для записи на USB!")
        except Exception as e:
            self.finished.emit(False, str(e))

    def _flash_linux(self):
        cmd = f"umount {self.dev_id}* 2>/dev/null || true; dd if='{self.iso_path}' of='{self.dev_id}' bs=4M conv=fsync status=progress"
        subprocess.run(["pkexec", "bash", "-c", cmd], check=True)
        self.finished.emit(True, f"Образ успешно записан на {self.dev_id}!")

    def _flash_windows(self):
        disk_num = str(self.dev_id)
        self.progress.emit(1, f"Очистка разделов диска {disk_num} через diskpart...")
        dp_script = os.path.join(tempfile.gettempdir(), "rv_clean.txt")
        with open(dp_script, "w", encoding="ascii") as f:
            f.write(f"select disk {disk_num}\nclean\nconvert mbr\nexit\n")
        subprocess.run(["diskpart", "/s", dp_script], check=True, creationflags=0x08000000)

        phys_path = f"\\\\.\\PhysicalDrive{disk_num}"
        total = os.path.getsize(self.iso_path)
        written = 0
        chunk_size = 1024 * 1024 * 4

        with open(self.iso_path, "rb") as src, open(phys_path, "wb", buffering=0) as dst:
            while True:
                buf = src.read(chunk_size)
                if not buf:
                    break
                rem = len(buf) % 512
                if rem != 0:
                    buf += b"\x00" * (512 - rem)
                dst.write(buf)
                written += len(buf)
                pct = min(99, int(written * 100 / total)) if total > 0 else 0
                self.progress.emit(pct, f"Запись на флешку: {written/(1024*1024):.0f} / {total/(1024*1024):.0f} МБ ({pct}%)")

        self.progress.emit(100, "Запись завершена!")
        self.finished.emit(True, f"Образ успешно записан на PhysicalDrive{disk_num}!")


class RedvisionDownloader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Redvision Downloader")
        self.setWindowIcon(QIcon.fromTheme("redvision-logo", QIcon.fromTheme("drive-removable-media-usb")))
        self.setFixedSize(560, 410)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._drag_pos = None
        self.dl_worker = None
        self.flash_worker = None
        self.ready_iso_path = ""
        self.suggested_iso_name = "redvision-os.iso"

        self.setStyleSheet("""
            QWidget#MainFrame {
                background-color: #141414;
                border: 1px solid #2E2E2E;
                border-radius: 10px;
                color: #F2F2F2;
                font-family: 'Segoe UI', 'Noto Sans', sans-serif;
            }
            QLabel.Section {
                color: #9E9E9E;
                font-size: 11px;
                font-weight: bold;
                text-transform: uppercase;
            }
            QComboBox {
                background-color: #1E1E1E;
                border: 1px solid #353535;
                border-radius: 8px;
                padding: 10px 14px;
                color: #FFFFFF;
                font-size: 13px;
            }
            QComboBox:hover { border-color: #FF2C2C; background-color: #242424; }
            QComboBox::drop-down { border: none; width: 28px; }
            QPushButton#ActionBtn {
                background-color: #FF2C2C;
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 12px 16px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton#ActionBtn:hover { background-color: #E02020; }
QPushButton#ActionBtn:disabled { background-color: #332222; color: #777777; }
QPushButton#SecondaryBtn {
background-color: #222222;
color: #FFFFFF;
border: 1px solid #3A3A3A;
border-radius: 8px;
padding: 12px 16px;
font-weight: bold;
font-size: 13px;
}
QPushButton#SecondaryBtn:hover { border-color: #FF2C2C; background-color: #2A2A2A; }
QProgressBar {
background-color: #1E1E1E;
border: 1px solid #303030;
border-radius: 6px;
height: 16px;
text-align: center;
color: #FFFFFF;
font-size: 11px;
}
QProgressBar::chunk {
background-color: #FF2C2C;
border-radius: 5px;
}
""")
container = QWidget()
container.setObjectName("MainFrame")
self.setCentralWidget(container)
ml = QVBoxLayout(container)
ml.setContentsMargins(20, 12, 20, 20)
ml.setSpacing(12)
tb = QHBoxLayout()
tb.setContentsMargins(0, 0, 0, 4)
ico = QLabel()
ico.setPixmap(QIcon.fromTheme("redvision-logo", QIcon.fromTheme("drive-removable-media-usb")).pixmap(18, 18))
tb.addWidget(ico)
title = QLabel("  Redvision Downloader")
title.setStyleSheet("color: #CCCCCC; font-size: 12px; font-weight: bold;")
tb.addWidget(title)
tb.addStretch()
for kind, is_close, fn in [("min", False, self.showMinimized), ("close", True, self.close)]:
b = QPushButton()
b.setIcon(self.make_tb_icon(kind))
b.setIconSize(QSize(12, 12))
b.setFixedSize(36, 26)
hover = "#E81123" if is_close else "#2B2B2B"
b.setStyleSheet(f"QPushButton {{ background: transparent; border: none; border-radius: 5px; }} QPushButton:hover {{ background: {hover}; }}")
b.clicked.connect(fn)
tb.addWidget(b)
ml.addLayout(tb)
self.stack = QStackedWidget()
ml.addWidget(self.stack)
# ЭКРАН 1: Выбор и загрузка ОС
page1 = QWidget()
p1 = QVBoxLayout(page1)
p1.setContentsMargins(0, 0, 0, 0)
p1.setSpacing(14)
hdr1 = QLabel("Шаг 1. Загрузка образа системы")
hdr1.setStyleSheet("font-size: 18px; font-weight: bold; color: #FFFFFF;")
p1.addWidget(hdr1)
s1 = QLabel("Выберите операционную систему (части .part объединятся автоматически)")
s1.setProperty("class", "Section")
p1.addWidget(s1)
self.combo_os = QComboBox()
self.combo_os.addItem("Redvision OS (Актуальный выпуск — автосборка из GitHub)", ("redvision_latest", ""))
self.combo_os.addItem("Arch Linux (Официальный установочный образ x86_64)", ("url", ARCH_ISO_URL))
p1.addWidget(self.combo_os)
self.lbl_dl_status = QLabel("Нажмите «Скачать образ», чтобы загрузить и подготовить ISO.")
self.lbl_dl_status.setStyleSheet("color: #AAAAAA; font-size: 12px;")
p1.addWidget(self.lbl_dl_status)
self.pbar_dl = QProgressBar()
self.pbar_dl.setValue(0)
p1.addWidget(self.pbar_dl)
p1.addStretch()
self.btn_download = QPushButton("Скачать образ")
self.btn_download.setObjectName("ActionBtn")
self.btn_download.setCursor(Qt.CursorShape.PointingHandCursor)
self.btn_download.clicked.connect(self.start_download)
p1.addWidget(self.btn_download)
self.stack.addWidget(page1)
# ЭКРАН 2: Выбор действия (Записать на USB или Сохранить ISO)
page2 = QWidget()
p2 = QVBoxLayout(page2)
p2.setContentsMargins(0, 0, 0, 0)
p2.setSpacing(12)
hdr2 = QLabel("Шаг 2. Образ готов — выберите действие")
hdr2.setStyleSheet("font-size: 18px; font-weight: bold; color: #FFFFFF;")
p2.addWidget(hdr2)
self.lbl_ready_info = QLabel("Собранный образ: redvision-os.iso")
self.lbl_ready_info.setStyleSheet("color: #4ADE80; font-size: 13px; font-weight: bold;")
p2.addWidget(self.lbl_ready_info)
row_u = QHBoxLayout()
s_usb = QLabel("USB-накопитель для записи:")
s_usb.setProperty("class", "Section")
row_u.addWidget(s_usb)
row_u.addStretch()
btn_ref = QPushButton("Обновить")
btn_ref.setCursor(Qt.CursorShape.PointingHandCursor)
btn_ref.setStyleSheet("QPushButton { background: transparent; color: #FF2C2C; border: none; font-size: 12px; font-weight: bold; } QPushButton:hover { text-decoration: underline; }")
btn_ref.clicked.connect(self.refresh_usb)
row_u.addWidget(btn_ref)
p2.addLayout(row_u)
self.combo_usb = QComboBox()
p2.addWidget(self.combo_usb)
self.lbl_flash_status = QLabel("Выберите запись на USB-флешку или сохранение ISO на диск.")
self.lbl_flash_status.setStyleSheet("color: #AAAAAA; font-size: 12px;")
p2.addWidget(self.lbl_flash_status)
self.pbar_flash = QProgressBar()
self.pbar_flash.setValue(0)
p2.addWidget(self.pbar_flash)
p2.addStretch()
btns_row = QHBoxLayout()
btns_row.setSpacing(10)
self.btn_save_iso = QPushButton("Сохранить ISO")
self.btn_save_iso.setObjectName("SecondaryBtn")
self.btn_save_iso.setCursor(Qt.CursorShape.PointingHandCursor)
self.btn_save_iso.clicked.connect(self.save_iso_to_disk)
btns_row.addWidget(self.btn_save_iso, 1)
self.btn_flash_usb = QPushButton("Записать на флешку")
self.btn_flash_usb.setObjectName("ActionBtn")
self.btn_flash_usb.setCursor(Qt.CursorShape.PointingHandCursor)
self.btn_flash_usb.clicked.connect(self.flash_to_usb)
btns_row.addWidget(self.btn_flash_usb, 1)
p2.addLayout(btns_row)
btn_back = QPushButton("← Выбрать другую ОС")
btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
btn_back.setStyleSheet("QPushButton { background: transparent; color: #888888; border: none; font-size: 12px; } QPushButton:hover { color: #FFFFFF; }")
btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
p2.addWidget(btn_back)
self.stack.addWidget(page2)
def make_tb_icon(self, kind):
pm = QPixmap(12, 12)
pm.fill(Qt.GlobalColor.transparent)
p = QPainter(pm)
p.setPen(QPen(QColor("#EBEBEB"), 1.2))
if kind == "min":
p.drawLine(1, 6, 11, 6)
else:
p.drawLine(2, 2, 10, 10)
p.drawLine(10, 2, 2, 10)
p.end()
return QIcon(pm)
def mousePressEvent(self, e):
if e.button() == Qt.MouseButton.LeftButton and e.position().y() < 36:
self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
def mouseMoveEvent(self, e):
if self._drag_pos is not None:
self.move(e.globalPosition().toPoint() - self._drag_pos)
def mouseReleaseEvent(self, e):
self._drag_pos = None
def start_download(self):
if self.dl_worker and self.dl_worker.isRunning():
self.dl_worker.cancel()
return
src_type, custom_url = self.combo_os.currentData()
self.combo_os.setEnabled(False)
self.btn_download.setText("Отменить загрузку")
self.pbar_dl.setValue(0)
self.dl_worker = PrepareIsoWorker(src_type, custom_url)
self.dl_worker.progress.connect(lambda v, t: (self.pbar_dl.setValue(v), self.lbl_dl_status.setText(t)))
self.dl_worker.finished.connect(self.on_download_finished)
self.dl_worker.start()
def on_download_finished(self, ok, res, suggested_name):
self.combo_os.setEnabled(True)
self.btn_download.setText("Скачать образ")
if not ok:
self.lbl_dl_status.setText(res)
QMessageBox.critical(self, "Ошибка", res)
return
self.ready_iso_path = res
self.suggested_iso_name = suggested_name
sz_gb = os.path.getsize(res) / (1024 ** 3)
self.lbl_ready_info.setText(f"Готовый образ: {suggested_name} ({sz_gb:.2f} ГБ)")
self.refresh_usb()
self.stack.setCurrentIndex(1)
def refresh_usb(self):
self.combo_usb.clear()
try:
if IS_WIN:
ps_cmd = "Get-Disk | Where-Object {$_.BusType -eq 'USB'} | Select-Object Number,FriendlyName,Size | ConvertTo-Json"
out = subprocess.check_output(["powershell", "-NoProfile", "-Command", ps_cmd], text=True, creationflags=0x08000000)
if out.strip():
data = json.loads(out)
if isinstance(data, dict):
data = [data]
for d in data:
num = d.get("Number")
name = d.get("FriendlyName") or "USB Drive"
sz_gb = (d.get("Size") or 0) / (1024 ** 3)
self.combo_usb.addItem(f"{name} ({sz_gb:.1f} ГБ) — Диск {num}", str(num))
else:
out = subprocess.check_output(["lsblk", "-J", "-o", "NAME,SIZE,MODEL,TRAN,RM,TYPE"], text=True)
data = json.loads(out)
for dev in data.get("blockdevices", []):
if dev.get("type") == "disk" and (dev.get("tran") == "usb" or dev.get("rm") in (True, "1", 1)):
path = f"/dev/{dev['name']}"
model = (dev.get("model") or "USB Drive").strip()
size = dev.get("size") or "?"
self.combo_usb.addItem(f"{model} ({size}) — [{path}]", path)
except Exception as e:
self.lbl_flash_status.setText(f"Ошибка чтения дисков: {e}")
if self.combo_usb.count() == 0:
self.combo_usb.addItem("USB-накопители не обнаружены", "")
self.btn_flash_usb.setEnabled(False)
else:
self.btn_flash_usb.setEnabled(True)
def save_iso_to_disk(self):
dl_dir = os.path.join(os.path.expanduser("~"), "Downloads") if IS_WIN else os.path.expanduser("~/Загрузки" if os.path.exists(os.path.expanduser("~/Загрузки")) else "~")
save_path, _ = QFileDialog.getSaveFileName(
self, "Сохранить ISO-образ", os.path.join(dl_dir, self.suggested_iso_name), "Образы дисков (*.iso)"
)
if not save_path:
return
try:
self.lbl_flash_status.setText("Сохранение файла на диск...")
QApplication.processEvents()
shutil.copy2(self.ready_iso_path, save_path)
self.pbar_flash.setValue(100)
self.lbl_flash_status.setText(f"ISO сохранён: {save_path}")
QMessageBox.information(self, "Сохранено", f"ISO-образ успешно сохранён:\n{save_path}")
except Exception as e:
QMessageBox.critical(self, "Ошибка сохранения", str(e))
def flash_to_usb(self):
dev = self.combo_usb.currentData()
if not dev:
QMessageBox.warning(self, "Внимание", "Подключите USB-флешку и нажмите «Обновить»!")
return
ans = QMessageBox.warning(
self, "Подтверждение записи",
f"Все данные на накопителе {self.combo_usb.currentText()} будут безвозвратно уничтожены!\n\nЗаписать образ?",
QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
)
if ans != QMessageBox.StandardButton.Yes:
return
self.btn_flash_usb.setEnabled(False)
self.btn_save_iso.setEnabled(False)
self.combo_usb.setEnabled(False)
if not IS_WIN:
self.pbar_flash.setRange(0, 0)
self.lbl_flash_status.setText(f"Идёт запись на {dev}... Не извлекайте флешку!")
self.flash_worker = FlashUsbWorker(self.ready_iso_path, dev)
self.flash_worker.progress.connect(lambda v, t: (self.pbar_flash.setValue(v), self.lbl_flash_status.setText(t)))
self.flash_worker.finished.connect(self.on_flash_done)
self.flash_worker.start()
def on_flash_done(self, ok, msg):
self.btn_flash_usb.setEnabled(True)
self.btn_save_iso.setEnabled(True)
self.combo_usb.setEnabled(True)
self.pbar_flash.setRange(0, 100)
self.pbar_flash.setValue(100 if ok else 0)
self.lbl_flash_status.setText(msg)
if ok:
QMessageBox.information(self, "Готово", msg)
else:
QMessageBox.critical(self, "Ошибка", msg)
if name == "main":
app = QApplication(sys.argv)
w = RedvisionDownloader()
w.show()
sys.exit(app.exec())
