#!/usr/bin/env python3
"""
Build an HTML page linking every installed browser extension to its Chrome Web Store page.

Usage:
    python3 extensions_to_html.py                      # Brave, Default profile -> extensions.html
    python3 extensions_to_html.py --profile "Profile 1"
    python3 extensions_to_html.py --browser chrome -o ~/Desktop/chrome-extensions.html
    python3 extensions_to_html.py --user-data-dir "/path/to/Browser/User Data"

Works on macOS, Linux and Windows for Brave, Chrome, Edge and Chromium.
"""
import argparse
import glob
import html
import json
import os
import platform
import sys
from datetime import datetime

STORE_URL = "https://chromewebstore.google.com/detail/{id}"

USER_DATA_DIRS = {
    "Darwin": {
        "brave": "~/Library/Application Support/BraveSoftware/Brave-Browser",
        "brave-origin": "~/Library/Application Support/BraveSoftware/*Origin*",
        "chrome": "~/Library/Application Support/Google/Chrome",
        "edge": "~/Library/Application Support/Microsoft Edge",
        "chromium": "~/Library/Application Support/Chromium",
    },
    "Linux": {
        "brave": "~/.config/BraveSoftware/Brave-Browser",
        "brave-origin": "~/.config/BraveSoftware/*Origin*",
        "chrome": "~/.config/google-chrome",
        "edge": "~/.config/microsoft-edge",
        "chromium": "~/.config/chromium",
    },
    "Windows": {
        "brave": r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data",
        "brave-origin": r"%LOCALAPPDATA%\BraveSoftware\*Origin*\User Data",
        "chrome": r"%LOCALAPPDATA%\Google\Chrome\User Data",
        "edge": r"%LOCALAPPDATA%\Microsoft\Edge\User Data",
        "chromium": r"%LOCALAPPDATA%\Chromium\User Data",
    },
}


def load_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return {}


def localized(value, ext_dir, manifest):
    """Resolve __MSG_key__ strings from the extension's _locales folder."""
    if not isinstance(value, str) or not value.startswith("__MSG_"):
        return value or ""
    key = value[6:-2].lower()
    for loc in (manifest.get("default_locale"), "en", "en_US", "en_GB"):
        if not loc:
            continue
        msgs = load_json(os.path.join(ext_dir, "_locales", loc, "messages.json"))
        for k, v in msgs.items():
            if k.lower() == key and isinstance(v, dict):
                return v.get("message", "")
    return value


def version_key(v):
    return [int(p) if p.isdigit() else 0 for p in v.split("_")[0].split(".")]


def collect(profile_dir):
    settings = {}
    for name in ("Preferences", "Secure Preferences"):
        settings.update(load_json(os.path.join(profile_dir, name)).get("extensions", {}).get("settings", {}))

    found = {}
    for manifest_path in glob.glob(os.path.join(profile_dir, "Extensions", "*", "*", "manifest.json")):
        ext_dir = os.path.dirname(manifest_path)
        version_dir = os.path.basename(ext_dir)
        ext_id = os.path.basename(os.path.dirname(ext_dir))
        # keep only the newest version folder of each extension
        if ext_id in found and version_key(found[ext_id]["_vdir"]) >= version_key(version_dir):
            continue
        m = load_json(manifest_path)
        if not m:
            continue
        s = settings.get(ext_id, {})
        disabled = bool(s.get("disable_reasons")) or s.get("state") == 0
        update_url = m.get("update_url", "")
        found[ext_id] = {
            "_vdir": version_dir,
            "id": ext_id,
            "name": localized(m.get("name"), ext_dir, m) or ext_id,
            "description": localized(m.get("description"), ext_dir, m),
            "version": m.get("version", ""),
            "enabled": not disabled,
            # extensions updated from Google are the ones that have a Web Store page
            "in_store": (not update_url) or "google.com" in update_url,
            "is_app": "app" in m and "launch" in m.get("app", {}),
        }
    return sorted(found.values(), key=lambda e: e["name"].lower())


