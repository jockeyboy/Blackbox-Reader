# -*- coding: utf-8 -*-
"""
BlackBox Reader - log parser

Reads an X-Plane Log.txt into a ParsedLog. No window code in here, so it can
be tested on its own.
"""

import re
from collections import Counter
from dataclasses import dataclass, field

CRASH, ERROR, WARNING, INFO, DEBUG, OTHER = (
    "Crash", "Error", "Warning", "Info", "Debug", "Other")

LEVEL_CODES = {"E": ERROR, "W": WARNING, "I": INFO, "D": DEBUG}

AREA_CODES = {
    "REN": "Render Settings",
    "GFX": "Graphics", "VK": "Graphics", "TEX": "Graphics", "KTX2": "Graphics",
    "WIN": "Graphics", "WMG": "Graphics", "WMGR": "Graphics",
    "OVR": "VR", "VR": "VR",
    "SOUN": "Sound", "SND": "Sound", "FMOD": "Sound",
    "JOY": "Joystick", "HID": "Joystick",
    "ATC": "ATC", "APT": "Airports",
    "NET": "Networking", "HTTP": "Networking", "WEBSRV": "Networking",
    "MDNS": "Networking",
    "NAV": "Navigation", "NAVT": "Navigation",
    "WXR": "Weather", "ACF": "Aircraft",
    "SCN": "Scenery", "OBJ": "Scenery", "DSF": "Scenery", "TER": "Scenery",
    "PLG": "Plugins", "PLUGINS": "Plugins", "LUA": "Plugins",
    "SYS": "System", "STM": "System", "IDENT": "System", "DRM": "System",
}

# "0:00:38.904 E/SCN: text" or "0:00:38.904 I/GFX/VK: text"
CODED = re.compile(
    r"^\s*(?:(\d+:\d\d:\d\d(?:\.\d+)?)\s+)?([EWID])/([A-Za-z0-9_]+)((?:/[A-Za-z0-9_]+)*):\s?(.*)$")
TIMED = re.compile(r"^\s*(\d+:\d\d:\d\d\.\d+)\s+(.*)$")
CRASH_MARK = re.compile(
    r"--==\{\s*This application has crashed(?:\s+because of the plugin:\s*(.+?))?\s*!?\}=", re.I)
# Written when a crash report is made, sometimes with no "has crashed" line.
CRASH_ID = re.compile(r"--==\{UUID:\s*([0-9A-Fa-f-]{30,})\}==--")
SHUT_DOWN = re.compile(r"X-Plane has shut down|^Clean exit from threads")

# Lines without an X-Plane code: only trust a clear level tag, so that
# "no errors found" is not filed as an error.
ERROR_WORD = re.compile(r"\b(?:ERROR|FATAL)\b|\berror:", re.A)
WARN_TAG = re.compile(r"\b(?:WARN|WARNING)\b|\b[Ww]arning:")
DEBUG_WORD = re.compile(r"\b(?:DEBUG|DBG)\b")
INFO_WORD = re.compile(r"\bINFO\b")

LOADED = re.compile(r"^Loaded:\s*(.+?\.xpl)\b", re.I)
FAILED = re.compile(r"^Failed:\s*(.+?\.xpl)\b", re.I)
# "[WALKAROUND ERROR]: ..." is the plugin Walkaround reporting an error
TAG_LEVEL = re.compile(r"\s+(ERROR|WARNING|WARN|INFO|DEBUG)$", re.I)
TAG_LEVELS = {"ERROR": ERROR, "WARNING": WARNING, "WARN": WARNING, "INFO": INFO, "DEBUG": DEBUG}
UNNAMED = {"default", "sasl"}      # SASL plugins that have not set a name yet
PLG_NAME = re.compile(r"^Plugin\s+(.+?):\s")
BRACKET_NAME = re.compile(r"^\[([^\]]{2,60})\]")
SOURCE_NAME = re.compile(r"([A-Za-z][\w .-]{1,40}?)\[[\w.]+:\d+\]:")
NOT_PLUGINS = {"x-plane", "info", "warn", "warning", "error", "debug", "fatal"}

