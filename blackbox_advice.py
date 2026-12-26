# -*- coding: utf-8 -*-
"""
BlackBox Reader - plain-English fixes, crash suspects and the summary report

Works only from the built-in list below. Nothing is sent anywhere. To teach the
app a new error, add a Rule to RULES.
"""

import re
from collections import Counter
from dataclasses import dataclass, field

import blackbox_parser as bp

FIX, CHECK, IGNORE = "Fix this", "Worth checking", "Safe to ignore"
ORDER = {FIX: 0, CHECK: 1, IGNORE: 2}


@dataclass
class Finding:
    title: str
    severity: str
    meaning: str
    steps: tuple = ()
    lines: list = field(default_factory=list)     # positions in log.lines


@dataclass
class Rule:
    pattern: str          # looked for in the message, any case
    severity: str
    title: str            # {who} = the plugin that wrote the line, or the
                          # part of the pattern named "dev"
    meaning: str
    steps: tuple = ()
    areas: tuple = ()     # only in these areas, when given
    not_areas: tuple = ()


RULES = [
    # ---- graphics -------------------------------------------------------
    Rule(r"VK_ERROR_DEVICE_LOST|\bdevice (?:was )?(?:lost|loss)\b|encountered a GPU crash", FIX,
         "The graphics card stopped responding",
         "X-Plane lost contact with the graphics card, which is a crash on the card itself. "
         "It is not caused by running out of video memory.",
         ("Update the graphics driver.",
          "Remove any overclock or overvolt, on the processor and memory as well as the graphics card.",
          "Fly once without overlays and tools that hook into X-Plane, such as ReShade or performance monitors.")),
    Rule(r"VK_ERROR_OUT_OF_(?:DEVICE|HOST)_MEMORY|out of (?:video |device )?memory|std::bad_alloc", FIX,
         "X-Plane ran out of memory",
         "The computer or the graphics card had no memory left for something X-Plane needed.",
         ("Lower Texture Quality in the graphics settings.",
          "Close other large programs before flying.",
          "Try again without the heaviest scenery packs."), not_areas=("Networking",)),
    # ---- plugins that will not start ------------------------------------
    Rule(r"Error Code = 126\b", CHECK, "A plugin is missing a Windows component",
         "Windows could not find a file that the plugin depends on. This is often the Microsoft "
         "Visual C++ Redistributable.",
         ("Install the Visual C++ Redistributable version named by the plugin's maker.",
          "Reinstall the plugin.")),
    Rule(r"Error Code = 193\b|not a valid Win32 application", CHECK,
         "A plugin file is the wrong type or damaged",
         "Windows refused to open the file. It may be a 32-bit version, which X-Plane 12 cannot use. "
         "If the same plugin loads from its 64 folder, this does no harm.",
         ("Check that the plugin appears as Loaded on the Plugins page.",
          "If it does not, reinstall a 64-bit version.")),
    Rule(r"have '?x86_64'?,? need '?arm64", FIX, "A plugin is not made for Apple Silicon",
         "The plugin only has an Intel version, and X-Plane is running as an Apple Silicon app.",
         ("Look for an updated version of the plugin.",
          "Or set X-Plane to open using Rosetta, in Finder's Get Info window.")),
    # ---- plugins that did start -----------------------------------------
    Rule(r"Sim is not yet started - ", IGNORE, "{who} asked for flight data too early",
         "The plugin wanted the position or time before a flight had loaded, and X-Plane said no. "
         "This happens while X-Plane is starting.",
         ("Nothing to do if the plugin works. If it does not, look for an update.",)),
    Rule(r"dataref \S+ is used but not defined", IGNORE, "A script looks for data that is not there",
         "An aircraft or plugin script refers to a value that nothing provides, often because it "
         "supports an optional add-on you do not have.",
         ("Nothing to do unless a feature of that aircraft is not working.",)),
    Rule(r"CSLModels\.cpp.*Different aircraft type", IGNORE, "Traffic models have mismatched labels",
         "Some aircraft models used to draw other traffic are labelled with a different type. "
         "Some traffic may show the wrong aircraft."),
    # ---- controls (uncalibrated axes are handled in joystick_findings) --
    Rule(r"CALIBRATION OVERRIDE", IGNORE, "A calibration check is switched off",
         "You told X-Plane to treat this axis as calibrated, and it is doing so."),
    Rule(r"LARGE NULL ZONE DETECTED: (?P<dev>.+?) \(", CHECK, "{who} has a large dead zone",
         "Part of the control's travel does nothing, so it may feel slow to respond around the middle.",
         ("Open Settings, then Joystick, and calibrate the device.",
          "Lower the null zone for that axis if it is still large.")),
    Rule(r"Rejecting button for (?P<dev>.+?) - VID.* out of slots", IGNORE, "{who} has more buttons than X-Plane can use",
         "X-Plane ran out of room for this device's buttons, so some of them will not work in X-Plane.",
         ("Nothing to do if you do not fly with this device.",
          "If you do need those buttons, unplug other controllers you do not use and restart X-Plane.")),
    # ---- airports and scenery -------------------------------------------
    Rule(r"has lost some controllers due to bad frequencies", IGNORE,
         "Some airports have wrong radio frequencies",
         "The airport data lists frequencies outside the aviation band, so X-Plane leaves those "
         "controllers out. Only air traffic control at those airports is affected.",
         ("Nothing to do. If the airport comes from an add-on, its maker can correct it.",)),
    Rule(r"Unknown key '.+?' for '", IGNORE, "Airport data has a setting X-Plane does not know",
         "X-Plane skips the setting and loads the airport anyway."),
    Rule(r"auto-gen annotation not inside a tile", IGNORE, "A small scenery drawing note",
         "A detail in a scenery file is out of place. X-Plane skips it."),
    # ---- sound and network ----------------------------------------------
    Rule(r"Couldn't find an output device", CHECK, "The chosen sound device is not connected",
         "X-Plane was set to use a speaker or headset that it could not find this time.",
         ("Connect the device before starting X-Plane.",
          "Or open Settings, then Sound, and choose another output."), areas=("Sound",)),
    Rule(r"Download failed|couldn't create a context|Out of memory \(for URL", CHECK,
         "X-Plane could not download something",
         "An online request failed. Flying offline still works, but live weather and updates may not.",
         ("Check the internet connection.",
          "Check that a firewall or security program is not blocking X-Plane."), areas=("Networking",)),
]
_COMPILED = [(r, re.compile(r.pattern, re.I)) for r in RULES]
_ANY = re.compile("|".join(f"(?:{r.pattern})" for r in RULES).replace("?P<dev>", "?:"), re.I)

