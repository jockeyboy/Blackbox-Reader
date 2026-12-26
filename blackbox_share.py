# -*- coding: utf-8 -*-
"""
BlackBox Reader - share-safe text

Hides personal details in a log before it is posted: user, computer and drive
names, folder paths, network addresses, email addresses, account IDs and keys.
"""

import ipaddress
import re
from collections import Counter

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
MAC = re.compile(r"(?<![\w:-])[0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5}(?![\w:-])")
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]*\d)")
IPV6 = re.compile(r"(?<![\w:.])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![\w:])")
SECRET = re.compile(
    r"\b((?:access[ _-]?|auth[ _-]?|refresh[ _-]?|bearer[ _-]?)?token|pass(?:word|wd)|api[ _-]?key|secret|"
    r"licen[sc]e[ _-]?key|serial(?:[ _-]?(?:number|no))?|activation[ _-]?(?:key|code)|logon[ _-]?code)"
    r"(\"?\s*[=:]\s*\"?)([^\s\"',;]+)", re.I)
ACCOUNT = re.compile(
    r"\b((?:simbrief|navigraph|hoppie|vatsim|ivao|pilotedge|pilot|user|account|login)[ _-]*"
    r"(?:id|cid|name|user ?name|code)|username|cid)(\"?\s*[=:]\s*\"?)([^\s\"',;]+)", re.I)
UUID = re.compile(r"(?<![\w-])[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}(?![\w-])")
USB_PATH = re.compile(r"(#\w+&)[0-9A-Fa-f]{5,}(&)")
HOST = re.compile(r"X-Plane on (\S.*?) \(_|(?:computer|host) ?name\s*[=:]\s*(\S+)", re.I)
USER_DIR = re.compile(r"(?:[A-Za-z]:[\\/]+Users|/home|/Users|/run/media|/media)[\\/]+([^\\/:*?\"<>|\r\n]+)[\\/]", re.I)
XPLANE = re.compile(r"X-System folder:\s*'(.+?)'(?=,|\s*$)", re.M)
PART = r"[^\\/:*?\"<>|\r\n]+"
FOLDER = re.compile(
    rf"(?:(?<![A-Za-z])[A-Za-z]:[\\/]+|(?<!\\)\\\\(?![?.]\\)[^\\/\s]+[\\/]+|(?<![\w.>/\\])/(?:home|Users|Volumes|mnt|media|run|opt|private|var|tmp)/)"
    rf"(?:{PART}[\\/]+)*")
KEEP = re.compile(r"(?:Custom Scenery|Aircraft|Resources)[\\/].*$")
COMMON_USERS = {"public", "default", "user", "shared", "admin", "root", "all users"}


def _path_pattern(path):
    parts = [re.escape(p) for p in re.split(r"[\\/]+", path.rstrip("\\/"))]
    return re.compile(r"[\\/]+".join(parts) + r"(?=[\\/]|['\"\s]|$)", re.I | re.M)


def make_safe_like(log_text, text):
    """Hide details in text taken from a log, using names found in the whole log."""
    return make_safe(text, log_text)[0]


def make_safe(text, whole=None):
    """Return (safe text, Counter of what was hidden)."""
    whole = text if whole is None else whole
    hidden = Counter()

    def put(kind, mark):
        def f(_):
            hidden[kind] += 1
            return mark
        return f

    names = {n.strip() for n in USER_DIR.findall(whole)}
    hosts = {(a or b).strip() for a, b in HOST.findall(whole)}

    for folder in dict.fromkeys(XPLANE.findall(whole)):
        if len(folder.strip("\\/")) > 2:
            text = _path_pattern(folder).sub(put("folder paths", "<X-Plane>"), text)

    def folder(m):
        hidden["folder paths"] += 1
        keep = KEEP.search(m.group(0))
        return "<folder>/" + (keep.group(0) if keep else "")
    text = FOLDER.sub(folder, text)

    def value(m):
        hidden["account IDs and private values"] += 1
        return m.group(1) + m.group(2) + "<hidden>"
    text = SECRET.sub(value, text)
    text = ACCOUNT.sub(value, text)
    text = EMAIL.sub(put("email addresses", "<email>"), text)
    text = MAC.sub(put("network addresses", "<network address>"), text)

    def address(m):
        try:
            ip = ipaddress.ip_address(m.group(0))
        except ValueError:
            return m.group(0)            # a time or a version number
        if ip.is_loopback or ip.is_unspecified:
            return m.group(0)
        hidden["network addresses"] += 1
        return "<network address>"
    text = IPV6.sub(address, IPV4.sub(address, text))

    def ident(m):
        # the crash report ID stays: X-Plane support needs it
        if text[max(0, m.start() - 8):m.start()].endswith("{UUID: "):
            return m.group(0)
        hidden["device IDs"] += 1
        return "<id>"
    text = UUID.sub(ident, text)

    def usb(m):
        hidden["device IDs"] += 1
        return m.group(1) + "<id>" + m.group(2)
    text = USB_PATH.sub(usb, text)

    for kind, mark, words in (("computer names", "<computer>", hosts), ("user names", "<user>", names)):
        for w in sorted(words, key=len, reverse=True):
            if len(w) > 2 and w.lower() not in COMMON_USERS:
                text = re.sub(rf"(?<!\w){re.escape(w)}(?!\w)", put(kind, mark), text, flags=re.I)
    return text, hidden