PACK = re.compile(r"((?:Custom|Global) Scenery)[/\\]([^/\\'\"]+)[/\\]")
MISSING = (
    re.compile(r"art asset '(.+?)' could not be found", re.I),
    re.compile(r"Failed to find resource '(.+?)'", re.I),
    re.compile(r"Unable to locate (?:\.?\w+):\s*(.+?)\s*$", re.I),
)
FRAME_ONLY = re.compile(r"^(?:MACIBM_alert:)?[\s|+\-=*_]*$")


@dataclass(slots=True)
class Line:
    number: int
    time: str
    level: str
    area: str
    text: str          # message without time and code
    raw: str           # the line exactly as it was in the log
    source: str = ""   # plugin or scenery pack


@dataclass
class Tally:
    name: str
    crashes: int = 0
    errors: int = 0
    warnings: int = 0
    lines: int = 0
    status: str = ""     # "Loaded", "Failed" or not known


@dataclass
class ParsedLog:
    path: str = ""
    lines: list = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    crashed: bool = False
    shut_down: bool = False                       # closed normally
    crash_id: str = ""
    crash_plugin: str = ""
    crash_index: int = -1
    plugins: list = field(default_factory=list)   # Tally, worst first
    scenery: list = field(default_factory=list)   # Tally, worst first
    missing: list = field(default_factory=list)   # (file, pack, times)
    troubles: list = field(default_factory=list)  # Tally by plugin, pack or area
    system: dict = field(default_factory=dict)
    duration: str = ""
    text: str = field(default="", repr=False)     # the whole log, for share-safe copies


def plugin_from_path(path: str) -> str:
    """'.../plugins/xjet/64/win.xpl' -> 'xjet'"""
    parts = [p for p in re.split(r"[/\\]", path) if p]
    lower = [p.lower() for p in parts]
    if "plugins" in lower:
        i = len(lower) - 1 - lower[::-1].index("plugins")
        parts = parts[i + 1:]
    name = parts[0] if parts else path
    return clean_name(name)


def clean_name(name: str) -> str:
    name = re.sub(r"\.xpl$", "", name.strip(), flags=re.I)
    return re.sub(r"\s*\([^)]*\)$", "", name).strip()


def _gb(number, unit=1):
    return f"{int(number) * unit / 1024 ** 3:.1f} GB"


def _windows(m):
    build = int(m.group(2))
    name = f"Windows {m.group(1).removesuffix('.0')}"
    if m.group(1) == "10.0" and build >= 22000:
        name = "Windows 11"
    return f"{name} (build {build})"


SYSTEM = (
    ("X-Plane version", re.compile(r"Log\.txt for X-Plane (\S+)"), lambda m: m.group(1)),
    ("Operating system", re.compile(r"^Windows ([\d.]+) \(build (\d+)"), _windows),
    ("Operating system", re.compile(r"PRETTY_NAME:?\s*=?\s*\"(.+?)\""), lambda m: m.group(1)),
    ("Operating system", re.compile(r"^(?:Mac ?OS(?: X)?|macOS):?\s+(?:Version )?(\d.*)$", re.I),
     lambda m: "macOS " + m.group(1)),
    ("Processor", re.compile(r"^CPU type:[\s:]*(.+?)(?:\s+-\s+Speed.*)?$"), lambda m: m.group(1)),
    ("Memory", re.compile(r"^Physical Memory \(total for computer\):\s*(\d+)"), lambda m: _gb(m.group(1))),
    ("Memory", re.compile(r"^MemTotal:\s*(\d+) kB"), lambda m: _gb(m.group(1), 1024)),
    ("Memory", re.compile(r"RAM \(MB\):\s*(\d+)"), lambda m: _gb(m.group(1), 1024 ** 2)),
    ("Graphics card", re.compile(r"(?:Vulkan|Metal) Device\s*:\s*(.+?)(?:\s*\([0-9a-f]*\))?\s*$"), lambda m: m.group(1)),
    ("Graphics driver", re.compile(r"(?:Vulkan|Metal) Driver\s*:\s*(\S+)"), lambda m: m.group(1)),
    ("Graphics memory", re.compile(r"Device memory\s*:\s*(\d{8,})"), lambda m: _gb(m.group(1))),
    ("X-Plane folder", re.compile(r"^X-System folder:\s*'(.+?)'"), lambda m: m.group(1)),
)


