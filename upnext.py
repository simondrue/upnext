"""upnext: your current and next meeting, driven from the SwiftBar menu or the terminal.

  upnext menu              SwiftBar menu output
  upnext fetch             read the calendars now
  upnext settings          change the settings in a form
  upnext join <id>         open a meeting's Teams or Zoom link
  upnext copy <id>         copy a meeting's location
  upnext update            update upnext from its git remote
"""
import base64
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from lib.pick import minutes, pill, short

HERE = Path(__file__).resolve().parent
SELF = HERE / "upnext"
CONF = Path.home() / ".config/upnext"
SETTINGS, CACHE, ICONS = CONF / "settings.json", CONF / "cache.json", CONF / "icons"

COLORS = {"Blue": "#0A7AFF", "Purple": "#AF52DE", "Teal": "#30B0C7", "Green": "#34C759",
          "Orange": "#FF9500", "Pink": "#FF2D55", "Brown": "#A2845E", "Grey": "#8E8E93"}
DEFAULTS = {"calendars": [], "interval": 15, "amber": 15, "red": 5, "width": 260, "hide": ""}
RETRY = 2 * 60           # seconds between tries after a failed update
OFFLINE_AFTER = 60 * 60  # seconds offline before it counts as an error
GREY = "#6E6E73,#A1A1A6"
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


# ---- Files. The links and meetings are private, so only the user can read them. ----

def load(file, default):
    try:
        return json.loads(file.read_text())
    except FileNotFoundError:
        return default


def save(file, data):
    CONF.mkdir(parents=True, exist_ok=True, mode=0o700)
    part = file.with_suffix(f".{os.getpid()}.tmp")
    with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    part.replace(file)


def settings():
    return DEFAULTS | load(SETTINGS, {})


def key(calendar):
    """A changed link starts with an empty cache."""
    return hashlib.sha256(calendar["link"].encode()).hexdigest()[:16]


# ---- Reading the calendars ----

def update_one(link, old):
    from lib import feed  # slow to load, and not needed to draw the menu
    now = time.time()
    try:
        return {"meetings": feed.meetings(feed.download(link)), "updated": now, "tried": now}
    except feed.Broken as e:
        return old | {"tried": now, "broken": True, "error": str(e)}
    except feed.Offline as e:
        return old | {"tried": now, "broken": False, "error": str(e), "offline_since": old.get("offline_since", now)}


