#!/usr/bin/env python3
import os
import sys
import json
import time
import fcntl
import tempfile
import hashlib
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()

UID = os.getuid()
RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
STATE_FILE = os.path.join(RUNTIME_DIR, f"win11_tray_{UID}.json")
ICON_DIR = os.path.join(RUNTIME_DIR, f"win11_tray_icons_{UID}")
LOCK_FILE = os.path.join(RUNTIME_DIR, f"win11_tray_{UID}.lock")
os.makedirs(ICON_DIR, exist_ok=True)


def acquire_single_instance():
    fd = os.open(LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    os.ftruncate(fd, 0)
    os.write(fd, str(os.getpid()).encode("ascii"))
    return fd

def save_argb_icon(pixmap_array, item_id):
    if not pixmap_array:
        return ""
    best = max(pixmap_array, key=lambda x: int(x[0]) * int(x[1]))
    w, h, data = int(best[0]), int(best[1]), bytes(best[2])
    if w <= 0 or h <= 0 or len(data) != w * h * 4:
        return ""
    try:
        from PIL import Image
        rgba = bytearray(len(data))
        rgba[0::4] = data[1::4]
        rgba[1::4] = data[2::4]
        rgba[2::4] = data[3::4]
        rgba[3::4] = data[0::4]
        img = Image.frombytes("RGBA", (w, h), bytes(rgba)).resize((22, 22), Image.Resampling.LANCZOS)
        digest = hashlib.md5(data).hexdigest()[:8]
        safe_prefix = "".join(c if c.isalnum() else "_" for c in item_id) + "_"
        safe_name = f"{safe_prefix}{digest}.png"
        out_path = os.path.join(ICON_DIR, safe_name)
        if not os.path.exists(out_path):
            for old_f in os.listdir(ICON_DIR):
                if old_f.startswith(safe_prefix):
                    try:
                        os.remove(os.path.join(ICON_DIR, old_f))
                    except Exception:
                        pass
            img.save(out_path, "PNG")
        return "file://" + out_path
    except Exception:
        return ""

def extract_title(all_props, item_id):
    tt = all_props.get("ToolTip", None)
    if tt and len(tt) >= 4:
        tt_title = str(tt[2]).strip()
        tt_sub = str(tt[3]).strip()
        if tt_title and tt_sub and tt_sub != tt_title:
            return f"{tt_title} — {tt_sub}"
        if tt_title:
            return tt_title
    title = str(all_props.get("Title", "")).strip()
    return title if title else item_id

def update_items(*args):
    items_out = []
    try:
        watcher = bus.get_object("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher")
        props = dbus.Interface(watcher, "org.freedesktop.DBus.Properties")
        registered = props.Get("org.kde.StatusNotifierWatcher", "RegisteredStatusNotifierItems")
    except Exception:
        registered = []

    for entry in registered:
        entry_str = str(entry)
        if "/" in entry_str:
            service, path = entry_str.split("/", 1)
            path = "/" + path
        else:
            service, path = entry_str, "/StatusNotifierItem"

        try:
            obj = bus.get_object(service, path)
            p_iface = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
            all_props = p_iface.GetAll("org.kde.StatusNotifierItem")

            status = str(all_props.get("Status", "Active"))
            if status == "Passive":
                continue

            item_id = str(all_props.get("Id", service))
            title = extract_title(all_props, item_id)
            menu_path = str(all_props.get("Menu", ""))

            icon_name = str(all_props.get("IconName", ""))
            icon_theme_path = str(all_props.get("IconThemePath", ""))
            icon_source = icon_name

            if icon_theme_path and icon_name:
                for ext in (".png", ".svg", ""):
                    cand = os.path.join(icon_theme_path, icon_name + ext)
                    if os.path.exists(cand):
                        icon_source = "file://" + cand
                        break

            if not icon_source or (icon_source.startswith("file://") and not os.path.exists(icon_source[7:])):
                pixmap = all_props.get("IconPixmap", [])
                saved = save_argb_icon(pixmap, item_id)
                if saved:
                    icon_source = saved
                elif not icon_source:
                    icon_source = "application-x-executable"

            items_out.append({
                "id": item_id,
                "title": title,
                "icon": icon_source,
                "service": service,
                "path": path,
                "menu": menu_path
            })
        except Exception:
            continue

    tmp_file = STATE_FILE + ".tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(items_out, f, ensure_ascii=False)
    os.replace(tmp_file, STATE_FILE)
    return True

def parse_dbusmenu(service, menu_path):
    if not menu_path or menu_path == "/":
        return []
    try:
        obj = bus.get_object(service, menu_path)
        dm = dbus.Interface(obj, "com.canonical.dbusmenu")
        try:
            dm.AboutToShow(0)
        except Exception:
            pass
        _, layout = dm.GetLayout(0, 2, ["label", "enabled", "visible", "type", "icon-name", "toggle-type", "toggle-state"])
        result = []
        children = layout[2] if len(layout) > 2 else []
        for child in children:
            cid = int(child[0])
            cprops = child[1] if len(child) > 1 else {}
            if not bool(cprops.get("visible", True)):
                continue
            ctype = str(cprops.get("type", "standard"))
            label = str(cprops.get("label", "")).replace("_", "")
            enabled = bool(cprops.get("enabled", True))
            icon_name = str(cprops.get("icon-name", ""))
            toggle_type = str(cprops.get("toggle-type", ""))
            toggle_state = int(cprops.get("toggle-state", -1))

            if toggle_state == 1:
                prefix = "✓ " if toggle_type == "checkmark" else "● "
                label = prefix + label

            if ctype == "separator" or not label:
                result.append({"id": cid, "separator": True})
            else:
                result.append({
                    "id": cid,
                    "label": label,
                    "enabled": enabled,
                    "icon": icon_name,
                    "separator": False
                })
        return result
    except Exception:
        return []

def trigger_menu_item(service, menu_path, item_id):
    try:
        obj = bus.get_object(service, menu_path)
        dm = dbus.Interface(obj, "com.canonical.dbusmenu")
        dm.Event(int(item_id), "clicked", dbus.String("", variant_level=1), dbus.UInt32(int(time.time())))
    except Exception:
        pass

mode = sys.argv[1] if len(sys.argv) > 1 else "--daemon"
if mode == "--click" and len(sys.argv) >= 5:
    service, path, btn = sys.argv[2], sys.argv[3], sys.argv[4]
    gx = int(float(sys.argv[5])) if len(sys.argv) > 5 else 0
    gy = int(float(sys.argv[6])) if len(sys.argv) > 6 else 0
    try:
        obj = bus.get_object(service, path)
        sni = dbus.Interface(obj, "org.kde.StatusNotifierItem")
        if btn == "left":
            sni.Activate(gx, gy)
        elif btn == "middle":
            sni.SecondaryActivate(gx, gy)
        elif btn == "right":
            sni.ContextMenu(gx, gy)
    except Exception:
        pass
    sys.exit(0)
elif mode == "--get-menu" and len(sys.argv) >= 4:
    items = parse_dbusmenu(sys.argv[2], sys.argv[3])
    print(json.dumps(items, ensure_ascii=False))
    sys.exit(0)
elif mode == "--menu-event" and len(sys.argv) >= 5:
    trigger_menu_item(sys.argv[2], sys.argv[3], sys.argv[4])
    sys.exit(0)
elif mode != "--daemon":
    sys.stderr.write("usage: win11-tray-bridge.py [--daemon | --click SERVICE PATH BUTTON [X Y] | --get-menu SERVICE MENU | --menu-event SERVICE MENU ID]\n")
    sys.exit(2)

# Only one daemon may own the StatusNotifierHost registration
_lock_fd = acquire_single_instance()
if _lock_fd is None:
    sys.exit(0)

host_name = f"org.kde.StatusNotifierHost-{os.getpid()}"
bus_name = dbus.service.BusName(host_name, bus)

bus.add_signal_receiver(update_items, dbus_interface="org.kde.StatusNotifierItem")
bus.add_signal_receiver(update_items, dbus_interface="org.kde.StatusNotifierWatcher")
bus.add_signal_receiver(update_items, signal_name="NameOwnerChanged", dbus_interface="org.freedesktop.DBus")

try:
    watcher = bus.get_object("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher")
    w_iface = dbus.Interface(watcher, "org.kde.StatusNotifierWatcher")
    w_iface.RegisterStatusNotifierHost(host_name)
except Exception:
    pass

update_items()
GLib.timeout_add(450, update_items)
GLib.MainLoop().run()