def _short_time(t):
    h, m, s = t.split(":")
    s = int(float(s))
    return f"{int(h)} h {int(m)} min" if int(h) else f"{int(m)} min {s} s"


def parse_text(text: str, path: str = "") -> ParsedLog:
    log = ParsedLog(path=path, text=text)
    loaded = {}          # lower-case name -> name as X-Plane wrote it
    tallies = {"plugin": {}, "scenery": {}}
    missing = {}         # file -> [pack, times]
    last_pack, last_pack_time = "", None
    failed = set()
    unnamed = []         # lines from a plugin that has not said its name yet

    def tally(kind, name):
        return tallies[kind].setdefault(name.lower(), Tally(name))

    for number, raw in enumerate(text.split("\n"), 1):
        stripped = raw.strip()
        if not stripped:
            continue

        crash = CRASH_MARK.search(stripped)
        crash_id = CRASH_ID.search(stripped)
        if crash_id:
            log.crash_id = crash_id.group(1)
            if not log.crashed:          # the log was cut off by the crash
                crash = crash_id
        if SHUT_DOWN.search(stripped):
            log.shut_down = True
        coded = None if crash else CODED.match(raw)
        time, level, area, msg, coded_area = "", OTHER, "Other", stripped, False

        if crash:
            timed = TIMED.match(raw)
            if timed:
                time = timed.group(1)
            level = CRASH
        elif coded:
            time = coded.group(1) or ""
            level = LEVEL_CODES[coded.group(2)]
            area = AREA_CODES.get(coded.group(3).upper(), "Other")
            coded_area = area != "Other"
            msg = coded.group(5).strip()
            if FRAME_ONLY.match(msg):
                level = OTHER       # the box X-Plane draws round an alert
        else:
            timed = TIMED.match(raw)
            if timed:
                time, msg = timed.group(1), timed.group(2).strip()
            if ERROR_WORD.search(msg):
                level = ERROR
            elif WARN_TAG.search(msg):
                level = WARNING
            elif DEBUG_WORD.search(msg):
                level = DEBUG
            elif INFO_WORD.search(msg):
                level = INFO

        # ---- which plugin wrote it? ------------------------------------
        plugin = ""
        if crash:
            plugin = "" if crash is crash_id else (crash.group(1) or "").strip()
            log.crashed, log.crash_plugin = True, plugin
            log.crash_index = len(log.lines)
        elif coded:
            if area == "Plugins":
                m = PLG_NAME.match(msg)
                if m:
                    name = m.group(1)
                    plugin = plugin_from_path(name)
        else:
            m = LOADED.match(msg) or FAILED.match(msg)
            if m:
                plugin = plugin_from_path(m.group(1))
                loaded[plugin.lower()] = plugin
                level = INFO
                if m.re is FAILED:
                    failed.add(plugin.lower())
                    level = ERROR
                for x in unnamed:
                    x.source = plugin
                unnamed = []
            else:
                m = BRACKET_NAME.match(msg) or SOURCE_NAME.search(msg)
                if m:
                    name = m.group(1)
                    tag = TAG_LEVEL.search(name)
                    if tag:
                        level = TAG_LEVELS[tag.group(1).upper()]
                        name = name[:tag.start()]
                    name = re.sub(r"\s+-?\s*v?\d[\w.\-]*$", "", name).strip()
                    name = re.sub(r"^[\d:.,\- ]+", "", name)
                    if (name.lower() not in NOT_PLUGINS
                            and re.search(r"[A-Za-z]{2}", name)):
                        plugin = plugin_from_path(name)
                else:
                    head = clean_name(msg.split(":", 1)[0])
                    if head.lower() not in loaded:      # "Zibomod plugin: ..."
                        head = re.sub(r"\s+plugin$", "", head, flags=re.I)
                    if head.lower() in loaded:
                        plugin = loaded[head.lower()]

        if plugin:
            plugin = loaded.get(plugin.lower(), plugin)
            area = area if coded_area else "Plugins"

        # ---- which scenery pack? ---------------------------------------
        pack = ""
        if not plugin:
            m = PACK.search(msg)
            if m:
                pack = m.group(2).strip()
                last_pack, last_pack_time = pack, time
                if not coded_area:
                    area = "Scenery"

            for rx in MISSING:
                m = rx.search(msg)
                if m:
                    name = m.group(1).replace("\\", "/")
                    if not pack and last_pack_time == time:
                        pack = last_pack
                    entry = missing.setdefault(name, ["", 0])
                    entry[0] = entry[0] or pack
                    entry[1] += 1
                    if not coded_area:
                        area = "Scenery"
                    break

        if area == "Other" and not coded and "deprecated" in msg.lower():
            area = "Deprecated"

        # ---- system details --------------------------------------------
        if len(log.system) < 8:
            for key, rx, value in SYSTEM:
                if key not in log.system:
                    m = rx.search(msg)
                    if m:
                        log.system[key] = value(m)

        line = Line(number, time, level, area, msg, raw.rstrip(), plugin or pack)
        if plugin.lower() in UNNAMED:
            unnamed.append(line)
        log.lines.append(line)
        if time:
            log.duration = time

    # A plugin can write lines before X-Plane says it is loaded, and in another
    # case, so names are settled and counted once everything has been read.
    troubles = {}
    for x in log.lines:
        log.counts[x.level] += 1
        is_plugin = x.area == "Plugins"
        if x.source and is_plugin:
            x.source = loaded.get(x.source.lower(), x.source)
        bad = x.level in (ERROR, CRASH)
        targets = []
        if x.source:
            targets.append(tally("plugin" if is_plugin else "scenery", x.source))
        if bad and (x.source or x.level == ERROR):
            name = x.source or x.area
            targets.append(troubles.setdefault(name.lower(), Tally(name)))
        for t in targets:
            t.lines += 1
            t.crashes += x.level == CRASH
            t.errors += x.level == ERROR
            t.warnings += x.level == WARNING

    for key, name in loaded.items():
        tally("plugin", name).status = "Failed" if key in failed else "Loaded"

    def worst(t):
        return (-t.crashes, -t.errors, -t.warnings, t.name.lower())

    log.plugins = sorted(tallies["plugin"].values(), key=worst)
    log.scenery = sorted(tallies["scenery"].values(), key=worst)
    log.troubles = sorted(troubles.values(), key=worst)
    log.missing = sorted(((f, p, n) for f, (p, n) in missing.items()),
                         key=lambda x: (x[1].lower(), x[0].lower()))
    log.duration = _short_time(log.duration) if log.duration else ""
    return log