AXIS = re.compile(r"UNCALIBRATED AXIS DETECTED: (.+?) \(VID:\w+PID:\w+\) Axis #\d+, assigned to joy_use_(\w+)")
AXIS_NAMES = {"ptch": "pitch", "roll": "roll", "hdng": "yaw", "thro": "throttle", "prop": "propeller",
              "mixt": "mixture", "lbrk": "left brake", "rbrk": "right brake", "sbrk": "speedbrakes",
              "tiller": "tiller", "flap": "flaps"}
CLOSING = re.compile(r"to state_ShuttingDown|X-Plane has shut down")
SCRIPT_ERROR = re.compile(r"\[STACK\]|stack traceback", re.I)


def _axis_name(code):
    base = code.rstrip("0123456789")
    return AXIS_NAMES.get(base, base) + (f" {code[len(base):]}" if code != base else "")


def _join(words):
    words = list(words)
    return words[0] if len(words) < 2 else ", ".join(words[:-1]) + " and " + words[-1]


def analyse(log):
    """Return (findings, unknown): unknown holds the errors no rule recognises."""
    found, unknown = {}, []
    axes, unused = {}, {}          # device -> {control: None}, device -> lines
    axis_lines = {}
    failed = {t.name for t in log.plugins if t.status == "Failed"}
    closing = False

    def add(key, i, *args):
        if key not in found:
            found[key] = Finding(*args)
        found[key].lines.append(i)

    for i, x in enumerate(log.lines):
        if CLOSING.search(x.text):
            closing = True

        if x.source in failed and x.area == "Plugins" and x.level == bp.ERROR:
            add(("failed", x.source), i, f"{x.source} failed to load", FIX,
                "X-Plane tried to start this plugin and it did not start, so nothing it does will work.",
                ("Update or reinstall the plugin.",
                 "If you do not use it, move its folder out of Resources/plugins."))
            if "configuration" in x.text.lower():
                found[("failed", x.source)].meaning += (
                    " It reports a missing or invalid configuration file, which points to an "
                    "incomplete installation.")
            continue

        m = AXIS.search(x.text)
        if m:
            device, use = m.groups()
            if use == "none":
                unused.setdefault(device, []).append(i)
            else:
                axes.setdefault(device, {})[_axis_name(use)] = None
                axis_lines.setdefault(device, []).append(i)
            continue

        if _ANY.search(x.text):
            for rule, rx in _COMPILED:
                m = rx.search(x.text)
                if (not m or (rule.areas and x.area not in rule.areas)
                        or x.area in rule.not_areas):
                    continue
                who = m.groupdict().get("dev") or x.source or "A plugin"
                add((rule.pattern, who if "{who}" in rule.title else ""), i,
                    rule.title.format(who=who), rule.severity, rule.meaning, rule.steps)
                break
            else:
                if x.level == bp.ERROR:
                    unknown.append(i)
            continue

        if x.level == bp.ERROR:
            if x.source and SCRIPT_ERROR.search(x.text):
                if closing:
                    add(("closing", x.source), i, f"{x.source} had a script error while closing", IGNORE,
                        "It happened after X-Plane had started to shut down, so it did not affect the flight.",
                        ("Nothing to do. An update to the plugin may stop it.",))
                else:
                    add(("script", x.source), i, f"{x.source} had a script error", CHECK,
                        "Part of the plugin's own code failed while X-Plane was running.",
                        ("Look for an update to the plugin.",
                         "If a feature is not working, send these lines to the plugin's maker."))
            elif not any(rx.search(x.text) for rx in bp.MISSING):
                unknown.append(i)

    for device, uses in axes.items():
        found[("axis", device)] = Finding(
            f"{device} is not calibrated", FIX,
            f"X-Plane has this device set to control {_join(sorted(uses))}, but its calibration does not match "
            "what the device sends. The aircraft may not respond properly, or may move on its own.",
            ("If you fly with it, open Settings, then Joystick, choose the device and calibrate it.",
             "If it is not a flight control, set its axes to None there."), axis_lines[device])
    if unused:
        found["unused"] = Finding(
            "Unused controls are not calibrated", IGNORE,
            f"This covers {_join(unused)}. None of these axes is assigned to anything, so they do nothing.",
            ("Nothing to do.",), sorted(i for v in unused.values() for i in v))

    if log.missing:
        folders = Counter(f.split("/")[0] for f, _, _ in log.missing if "/" in f)
        packs = {p for _, p, _ in log.missing if p}
        meaning = ("Scenery asked for objects or textures that X-Plane could not find, so parts of it may be "
                   "missing and some packs may not load.")
        if folders:
            meaning += f" The missing files belong in {_join(n for n, _ in folders.most_common(4))}."
        steps = ["If that name is a scenery library, install or update the library in Custom Scenery."]
        steps.append(f"Otherwise reinstall {_join(sorted(packs)[:3])}." if packs
                     else "Otherwise reinstall the scenery pack that needs the files.")
        found["missing"] = Finding(
            f"{len(log.missing)} scenery file{'' if len(log.missing) == 1 else 's'} missing", FIX, meaning,
            tuple(steps), [i for i, x in enumerate(log.lines)
                           if any(rx.search(x.text) for rx in bp.MISSING)])
        extra = re.compile(r"problem loading the scenery package|scenery may not look correct|\.dsf:\s*$"
                           r"|^(?:MACIBM_alert:|\|)?\s*(?:Custom|Global) Scenery/[^/]+/\s*$", re.I)
        related = [i for i in unknown if extra.search(log.lines[i].text)]
        found["missing"].lines = sorted(found["missing"].lines + related)
        unknown = [i for i in unknown if i not in set(related)]

    findings = sorted(found.values(), key=lambda f: (ORDER[f.severity], -len(f.lines)))
    return findings, unknown


