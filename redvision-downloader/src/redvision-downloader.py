#!/usr/bin/env python3
import sys, os, json, shutil, tempfile, subprocess, urllib.request
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QProgressBar, QMessageBox,
    QFileDialog, QStackedWidget
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QIcon, QPainter, QPen, QColor, QPixmap

IS_WIN = sys.platform.startswith('win')
PROTO = 'https' + '://'
GITHUB_API_LATEST = PROTO + 'api.github.' + 'com/repos/RedvisionOS-Linux/iso/releases/latest'
ARCH_ISO_URL = PROTO + 'geo.mirror.pkgbuild.' + 'com/iso/latest/archlinux-x86_64.iso'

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

    def download_file(self, url, dest, prefix_label=''):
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
                    self.progress.emit(pct, f'{prefix_label} {downloaded/(1024*1024):.0f} / {total/(1024*1024):.0f} МБ ({pct}%)')
                else:
                    self.progress.emit(0, f'{prefix_label} {downloaded/(1024*1024):.0f} МБ...')

    def run(self):
        work_dir = os.path.join(tempfile.gettempdir(), 'redvision-dl')
        os.makedirs(work_dir, exist_ok=True)
        final_iso = os.path.join(work_dir, 'prepared.iso')
        suggested_name = 'redvision-os.iso'
        try:
            if self.source_type == 'redvision_latest':
                self.progress.emit(0, 'Поиск последнего релиза Redvision OS...')
                req = urllib.request.Request(GITHUB_API_LATEST, headers={'User-Agent': 'Redvision-Downloader/1.0'})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    rel = json.loads(resp.read().decode('utf-8'))
                assets = rel.get('assets', [])
                iso_assets = [a for a in assets if a['name'].endswith('.iso')]
                part_assets = sorted([a for a in assets if '.iso.part.' in a['name']], key=lambda x: x['name'])
                if iso_assets:
                    a = iso_assets[0]
                    suggested_name = a['name']
                    self.download_file(a['browser_download_url'], final_iso, f"Скачивание {a['name']}:")
                elif part_assets:
                    suggested_name = part_assets[0]['name'].split('.part.')[0]
                    part_paths = []
                    for idx, a in enumerate(part_assets, 1):
                        if self._cancel:
                            break
                        p_file = os.path.join(work_dir, a['name'])
                        self.download_file(a['browser_download_url'], p_file, f"Часть {idx}/{len(part_assets)}:")
                        part_paths.append(p_file)
                    if not self._cancel:
                        total_b = sum(os.path.getsize(p) for p in part_paths)
                        merged = 0
                        with open(final_iso, 'wb') as out:
                            for idx, p in enumerate(part_paths, 1):
                                with open(p, 'rb') as src:
                                    while not self._cancel:
                                        buf = src.read(1024 * 1024 * 4)
                                        if not buf:
                                            break
                                        out.write(buf)
                                        merged += len(buf)
                                        pct = int(merged * 100 / total_b) if total_b > 0 else 0
                                        self.progress.emit(pct, f'Сборка ISO ({idx}/{len(part_paths)}): {pct}%')
                                try:
                                    os.remove(p)
                                except OSError:
                                    pass
                else:
                    self.finished.emit(False, 'В последнем релизе не найдены файлы образа.', '')
                    return
            else:
                suggested_name = os.path.basename(self.custom_url.split('?')[0]) or 'distro.iso'
                self.download_file(self.custom_url, final_iso, 'Скачивание образа:')
            if self._cancel:
                if os.path.exists(final_iso):
                    os.remove(final_iso)
                self.finished.emit(False, 'Загрузка отменена.', '')
                return
            self.progress.emit(100, 'Образ готов! Выберите дальнейшее действие.')
            self.finished.emit(True, final_iso, suggested_name)
        except Exception as e:
            self.finished.emit(False, f'Ошибка загрузки: {e}', '')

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
            self.finished.emit(False, 'Ошибка записи на USB или отказ в правах.')
        except PermissionError:
            self.finished.emit(False, 'Запустите от имени Администратора!')
        except Exception as e:
            self.finished.emit(False, str(e))

    def _flash_linux(self):
        cmd = f"umount {self.dev_id}* 2>/dev/null || true; dd if='{self.iso_path}' of='{self.dev_id}' bs=4M conv=fsync status=progress"
        subprocess.run(['pkexec', 'bash', '-c', cmd], check=True)
        self.finished.emit(True, f'Образ записан на {self.dev_id}!')

    def _flash_windows(self):
        disk_num = str(self.dev_id)
        self.progress.emit(1, f'Очистка диска {disk_num} через diskpart...')
        dp_script = os.path.join(tempfile.gettempdir(), 'rv_clean.txt')
        with open(dp_script, 'w', encoding='ascii') as f:
            f.write(f'select disk {disk_num}\nclean\nconvert mbr\nexit\n')
        subprocess.run(['diskpart', '/s', dp_script], check=True, creationflags=0x08000000)
        phys_path = f'\\\\.\\PhysicalDrive{disk_num}'
        total = os.path.getsize(self.iso_path)
        written = 0
        chunk_size = 1024 * 1024 * 4
        with open(self.iso_path, 'rb') as src, open(phys_path, 'wb', buffering=0) as dst:
            while True:
                buf = src.read(chunk_size)
                if not buf:
                    break
                rem = len(buf) % 512
                if rem != 0:
                    buf += b'\x00' * (512 - rem)
                dst.write(buf)
                written += len(buf)
                pct = min(99, int(written * 100 / total)) if total > 0 else 0
                self.progress.emit(pct, f'Запись: {written/(1024*1024):.0f} / {total/(1024*1024):.0f} МБ ({pct}%)')
        self.progress.emit(100, 'Запись завершена!')
        self.finished.emit(True, f'Образ записан на PhysicalDrive{disk_num}!')