def render(exts, title):
    def card(e):
        name = html.escape(e["name"])
        desc = html.escape(e["description"])
        badge = "" if e["enabled"] else '<span class="badge">disabled</span>'
        link = (f'<a href="{STORE_URL.format(id=e["id"])}" target="_blank" rel="noopener">{name}</a>'
                if e["in_store"] else f"<span>{name}</span>")
        return (f'<li class="{"" if e["enabled"] else "off"}">{link}{badge}'
                f'<div class="meta">v{html.escape(e["version"])} · <code>{e["id"]}</code></div>'
                f'{f"<p>{desc}</p>" if desc else ""}</li>')

    store = [e for e in exts if e["in_store"]]
    other = [e for e in exts if not e["in_store"]]
    other_block = ""
    if other:
        other_block = ("<h2>Not from the Chrome Web Store</h2>"
                       "<p class='note'>Built-in components or extensions installed from elsewhere.</p>"
                       f"<ul>{''.join(card(e) for e in other)}</ul>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  body {{ font: 15px/1.5 -apple-system, system-ui, sans-serif; max-width: 820px; margin: 40px auto; padding: 0 20px; color: #1d1d1f; }}
  h1 {{ font-size: 24px; margin-bottom: 4px; }}
  h2 {{ font-size: 18px; margin-top: 40px; }}
  .note, .meta {{ color: #6e6e73; font-size: 13px; }}
  ul {{ list-style: none; padding: 0; }}
  li {{ padding: 12px 0; border-bottom: 1px solid #e5e5ea; }}
  li.off {{ opacity: .55; }}
  li p {{ margin: 4px 0 0; font-size: 14px; color: #3a3a3c; }}
  a {{ font-weight: 600; color: #0066cc; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .badge {{ margin-left: 8px; font-size: 11px; padding: 1px 6px; border-radius: 4px; background: #e5e5ea; }}
  code {{ font-size: 12px; }}
  @media (prefers-color-scheme: dark) {{
    body {{ background: #1c1c1e; color: #f2f2f7; }} li {{ border-color: #3a3a3c; }}
    li p {{ color: #c7c7cc; }} a {{ color: #4da3ff; }} .badge {{ background: #3a3a3c; }}
  }}
</style></head><body>
<h1>{html.escape(title)}</h1>
<p class="note">{len(store)} extensions with a store page · generated {datetime.now():%Y-%m-%d %H:%M}</p>
<ul>{''.join(card(e) for e in store)}</ul>
{other_block}
</body></html>
"""


def discover(dirs):
    """Print every Chromium-style data folder that has profiles with extensions."""
    roots = set()
    for pattern in dirs.values():
        path = os.path.expandvars(os.path.expanduser(pattern))
        # look at the vendor folder (e.g. BraveSoftware) so unknown channels show up too
        vendor = os.path.dirname(path.replace(os.sep + "User Data", ""))
        for d in glob.glob(os.path.join(vendor, "*")):
            roots.add(os.path.join(d, "User Data") if os.path.isdir(os.path.join(d, "User Data")) else d)
    found = False
    for root in sorted(roots):
        profiles = sorted(os.path.basename(os.path.dirname(e))
                          for e in glob.glob(os.path.join(root, "*", "Extensions")))
        if profiles:
            found = True
            print(f"{root}\n    profiles: {', '.join(profiles)}")
    if not found:
        print("No browser data folders with extensions were found.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--browser", default="brave-origin",
                   choices=["brave-origin", "brave", "chrome", "edge", "chromium"])
    p.add_argument("--list", action="store_true",
                   help="show every Chromium browser folder and profile found, then exit")
    p.add_argument("--profile", default="Default", help='profile folder, e.g. "Profile 1"')
    p.add_argument("--user-data-dir", help="override the browser's user data folder")
    p.add_argument("-o", "--output", default="configs/brave/extensions.html")
    p.add_argument("--open", action="store_true", help="open the result in your browser")
    a = p.parse_args()

    dirs = USER_DATA_DIRS.get(platform.system(), USER_DATA_DIRS["Linux"])
    if a.list:
        discover(dirs)
        return
    base = a.user_data_dir or dirs[a.browser]
    base = os.path.expandvars(os.path.expanduser(base))
    if any(c in base for c in "*?["):
        matches = sorted(glob.glob(base))
        if not matches:
            sys.exit(f"Could not find a {a.browser} data folder matching {base}\n"
                     "Run with --list to see which browser folders exist, "
                     "then pass the right one with --user-data-dir.")
        base = matches[0]
    profile_dir = os.path.join(base, a.profile)
    if not os.path.isdir(os.path.join(profile_dir, "Extensions")):
        sys.exit(f"No Extensions folder in {profile_dir}\n"
                 f"Profiles found: {', '.join(sorted(os.listdir(os.path.dirname(profile_dir)))) if os.path.isdir(os.path.dirname(profile_dir)) else 'none'}")

    exts = collect(profile_dir)
    title = f"{a.browser.capitalize()} extensions ({a.profile})"
    out = os.path.expanduser(a.output)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(exts, title))
    print(f"Wrote {len(exts)} extensions to {out}")
    if a.open:
        import webbrowser
        webbrowser.open("file://" + os.path.abspath(out))


if __name__ == "__main__":
    main()