# ============================================================
# Crash suspects
# ============================================================
STRONG, SOME, WEAK = "Strong clue", "Some clue", "Weak clue"
STRENGTH = {STRONG: 0, SOME: 1, WEAK: 2}
NETWORK_OUTPUT = re.compile(r"MULTI-THREAD SEND|SEND label=")
ROUTINE = re.compile(r"Getting certificate from disk")
CLUES_NOTE = ("These are clues, not proof. To test one, switch it off or move it out of X-Plane, "
              "then repeat the same flight.")


@dataclass
class Suspect:
    name: str
    strength: str
    reasons: list = field(default_factory=list)
    lines: list = field(default_factory=list)


def _seconds(t):
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def suspects(log, findings):
    """Return (suspects, note) for a log that ended in a crash."""
    if not log.crashed:
        return [], ""
    out = {}

    def clue(name, strength, reason, lines):
        s = out.setdefault(name.lower(), Suspect(name, strength))
        if STRENGTH[strength] < STRENGTH[s.strength]:
            s.strength = strength
        s.reasons.append(reason)
        s.lines = sorted(set(s.lines) | set(lines))

    end = log.crash_index
    if log.crash_plugin:
        clue(log.crash_plugin, STRONG, "X-Plane named this plugin in its crash line.", [end])

    harmless = {i for f in findings if f.severity == IGNORE for i in f.lines}
    failed = {t.name for t in log.plugins if t.status == "Failed"}
    for f in findings:
        if f.title in ("The graphics card stopped responding", "X-Plane ran out of memory"):
            near = [i for i in f.lines if i >= end - 150]
            clue("Graphics card or driver" if "card" in f.title else "Memory", STRONG if near else SOME,
                 f.title + (" shortly before the end." if near else " earlier in the session."), f.lines)

    late, early = {}, {}
    for i, x in enumerate(log.lines[:end]):
        if x.level == bp.ERROR and x.source and i not in harmless and x.source not in failed:
            (late if i >= end - 150 else early).setdefault(x.source, []).append(i)
    for name, idx in late.items():
        clue(name, SOME, f"It logged {len(idx)} error{'' if len(idx) == 1 else 's'} near the end.", idx)
    for name, idx in early.items():
        clue(name, WEAK, f"It logged {len(idx)} error{'' if len(idx) == 1 else 's'} earlier in the session.", idx)
    for f in findings:
        if f.title.endswith(" failed to load"):
            clue(f.title[:-len(" failed to load")], WEAK,
                 "It failed to load, so it was probably not running at the crash.", f.lines)

    # who was writing when the log stopped?
    cut_off = not log.crash_plugin and not bp.CRASH_MARK.search(log.lines[end].text)
    recent = {}
    for i in range(max(0, end - 15), end):
        x = log.lines[i]
        if x.source and x.area == "Plugins" and x.source not in failed:
            recent.setdefault(x.source, []).append(i)
    for name, idx in recent.items():
        clue(name, WEAK, "It was active in the last 15 lines.", idx)
    if NETWORK_OUTPUT.search(log.lines[end].text):
        clue("X-Plane's network data output", SOME if cut_off else WEAK,
             "The log was cut off in the middle of one of its lines. It sends flight data to another "
             "device or app on your network.",
             [i for i in range(max(0, end - 15), end + 1) if NETWORK_OUTPUT.search(log.lines[i].text)])

    notes = []
    last = next((x.time for x in reversed(log.lines[:end]) if x.time), "")
    busy = next((x.time for x in reversed(log.lines[:end]) if x.time and not ROUTINE.search(x.text)), "")
    if last and busy and _seconds(last) - _seconds(busy) > 600:
        gap = int(_seconds(last) - _seconds(busy)) // 60
        gap = f"{gap // 60} h {gap % 60} min" if gap >= 60 else f"{gap} min"
        notes.append(f"Only routine entries were written in the last {gap}, so this log says little "
                     "about what happened at the end.")
    ranked = sorted(out.values(), key=lambda s: (STRENGTH[s.strength], -len(s.reasons), -len(s.lines)))[:5]
    if not ranked:
        notes.insert(0, "Nothing in this log points to a suspect.")
    elif all(s.strength == WEAK for s in ranked):
        notes.insert(0, "Only weak clues were found.")
    return ranked, " ".join(notes)


# ============================================================
# Report
# ============================================================
def report_text(log, findings, unknown, ranked, note):
    """The plain text summary, with suspects and fixes added."""
    extra = []
    if log.crashed:
        extra += ["", "Crash suspects (clues, not proof)"]
        extra += [f"  {s.name} [{s.strength}]: {' '.join(s.reasons)}" for s in ranked]
        if note:
            extra.append(f"  {note}")
    listed = [f for f in findings if f.severity != IGNORE]
    if listed:
        extra += ["", "To fix or check"]
        extra += [f"  {f.title} [{f.severity}]" for f in listed]
    if unknown:
        extra += ["", f"Errors not recognised: {len(unknown)}"]
        extra += [f"  {t}" for t in dict.fromkeys(log.lines[i].raw.strip() for i in unknown[:10])]
    return bp.summary_text(log, extra)