def parse_file(path: str) -> ParsedLog:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return parse_text(f.read(), path)


def verdict(log: ParsedLog):
    """(headline, explanation) for how the session ended."""
    if log.crashed:
        if log.crash_plugin:
            return "X-Plane crashed", f"X-Plane named the plugin {log.crash_plugin} in its crash line."
        return "X-Plane crashed", (
            "X-Plane did not name a plugin, so the cause could be one of several things.")
    if log.shut_down:
        return "X-Plane closed normally", "The log ends with a normal shutdown."
    return "No crash or shutdown recorded", (
        "The log stops without either. X-Plane may still be running, or it froze or was closed by force.")


def summary_text(log: ParsedLog, extra=()) -> str:
    """Plain text summary, ready to paste into a forum post."""
    out = ["BlackBox Reader summary", ""]
    out.append(". ".join(verdict(log)))
    if log.crash_id:
        out.append(f"Crash report ID: {log.crash_id}")
    out.append(f"Errors: {log.counts[ERROR]}   Warnings: {log.counts[WARNING]}   "
               f"Missing scenery files: {len(log.missing)}")
    if log.system:
        out += ["", "System"]
        out += [f"  {k}: {v}" for k, v in log.system.items() if k != "X-Plane folder"]
    worst = log.troubles
    if worst:
        out += ["", "Most errors"]
        out += [f"  {t.name}: {t.errors} error{'' if t.errors == 1 else 's'}" + (", named in the crash" if t.crashes else "")
                for t in worst[:10]]
    out += extra
    if log.missing:
        out += ["", "Missing scenery files"]
        out += [f"  {f}" + (f"  (needed by {p})" if p else "") for f, p, _ in log.missing]
    if log.crashed:
        start = max(0, log.crash_index - 15)
        out += ["", "Last lines before the crash"]
        out += ["  " + x.raw for x in log.lines[start:log.crash_index + 1]]
    return "\n".join(out) + "\n"
