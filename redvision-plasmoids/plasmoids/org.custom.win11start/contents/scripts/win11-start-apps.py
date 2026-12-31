import os, json, configparser

SEARCH_DIRS = [
    os.path.expanduser("~/.local/share/applications"),
    os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
    "/usr/local/share/applications",
    "/usr/share/applications",
    "/var/lib/flatpak/exports/share/applications",
    "/var/lib/snapd/desktop/applications",
]

CAT_MAP = {
    "Network": "Интернет",
    "WebBrowser": "Интернет",
    "Game": "Игры",
    "AudioVideo": "Мультимедиа",
    "Audio": "Мультимедиа",
    "Video": "Мультимедиа",
    "Development": "Разработка",
    "Graphics": "Графика",
    "Office": "Офис",
    "System": "Система",
    "Settings": "Система",
    "Utility": "Утилиты",
}

def get_lang_keys():
    locales = []
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "")
        if val:
            locales.extend(val.split(":"))
    if not locales:
        locales = ["ru_RU"]
    keys = []
    for loc in locales:
        loc = loc.split(".")[0].split("@")[0]
        if not loc or loc in ("C", "POSIX"):
            continue
        base = loc.split("_")[0]
        for key in (f"Name[{loc}]", f"Name[{base}]"):
            if key not in keys:
                keys.append(key)
    keys.append("Name")
    return keys

def parse_desktop(path, name_keys):
    cp = configparser.ConfigParser(interpolation=None)
    try:
        cp.read(path, encoding="utf-8")
    except Exception:
        return None
    if "Desktop Entry" not in cp:
        return None
    de = cp["Desktop Entry"]
    if de.get("NoDisplay", "").lower() == "true" or de.get("Hidden", "").lower() == "true":
        return None
    if de.get("Type", "Application") != "Application":
        return None
    if not de.get("Exec", "").strip():
        return None

    name = ""
    for k in name_keys:
        if k in de and de[k].strip():
            name = de[k].strip()
            break
    if not name:
        return None

    icon = de.get("Icon", "application-x-executable").strip()
    raw_cats = [c.strip() for c in de.get("Categories", "").split(";") if c.strip()]
    cat = "Прочее"
    for rc in raw_cats:
        if rc in CAT_MAP:
            cat = CAT_MAP[rc]
            break

    return {
        "id": os.path.basename(path),
        "name": name,
        "icon": icon,
        "category": cat,
        "desktopPath": path,
    }

def main():
    name_keys = get_lang_keys()
    seen = set()
    apps = []
    for d in SEARCH_DIRS:
        if not os.path.isdir(d):
            continue
        for root_dir, _, files in os.walk(d):
            for f in files:
                if not f.endswith(".desktop") or f in seen:
                    continue
                # A higher priority directory wins even if the entry is hidden
                seen.add(f)
                item = parse_desktop(os.path.join(root_dir, f), name_keys)
                if item:
                    apps.append(item)
    apps.sort(key=lambda x: x["name"].lower())
    print(json.dumps(apps, ensure_ascii=False))

if __name__ == "__main__":
    main()