def fetch():
    CONF.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(CONF / "fetch.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return  # already running
        calendars, old = settings()["calendars"], load(CACHE, {})
        cache = {key(c): update_one(c["link"], old.get(key(c), {})) for c in calendars}
        save(CACHE, cache)
    for c in calendars:
        entry = cache[key(c)]
        print(f"{c['name']}: {entry.get('error') or str(len(entry['meetings'])) + ' meetings'}")
    refresh()


def due(entry, interval, now):
    wait = min(RETRY, interval * 60) if entry.get("error") else interval * 60
    return now - entry.get("tried", 0) >= wait - 5  # menu runs are not exactly a minute apart


def problem(entry, now):
    """The error to show, if any. Being offline for a short while is not shown."""
    if not entry.get("error"):
        return None
    if entry["broken"] or "updated" not in entry or now - entry["offline_since"] >= OFFLINE_AFTER:
        return entry["error"]
    return None


def refresh():
    subprocess.run(["open", "-g", "swiftbar://refreshplugin?name=upnext"], stderr=subprocess.DEVNULL)


# ---- Meetings ----

def all_meetings(conf, cache):
    """From all calendars. The same meeting in two of them shows once, with the details of both."""
    hide = [word.strip().lower() for word in conf["hide"].split(",") if word.strip()]
    found = {}
    for c in conf["calendars"]:
        for m in cache.get(key(c), {}).get("meetings", []):
            if any(word in m["title"].lower() for word in hide):
                continue
            first = found.setdefault(m["id"], m | {"calendar": c["name"], "color": c["color"]})
            for detail in ("room", "service", "link"):
                first[detail] = first[detail] or m[detail]
    return sorted(found.values(), key=lambda m: (m["start"], m["end"]))


def find(id_):
    return next(m for m in all_meetings(settings(), load(CACHE, {})) if m["id"] == id_)


def clock(t):
    return datetime.fromtimestamp(t).strftime("%H:%M")


def span(m):
    return "All day" if m["all_day"] else f"{clock(m['start'])}–{clock(m['end'])}"


# ---- Menu ----

def draw(specs):
    """Draws images with lib/draw.js and gives them as base64. Reuses the ones already drawn."""
    ICONS.mkdir(parents=True, exist_ok=True)
    version = (HERE / "lib/draw.js").stat().st_mtime
    jobs = [s | {"out": str(ICONS / (hashlib.sha256(json.dumps([s, version]).encode()).hexdigest()[:24] + ".png"))} for s in specs]
    missing = [j for j in jobs if not Path(j["out"]).exists()]
    if missing:
        subprocess.run(["osascript", "-l", "JavaScript", HERE / "lib/draw.js"], input=json.dumps(missing), text=True, check=True)
        keep = {j["out"] for j in jobs}
        for file in ICONS.iterdir():
            if str(file) not in keep and file.stat().st_mtime < time.time() - 3600:
                file.unlink(missing_ok=True)
    return [base64.b64encode(Path(j["out"]).read_bytes()).decode() for j in jobs]


def clean(text):
    # "|" starts SwiftBar's parameters.
    return CONTROL.sub(" ", text).replace("|", "¦")


def png_width(image):
    """In points: the images are drawn at 2x."""
    return int.from_bytes(base64.b64decode(image[:32])[16:20]) // 2


def cut(text, letters):
    return text if len(text) <= letters else text[:letters - 1].rstrip() + "…"


def line(text, **params):
    text = clean(text)
    if text.startswith("-"):  # would make it a submenu line
        text = "​" + text
    params = {"emojize": "false", "symbolize": "false"} | params
    return text + " | " + " ".join(f'{k}="{v}"' for k, v in params.items())


def grey_line(text, **params):
    """A small grey line with an image. Not made grey with color=: on macOS 26, SwiftBar 2.1.1
    drops the image of such a line once the mouse has been over it."""
    # refresh=true keeps a line without its own action enabled; macOS dims disabled lines.
    params = {"size": 11, "ansi": "true"} | ({} if "bash" in params else {"refresh": "true"}) | params
    return line(text, **params).replace(clean(text), f"\x1b[90m{clean(text)}\x1b[0m", 1)


def action(*args):
    return {"bash": SELF, "terminal": "false"} | {f"param{i}": a for i, a in enumerate(args, 1)}


def menu():
    now = time.time()
    conf, cache = settings(), load(CACHE, {})
    calendars = conf["calendars"]
    entries = [cache.get(key(c), {}) for c in calendars]
    if any(due(e, conf["interval"], now) for e in entries):
        # In the background, since SwiftBar waits for this run before it shows the menu.
        quiet = subprocess.DEVNULL
        subprocess.Popen([SELF, "fetch"], stdin=quiet, stdout=quiet, stderr=quiet, start_new_session=True)
    print("\n".join(menu_lines(conf, entries, all_meetings(conf, cache), now)))


def menu_lines(conf, entries, meetings, now):
    calendars = conf["calendars"]
    today = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
    day = [(today + timedelta(days=n)).timestamp() for n in range(3)]  # midnights
    timed = [m for m in meetings if not m["all_day"]]
    problems = [(c["name"], problem(e, now), e.get("updated")) for c, e in zip(calendars, entries) if problem(e, now)]
    loaded = [e["updated"] for e in entries if "updated" in e]

    top = pill(timed, now, day[1], conf, bool(problems))
    if not calendars:
        top.update(icon="clock", title="Add a calendar")
    elif not loaded and not problems:
        top.update(icon="clock", title="Loading…")

    blocks = [[max(0, (m["start"] - day[0]) / 3600), min(24, (m["end"] - day[0]) / 3600), COLORS[m["color"]]]
              for m in timed if m["start"] < day[1] and m["end"] > day[0]]
    both = ("#1D1D1F", "#FFFFFF")  # text colour on light and dark
    # SwiftBar picks the menu bar image itself, but in the menu it mixes light and dark up (swiftbar/SwiftBar#399).
    theme = both[os.environ.get("OS_APPEARANCE") == "Dark"]
    # The widest lines, as [image width, font size, text]: the strip is drawn as wide as the menu they make.
    texts = [t for m in meetings if m["end"] > now and m["start"] < day[2]
             for t in ([12, 13, cut(m["title"], 45)], [32, 11, cut(m["room"], 45)])]
    used = list(dict.fromkeys(c["color"] for c in calendars))
    images = draw([top | {"kind": "pill", "width": conf["width"], "fg": fg} for fg in both]
                  + [{"kind": "strip", "now": (now - day[0]) / 3600, "blocks": blocks, "texts": texts, "fg": theme}]
                  + [{"kind": kind} for kind in ("blank", "time", "pin", "camera", "triangle")]
                  + [{"kind": "dot", "color": COLORS[c]} for c in used])
    strip, blank, time_icon, pin, camera, triangle = images[2:8]
    dots = dict(zip(used, images[8:]))
    info = {"width": 32, "height": 14}  # on macOS 26, SwiftBar shrinks images without a size to 16 points
    heading = {"size": 12, "color": GREY}

    out = [f"| image={images[0]},{images[1]}", "---"]
    for name, error, updated in problems:
        out.append(line(f"“{name}” is not updating", image=triangle, refresh="true"))
        out.append(grey_line(cut(error[:1].upper() + error[1:], 50), image=blank))
        out.append(grey_line(f"Last updated {datetime.fromtimestamp(updated):%a %H:%M}" if updated else "Never updated", image=blank))
    if problems:
        out += [line("Fix in Settings…", **action("settings")), "---"]
    if calendars:
        out += [line("", image=strip, width=png_width(strip), height=30, refresh="true"), "---"]

    def add(m, about="", full=False):
        # refresh=true keeps the title from being greyed out, as lines without an action are.
        bold = {"font": ".AppleSystemUIFontBold", "size": 13} if full else {}
        out.append(line(cut(m["title"], 45), image=dots[m["color"]], refresh="true", **bold))
        if about:
            out.append(grey_line(about, image=time_icon, **info))
        if m["room"]:
            out.append(grey_line(cut(m["room"], 45), image=pin, **info, **action("copy", m["id"])))
        if m["link"]:
            out.append(grey_line(f"Join {m['service']} meeting", image=camera, **info, **action("join", m["id"])))
        if about and not m["room"] and not m["link"]:
            out.append(grey_line("No location", image=pin, **info))

    def section(title, rows):
        if rows:
            out.append(line(title, **heading))
            for row in rows:
                add(*row)
            out.append("---")

    current = [m for m in timed if m["start"] <= now < m["end"]]
    later = [m for m in timed if now < m["start"] < day[1]]
    section("All day", [(m,) for m in meetings if m["all_day"] and m["start"] < day[1] and m["end"] > day[0]])
    section("Now", [(m, f"{span(m)} · {short(minutes(m['end'] - now))} left", True) for m in current])
    if not current and later:
        m = later.pop(0)
        section("Next", [(m, f"{span(m)} · in {short(minutes(m['start'] - now))}", True)])
    elif not current and loaded:
        out += [line("Today", **heading), line("Done for today!", image=blank, refresh="true"), "---"]
    section("Later today", [(m, span(m)) for m in later])
    section("Tomorrow", [(m, span(m)) for m in meetings if day[1] <= m["start"] < day[2]])

    age = int((now - min(loaded)) // 60) if loaded else 0
    age = f" (updated {short(age)} ago)" if age else ""
    return out + [line("Refresh" + age, **action("fetch")), line("Settings…", **action("settings")),
                  line("Update upnext", **action("update"))]


# ---- Actions ----

def dialog(text):
    script = 'on run argv\ndisplay dialog (item 1 of argv) with title "upnext" buttons {"OK"} default button 1\nend run'
    subprocess.run(["osascript", "-e", script, text], stdout=subprocess.DEVNULL)


def join(id_):
    subprocess.run(["open", find(id_)["link"]])


def copy(id_):
    subprocess.run(["pbcopy"], input=find(id_)["room"], text=True, encoding="utf-8", env=os.environ | {"LC_CTYPE": "UTF-8"})


def check(form):
    """Turns what was typed into settings, or gives the first mistake."""
    conf = {"hide": form["hide"], "calendars": [
        c | {"name": c["name"] or f"Calendar {i}"} for i, c in enumerate(form["calendars"], 1) if c["link"]]}
    for name, label, low, high in (("interval", "Update interval", 1, 1440), ("amber", "Amber", 0, 240),
                                   ("red", "Red", 0, 240), ("width", "Maximum width", 120, 600)):
        if not re.fullmatch(r"[0-9]{1,4}", form[name]) or not low <= int(form[name]) <= high:
            return None, f"{label} must be a whole number from {low} to {high}."
        conf[name] = int(form[name])
    if conf["red"] > conf["amber"]:
        return None, "Red can't start before amber."
    return conf, ""


def settings_form():
    form, error = settings(), ""
    while True:
        out = subprocess.run(["osascript", "-l", "JavaScript", HERE / "lib/form.js"], capture_output=True, text=True,
                             input=json.dumps({"form": form, "error": error, "colors": list(COLORS)}))
        if out.returncode == 2:  # cancelled
            return
        if out.returncode:
            sys.exit(out.stderr)
        form = json.loads(out.stdout)
        conf, error = check(form)
        if not conf:
            continue
        # Reads each calendar before saving, so a wrong link is caught here.
        old = load(CACHE, {})
        cache = {key(c): update_one(c["link"], old.get(key(c), {})) for c in conf["calendars"]}
        error = next((f"“{c['name']}”: {cache[key(c)]['error']}" for c in conf["calendars"] if cache[key(c)].get("broken")), "")
        if not error:
            save(SETTINGS, conf)
            save(CACHE, cache)
            return refresh()


def update():
    path = f"{os.environ['PATH']}:{Path.home()}/.local/bin:/opt/homebrew/bin:/usr/local/bin"
    for command in (["git", "pull", "--ff-only"], ["uv", "sync", "--managed-python"]):
        out = subprocess.run(["/usr/bin/env", *command], cwd=HERE, capture_output=True, text=True, env=os.environ | {"PATH": path})
        if out.returncode:
            return dialog(f"Could not update upnext.\n\n{out.stderr.strip()}")
    refresh()
    dialog("upnext is up to date.")


COMMANDS = {"menu": menu, "fetch": fetch, "settings": settings_form, "join": join, "copy": copy, "update": update}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    COMMANDS[sys.argv[1]](*sys.argv[2:])
