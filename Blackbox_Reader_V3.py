# -*- coding: utf-8 -*-
"""
BlackBox Reader V3 - X-Plane Log Viewer
Created by Lee Waterall

The window. The rest of the work happens in:
  blackbox_parser.py   reads the log
  blackbox_advice.py   plain-English fixes and crash suspects
  blackbox_share.py    hides personal details for share-safe copies
"""

import os
import re
import sys

from PyQt6.QtCore import (
    QAbstractTableModel, QItemSelectionModel, QModelIndex, QSettings, Qt, QTimer, QUrl)
from PyQt6.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon, QKeySequence, QPixmap, QShortcut, QTextOption
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox,
    QProgressBar, QPushButton, QScrollArea, QSplashScreen, QStackedWidget, QTableView,
    QTextEdit, QVBoxLayout, QWidget)

import blackbox_advice as advice
import blackbox_parser as bp
import blackbox_share as share

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
except ImportError:             # no sound support: the app still works
    QAudioOutput = QMediaPlayer = None

VERSION = "3.2"
SUPPORT_URL = "https://ko-fi.com/jockeyboy"
BASE_PATH = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def resource_path(filename):
    return os.path.join(BASE_PATH, filename)


# ============================================================
# Themes
# ============================================================
THEMES = {
    "dark": dict(bg="#17181b", panel="#202226", raised="#2a2d32", line="#33363c", faint="#6b6e75",
                 text="#f5eee7", muted="#a3a5ab", accent="#ee7429", on_accent="#1a1009",
                 pick="#3a2c23", crash="#ff7b72", error="#ff7b72", warning="#e9bd55",
                 info="#8db8e8", debug="#a3a5ab"),
    "light": dict(bg="#f3f1ee", panel="#ffffff", raised="#eceae6", line="#d9d6d0", faint="#9b9a96",
                  text="#222427", muted="#62656b", accent="#ee7429", on_accent="#1a1009",
                  pick="#fbe3d3", crash="#bd2c22", error="#bd2c22", warning="#875a00",
                  info="#23609c", debug="#62656b"),
}


def stylesheet(t, size):
    def s(px):
        return f"{max(8, round(px * size / 14))}px"
    return f"""
    * {{ color:{t['text']}; font-family:"Inter","Segoe UI","Helvetica Neue",sans-serif; font-size:{s(14)}; }}
    QWidget#root, QWidget#page, QStackedWidget {{ background:{t['bg']}; }}
    QScrollArea {{ background:{t['bg']}; border:0; }}
    QFrame#card {{ background:{t['panel']}; border:1px solid {t['line']}; border-radius:12px; }}
    QFrame#side {{ background:{t['panel']}; border:0; border-right:1px solid {t['line']}; }}
    QLabel {{ background:transparent; border:0; }}
    QLabel[role="title"] {{ font-size:{s(22)}; font-weight:600; }}
    QLabel[role="name"], QLabel[role="heading"] {{ font-size:{s(16)}; font-weight:600; }}
    QLabel[role="muted"] {{ font-size:{s(13)}; color:{t['muted']}; }}
    QLabel[role="small"] {{ font-size:{s(12)}; color:{t['muted']}; }}
    QLabel[role="time"] {{ font-size:{s(12)}; color:{t['muted']}; font-family:"JetBrains Mono","Consolas",monospace; }}
    QLabel[role="number"] {{ font-size:{s(30)}; font-weight:600; }}
    QLabel[role="number-error"] {{ font-size:{s(30)}; font-weight:600; color:{t['error']}; }}
    QLabel[role="number-warning"] {{ font-size:{s(30)}; font-weight:600; color:{t['warning']}; }}
    QLabel[role="verdict"] {{ font-size:{s(24)}; font-weight:600; }}
    QLabel[role="verdict-crash"] {{ font-size:{s(24)}; font-weight:600; color:{t['crash']}; }}
    QLabel[role="badge-bad"] {{ font-size:{s(13)}; font-weight:600; color:{t['error']}; }}
    QLabel[role="badge-mid"] {{ font-size:{s(13)}; font-weight:600; color:{t['warning']}; }}
    QLabel[role="badge-low"] {{ font-size:{s(13)}; font-weight:600; color:{t['muted']}; }}
    QLabel[role="dot-Crash"], QLabel[role="dot-Error"] {{ background:{t['error']}; border-radius:4px; }}
    QLabel[role="dot-Warning"] {{ background:{t['warning']}; border-radius:4px; }}
    QLabel[role="dot-Info"] {{ background:{t['info']}; border-radius:4px; }}
    QLabel[role="dot-Debug"], QLabel[role="dot-Other"] {{ background:{t['muted']}; border-radius:4px; }}
    QPushButton {{ background:{t['raised']}; border:1px solid {t['line']}; border-radius:8px; padding:8px 15px; }}
    QPushButton:hover {{ border-color:{t['muted']}; }}
    QPushButton:focus {{ border-color:{t['accent']}; }}
    QPushButton:disabled {{ color:{t['muted']}; }}
    QPushButton#go {{ background:{t['accent']}; color:{t['on_accent']}; border-color:{t['accent']}; font-weight:600; }}
    QPushButton#go:hover, QPushButton#go:focus {{ border-color:{t['text']}; }}
    QPushButton#nav {{ background:transparent; border:1px solid transparent; text-align:left; padding:10px 13px; color:{t['muted']}; }}
    QPushButton#nav:hover {{ color:{t['text']}; }}
    QPushButton#nav:focus {{ border-color:{t['accent']}; }}
    QPushButton#nav:checked {{ background:{t['raised']}; color:{t['text']}; font-weight:600; }}
    QPushButton#nav:disabled {{ color:{t['faint']}; }}
    QPushButton#chip {{ background:transparent; border-radius:15px; padding:7px 14px; color:{t['muted']}; }}
    QPushButton#chip:checked {{ background:{t['raised']}; border-color:{t['accent']}; color:{t['text']}; }}
    QPushButton#tool {{ padding:6px 8px; font-size:{s(12)}; }}
    QTextEdit#detail {{ background:transparent; border:0; }}
    QLineEdit, QComboBox {{ background:{t['panel']}; border:1px solid {t['line']}; border-radius:8px; padding:8px 12px;
        selection-background-color:{t['accent']}; selection-color:{t['on_accent']}; }}
    QLineEdit:focus, QComboBox:focus {{ border-color:{t['accent']}; }}
    QComboBox::drop-down {{ border:0; width:22px; }}
    QComboBox QAbstractItemView, QMenu {{ background:{t['panel']}; border:1px solid {t['line']};
        selection-background-color:{t['pick']}; selection-color:{t['text']}; }}
    QMenu::item {{ padding:7px 18px; }}
    QMenu::item:selected {{ background:{t['pick']}; }}
    QTableView {{ background:{t['panel']}; border:1px solid {t['line']}; border-radius:12px; outline:0; padding:1px; }}
    QTableView::item {{ padding:0 9px; border:0; border-bottom:1px solid {t['raised']}; }}
    QTableView::item:selected {{ background:{t['pick']}; color:{t['text']}; }}
    QHeaderView {{ background:{t['panel']}; border:0; }}
    QHeaderView::section {{ background:{t['panel']}; color:{t['muted']}; border:0;
        border-bottom:1px solid {t['line']}; padding:9px; font-size:{s(13)}; }}
    QProgressBar {{ background:{t['raised']}; border:0; border-radius:4px; max-height:8px; min-height:8px; }}
    QProgressBar::chunk {{ background:{t['error']}; border-radius:4px; }}
    QScrollBar:vertical {{ background:transparent; width:12px; margin:2px; }}
    QScrollBar:horizontal {{ background:transparent; height:12px; margin:2px; }}
    QScrollBar::handle {{ background:{t['line']}; border-radius:4px; min-height:32px; min-width:32px; }}
    QScrollBar::handle:hover {{ background:{t['muted']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}
    QDialog, QMessageBox {{ background:{t['panel']}; }}
    QToolTip {{ background:{t['panel']}; color:{t['text']}; border:1px solid {t['line']}; }}
    """


# ============================================================
# Small building blocks
# ============================================================
def label(text="", role="", wrap=False, select=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)     # log text is never HTML
    w.setWordWrap(wrap)
    if role:
        w.setProperty("role", role)
    if select:
        w.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return w


def button(text, slot, name=""):
    w = QPushButton(text)
    w.setObjectName(name)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    w.setFocusPolicy(Qt.FocusPolicy.TabFocus)      # focus ring for keyboard use only
    w.clicked.connect(lambda _=False: slot())
    return w


def stack(kind, *items, margins=0, gap=10):
    """Fill a layout. None adds a stretch."""
    lay = kind()
    m = (margins,) * 4 if isinstance(margins, int) else margins
    lay.setContentsMargins(*m)
    lay.setSpacing(gap)
    for it in items:
        if it is None:
            lay.addStretch()
        elif isinstance(it, QWidget):
            lay.addWidget(it)
        else:
            lay.addLayout(it)
    return lay


def col(*items, **kw):
    return stack(QVBoxLayout, *items, **kw)


def row(*items, **kw):
    return stack(QHBoxLayout, *items, **kw)


def framed(lay, name="card"):
    f = QFrame()
    f.setObjectName(name)
    f.setLayout(lay)
    return f


def plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def shorten(text, n=160):
    return text if len(text) <= n else text[:n - 1] + "…"


# ============================================================
# Tables
# ============================================================
class LinesModel(QAbstractTableModel):
    HEAD = ("Time", "Level", "Area", "Message")

    def __init__(self):
        super().__init__()
        self.rows = []
        self.theme = THEMES["dark"]

    def show(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else 4

    def headerData(self, i, way, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and way == Qt.Orientation.Horizontal:
            return self.HEAD[i]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        line = self.rows[index.row()]
        c = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return (line.time, line.level, line.area, shorten(line.text, 400))[c]
        if role == Qt.ItemDataRole.ForegroundRole:
            key = (line.level.lower() if c == 1 else "muted" if c < 3 else "text")
            return QColor(self.theme.get(key, self.theme["muted"]))


class GridModel(QAbstractTableModel):
    """Read-only table of plain rows, used by Plugins and Scenery."""

    def __init__(self, head):
        super().__init__()
        self.head, self.rows = head, []

    def show(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.head)

    def headerData(self, i, way, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and way == Qt.Orientation.Horizontal:
            return self.head[i]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            return str(self.rows[index.row()][index.column()])


def table(model, widths, stretch):
    v = QTableView()
    v.setModel(model)
    v.verticalHeader().hide()
    v.setShowGrid(False)
    v.setWordWrap(False)
    v.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    v.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    v.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    v.setTabKeyNavigation(False)
    h = v.horizontalHeader()
    h.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    h.setHighlightSections(False)
    for i, w in enumerate(widths):
        v.setColumnWidth(i, w)
    h.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    return v


# ============================================================
# Main window
# ============================================================
class MainWindow(QWidget):
    PAGES = ("Summary", "Fixes", "Crash suspects", "All lines", "Plugins", "Scenery", "System")
    LEVELS = (("All", None), ("Errors", (bp.CRASH, bp.ERROR)), ("Warnings", (bp.WARNING,)),
              ("Info", (bp.INFO,)), ("Debug", (bp.DEBUG,)), ("Other", (bp.OTHER,)))

    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings or QSettings("BlackBox Reader", "BlackBox Reader")
        self.log = None
        self.source = ""
        self.picked = None          # positions of the lines behind a fix or suspect
        self.picked_name = ""
        self.findings, self.unknown, self.ranked, self.note = [], [], [], ""
        self.theme_name = self.settings.value("theme", "dark")
        if self.theme_name not in THEMES:
            self.theme_name = "dark"
        try:
            self.font_px = min(22, max(10, int(self.settings.value("font", 14))))
        except (TypeError, ValueError):
            self.font_px = 14

        self.setObjectName("root")
        self.setWindowTitle("BlackBox Reader")
        self.setWindowIcon(QIcon(resource_path("blackbox_reader.ico")))
        self.setMinimumSize(980, 640)
        self.resize(1280, 800)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.stack = QStackedWidget()
        for build in (self.build_welcome, self.build_summary, self.build_fixes,
                      self.build_suspects, self.build_lines,
                      self.build_plugins, self.build_scenery, self.build_system):
            self.stack.addWidget(build())

        body = QWidget()
        body.setObjectName("page")
        body.setLayout(col(self.build_header(), self.stack, margins=24, gap=16))
        self.setLayout(row(self.build_sidebar(), body, gap=0))
        self.layout().setStretch(1, 1)

        for keys, slot in (("Ctrl+O", self.choose_file), ("Ctrl+F", self.focus_search),
                           ("F5", self.reload), ("Ctrl++", lambda: self.change_font(1)),
                           ("Ctrl+=", lambda: self.change_font(1)),
                           ("Ctrl+-", lambda: self.change_font(-1))):
            QShortcut(QKeySequence(keys), self, activated=slot)

        self.apply_theme()
        self.refresh_recent()

    # ---------------------------------------------------- layout
    def build_sidebar(self):
        self.logo = QLabel()
        self.nav = QButtonGroup(self)
        links = []
        for i, name in enumerate(self.PAGES):
            b = button(name, lambda i=i: self.go(i), "nav")
            b.setCheckable(True)
            b.setEnabled(False)
            self.nav.addButton(b, i)
            links.append(b)
        self.theme_button = button("", self.toggle_theme, "tool")
        self.sound_button = button("", self.toggle_sound, "tool")
        smaller = button("A−", lambda: self.change_font(-1), "tool")
        bigger = button("A+", lambda: self.change_font(1), "tool")
        smaller.setToolTip("Smaller text")
        bigger.setToolTip("Larger text")
        support = button("Support this app", self.open_support, "tool")
        support.setToolTip(f"Opens {SUPPORT_URL} in your browser")
        side = framed(col(
            row(self.logo, label("BlackBox Reader", "name"), None),
            col(*links, margins=(0, 14, 0, 0), gap=5), None,
            row(self.theme_button, smaller, bigger, gap=6), self.sound_button,
            label(f"Version {VERSION}", "small"), label("Created by Lee Waterall", "small"),
            support, margins=18, gap=7), "side")
        side.setFixedWidth(236)
        self.side = side
        self.update_sound_button()
        return side

    def build_header(self):
        self.title = label("BlackBox Reader", "title")
        self.subtitle = label("No log open", "muted")
        self.export_button = QPushButton("Export")
        menu = QMenu(self.export_button)
        menu.addAction("Copy share-safe summary", self.copy_summary)
        menu.addAction("Save share-safe summary…", self.save_summary)
        menu.addAction("Save share-safe copy of the log…", self.save_safe_log)
        menu.addSeparator()
        menu.addAction("Save the lines shown in All lines, unedited…", self.save_lines)
        self.export_button.setMenu(menu)
        self.export_button.setEnabled(False)
        self.reload_button = button("Reload", self.reload)
        self.reload_button.setToolTip("Read the same log again (F5)")
        self.reload_button.setEnabled(False)
        head = QWidget()
        head.setObjectName("page")
        head.setLayout(row(col(self.title, self.subtitle, gap=3), None, self.reload_button,
                           self.export_button, button("Open log", self.choose_file, "go")))
        return head

    def build_welcome(self):
        self.recent_box = col(gap=6)
        inner = framed(col(
            label("Open an X-Plane log", "verdict"),
            label("Drop Log.txt anywhere in this window, or choose it from your X-Plane folder. "
                  "X-Plane replaces the file every time it starts, so open it before you fly again.",
                  wrap=True),
            row(button("Choose a log file", self.choose_file, "go"), None),
            self.recent_box, margins=28, gap=14))
        inner.setMaximumWidth(620)
        page = QWidget()
        page.setObjectName("page")
        page.setLayout(col(inner, None))
        return page

    def build_summary(self):
        self.summary_area = QScrollArea()
        self.summary_area.setWidgetResizable(True)
        return self.summary_area

    def build_fixes(self):
        self.fixes_area = QScrollArea()
        self.fixes_area.setWidgetResizable(True)
        return self.fixes_area

    def build_suspects(self):
        self.suspects_area = QScrollArea()
        self.suspects_area.setWidgetResizable(True)
        return self.suspects_area

    def build_lines(self):
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search this log")
        self.search.setClearButtonEnabled(True)
        self.search_wait = QTimer(self, singleShot=True, interval=150)
        self.search_wait.timeout.connect(self.filter_lines)
        self.search.textChanged.connect(lambda _: self.search_wait.start())
        self.area = QComboBox()
        self.area.setMinimumWidth(170)
        self.area.currentIndexChanged.connect(lambda _: self.filter_lines())

        self.chips = QButtonGroup(self)
        chips = []
        for i, (name, _) in enumerate(self.LEVELS):
            b = button(name, self.filter_lines, "chip")
            b.setCheckable(True)
            self.chips.addButton(b, i)
            chips.append(b)
        chips[0].setChecked(True)
        self.source_button = button("", self.clear_source, "chip")
        self.source_button.setCheckable(True)
        self.source_button.hide()
        self.shown = label("", "muted")

        self.lines_model = LinesModel()
        self.lines = table(self.lines_model, (118, 92, 130, 300), 3)
        self.lines.selectionModel().currentRowChanged.connect(lambda now, _: self.show_line(now))

        self.d_level = label("", "heading")
        self.d_text = QTextEdit()        # breaks long unspaced data, unlike a label
        self.d_text.setObjectName("detail")
        self.d_text.setReadOnly(True)
        self.d_text.setAcceptRichText(False)
        self.d_text.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.d_text.document().setDocumentMargin(0)
        self.d_where = label("", "muted", wrap=True)
        self.d_only = button("", self.only_this_source)
        self.d_context = button("Show in full log", self.show_in_context)
        self.d_copy = button("Copy line", self.copy_line)
        detail = framed(col(label("Selected line", "muted"), self.d_level, self.d_where, self.d_text,
                            self.d_only, self.d_context, self.d_copy, margins=18, gap=9))
        detail.setFixedWidth(290)
        self.show_line(QModelIndex())

        middle = row(self.lines, detail, gap=14)
        middle.setStretch(0, 1)
        page = QWidget()
        page.setObjectName("page")
        top = row(self.search, self.area)
        top.setStretch(0, 1)
        page.setLayout(col(top, row(*chips, self.source_button, None, self.shown, gap=7),
                           middle, gap=13))
        page.layout().setStretch(2, 1)
        return page

    def tally_page(self, kind, head, intro):
        model = GridModel(head)
        view = table(model, [100] * len(head), 0)
        view.doubleClicked.connect(lambda i: self.open_source(model.rows[i.row()][0]))
        show = button("Show its lines", lambda: self.open_selected(view, model))
        show.setEnabled(False)
        view.selectionModel().selectionChanged.connect(
            lambda *_: show.setEnabled(view.selectionModel().hasSelection()))
        model.modelReset.connect(lambda: show.setEnabled(False))
        setattr(self, kind + "_model", model)
        setattr(self, kind + "_view", view)
        top = row(label(intro, "muted", wrap=True), show)
        top.setStretch(0, 1)
        return col(top, view, gap=12)

    def build_plugins(self):
        page = QWidget()
        page.setObjectName("page")
        page.setLayout(self.tally_page(
            "plugins", ("Plugin", "In crash", "Errors", "Warnings", "Lines", "Status"),
            "Plugins found in the log, most trouble first. Many errors do not prove that a plugin caused a crash."))
        self.plugins_view.setColumnWidth(5, 100)
        return page

    def build_scenery(self):
        self.missing_title = label("Missing scenery files", "heading")
        self.missing_model = GridModel(("Missing file", "Needed by", "Mentions"))
        self.missing_view = table(self.missing_model, (300, 280, 90), 0)
        page = QWidget()
        page.setObjectName("page")
        page.setLayout(col(
            self.missing_title, self.missing_view, label("Scenery packs", "heading"),
            self.tally_page("scenery", ("Scenery pack", "Errors", "Warnings", "Lines"),
                            "Packs mentioned in the log, most trouble first."), gap=12))
        return page

    def build_system(self):
        self.system_grid = QGridLayout()
        self.system_grid.setContentsMargins(22, 20, 22, 20)
        self.system_grid.setHorizontalSpacing(28)
        self.system_grid.setVerticalSpacing(14)
        self.system_grid.setColumnStretch(1, 1)
        page = QWidget()
        page.setObjectName("page")
        page.setLayout(col(framed(self.system_grid), None))
        return page

    # ---------------------------------------------------- look
    def apply_theme(self):
        t = THEMES[self.theme_name]
        self.setStyleSheet(stylesheet(t, self.font_px))
        self.side.setFixedWidth(max(236, round(236 * self.font_px / 14)))
        self.logo.setPixmap(QPixmap(resource_path(f"logo_{self.theme_name}.png")).scaledToHeight(
            36, Qt.TransformationMode.SmoothTransformation))
        self.theme_button.setText("Light theme" if self.theme_name == "dark" else "Dark theme")
        self.lines_model.theme = t
        height = round(self.font_px * 2.7)
        for v in (self.lines, self.plugins_view, self.scenery_view, self.missing_view):
            v.verticalHeader().setDefaultSectionSize(height)
        for i, w in enumerate((118, 92, 130)):
            self.lines.setColumnWidth(i, round(w * self.font_px / 14))
        self.lines.viewport().update()
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "setColorScheme"):     # matching title bar, Qt 6.8 and later
            hints.setColorScheme(Qt.ColorScheme.Dark if self.theme_name == "dark"
                                 else Qt.ColorScheme.Light)

    def toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.settings.setValue("theme", self.theme_name)
        self.apply_theme()

    def change_font(self, step):
        self.font_px = min(22, max(10, self.font_px + step))
        self.settings.setValue("font", self.font_px)
        self.apply_theme()

    def sound_on(self):
        return str(self.settings.value("sound", "true")).lower() == "true"

    def toggle_sound(self):
        self.settings.setValue("sound", "false" if self.sound_on() else "true")
        self.update_sound_button()

    def update_sound_button(self):
        self.sound_button.setText("Startup sound: " + ("on" if self.sound_on() else "off"))

    # ---------------------------------------------------- opening logs
    def dragEnterEvent(self, e):
        if any(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        files = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if files:
            e.acceptProposedAction()
            self.open_log(files[0])

    def choose_file(self):
        folder = self.settings.value("folder", "")
        path, _ = QFileDialog.getOpenFileName(
            self, "Open an X-Plane log", folder, "Logs (*.txt *.log);;All files (*)")
        if path:
            self.open_log(path)

    def reload(self):
        if self.log:
            self.open_log(self.log.path)

    def open_log(self, path):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        problem = ""
        try:
            log = bp.parse_file(path)
        except OSError as e:
            problem = e.strerror or str(e)
        finally:
            QApplication.restoreOverrideCursor()
        if problem:
            self.warn("Could not open the log", f"{path}\n\n{problem}")
            return
        self.log = log
        self.findings, self.unknown = advice.analyse(log)
        self.ranked, self.note = advice.suspects(log, self.findings)
        self.settings.setValue("folder", os.path.dirname(path))
        recent = [path] + [p for p in self.recent() if p != path]
        self.settings.setValue("recent", recent[:6])
        self.refresh_recent()
        self.show_log()

    def recent(self):
        r = self.settings.value("recent", []) or []
        return [r] if isinstance(r, str) else list(r)

    def refresh_recent(self):
        self.empty(self.recent_box)
        paths = [p for p in self.recent() if os.path.exists(p)]
        if paths:
            self.recent_box.addWidget(label("Recent logs", "muted"))
        for p in paths:
            self.recent_box.addWidget(button(p.replace("&", "&&"), lambda p=p: self.open_log(p), "nav"))

    # ---------------------------------------------------- showing a log
    def show_log(self):
        log = self.log
        self.setWindowTitle(f"{os.path.basename(log.path)} - BlackBox Reader")
        self.title.setText(os.path.basename(log.path))
        parts = [plural(len(log.lines), "line")]
        if log.duration:
            parts.append(f"{log.duration} running")
        self.subtitle.setText(", ".join(parts))
        self.export_button.setEnabled(True)
        self.reload_button.setEnabled(True)
        for b in self.nav.buttons():
            b.setEnabled(True)
        suspects = self.nav.button(self.PAGES.index("Crash suspects"))
        suspects.setEnabled(log.crashed)
        suspects.setToolTip("" if log.crashed else "This log did not end in a crash")

        for i, (name, levels) in enumerate(self.LEVELS):
            n = sum(log.counts[x] for x in levels) if levels else len(log.lines)
            self.chips.button(i).setText(f"{name}  {n:,}")
        self.area.blockSignals(True)
        self.area.clear()
        self.area.addItem("All areas")
        self.area.addItems(sorted({x.area for x in log.lines}))
        self.area.blockSignals(False)
        self.reset_filters()

        self.plugins_model.show([(t.name, "Yes" if t.crashes else "", t.errors, t.warnings, t.lines,
                                  t.status) for t in log.plugins])
        self.scenery_model.show([(t.name, t.errors, t.warnings, t.lines) for t in log.scenery])
        self.missing_model.show([(f, p or "Not stated", n) for f, p, n in log.missing])
        self.missing_title.setText(f"Missing scenery files: {len(log.missing)}")

        self.fill_summary()
        self.fill_fixes()
        self.fill_suspects()
        self.fill_system()
        self.go("Summary")
        self.setFocus()

    def go(self, page):
        """Show a page, by name or by its place in PAGES."""
        if not self.log:
            return
        if isinstance(page, str):
            page = self.PAGES.index(page)
        self.nav.button(page).setChecked(True)
        self.stack.setCurrentIndex(page + 1)

    @staticmethod
    def empty(lay):
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
            elif it.layout():
                MainWindow.empty(it.layout())

    def fill_summary(self):
        log = self.log
        headline, text = bp.verdict(log)
        head = label(headline, "verdict-crash" if log.crashed else "verdict")
        if log.crashed:
            action = button("Show the crash line", lambda: self.show_index(log.crash_index))
        else:
            action = button("Show the last lines", lambda: self.show_index(len(log.lines) - 1))
        lines = [head, label(text, wrap=True)]
        if log.crash_id:
            lines.append(label(f"Crash report ID: {log.crash_id}", "small", select=True))
        todo = [f for f in self.findings if f.severity != advice.IGNORE]
        actions = []
        if log.crashed:
            actions.append(button("See crash suspects", lambda: self.go("Crash suspects"), "go"))
        if todo:
            actions.append(button(f"See {plural(len(todo), 'thing')} to fix or check",
                                  lambda: self.go("Fixes"), "" if log.crashed else "go"))
        lines.append(row(*actions, action, None, margins=(0, 8, 0, 0)))
        verdict = col(*lines, margins=22, gap=6)

        def stat(number, text, role="number"):
            return framed(col(label(number, role), label(text, "muted"),
                              margins=(20, 14, 20, 14), gap=1))
        errors, warnings = log.counts[bp.ERROR], log.counts[bp.WARNING]
        version = log.system.get("X-Plane version", "Unknown").split("-")[0]
        stats = row(stat(f"{errors:,}", "Errors", "number-error" if errors else "number"),
                    stat(f"{warnings:,}", "Warnings", "number-warning" if warnings else "number"),
                    stat(f"{len(log.missing):,}", "Missing scenery files"),
                    stat(version, "X-Plane version"), gap=14)

        worst = log.troubles
        top = max([t.errors + t.crashes for t in worst] or [1])
        items = []
        for t in worst[:5]:
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setMaximum(top)
            bar.setValue(t.errors + t.crashes)
            note = plural(t.errors, "error") + (", in the crash line" if t.crashes else "")
            items.append(col(row(label(shorten(t.name, 34)), None, label(note, "muted")), bar, gap=7))
        if not items:
            items = [label("No errors in this log.", "muted", wrap=True)]
        most = framed(col(label("Most errors", "heading"), *items, None, margins=20, gap=16))

        files = [label(shorten(f, 60), "", wrap=True) for f, _, _ in log.missing[:4]]
        if len(log.missing) > 4:
            files.append(row(button(f"Show all {len(log.missing)}", lambda: self.go("Scenery")), None))
        if not files:
            files = [label("None reported.", "muted")]
        gone = framed(col(label("Missing scenery files", "heading"), *files, None,
                          margins=20, gap=10))

        end = log.crash_index if log.crashed else len(log.lines)
        last = []
        ending = log.lines[max(0, end - 8):end]
        timed = any(x.time for x in ending)
        for x in ending:
            dot = label("", "dot-" + x.level)
            dot.setFixedSize(9, 9)
            r = row(dot, label(shorten(x.text, 120), wrap=True), gap=10)
            r.setStretch(1, 1)
            if timed:
                when = label(x.time, "time")
                when.setFixedWidth(round(92 * self.font_px / 14))
                r.insertWidget(1, when)
            last.append(r)
        before = framed(col(label("Before the crash" if log.crashed else "Last lines", "heading"),
                            *last, None, margins=20, gap=13))

        left = col(most, gone, gap=14)
        left.setStretch(0, 1)
        bottom = row(left, before, gap=14)
        bottom.setStretch(0, 4)
        bottom.setStretch(1, 5)
        page = QWidget()
        page.setObjectName("page")
        page.setLayout(col(framed(verdict), stats, bottom, gap=16))
        page.layout().setStretch(2, 1)
        self.summary_area.setWidget(page)

    def advice_card(self, title, badge, role, texts, steps, lines):
        items = [row(label(title, "heading", wrap=True), label(badge, role))]
        items[0].setStretch(0, 1)
        items += [label(t, wrap=True) for t in texts]
        if steps:
            items.append(label("What to try", "muted"))
            items += [label(f"{n}.  {s}" if len(steps) > 1 else s, wrap=True)
                      for n, s in enumerate(steps, 1)]
        items.append(row(button(f"Show the {plural(len(lines), 'line')}" if len(lines) > 1
                                else "Show the line",
                                lambda: self.open_picked(title, lines)), None,
                         margins=(0, 6, 0, 0)))
        return framed(col(*items, margins=20, gap=7))

    def fill_fixes(self):
        roles = {advice.FIX: "badge-bad", advice.CHECK: "badge-mid", advice.IGNORE: "badge-low"}
        counts = [sum(f.severity == s for f in self.findings) for s in roles]
        intro = (f"{counts[0]} to fix, {counts[1]} worth checking, {counts[2]} safe to ignore."
                 if self.findings else "No known problems were found in this log.")
        cards = [self.advice_card(f.title, f.severity, roles[f.severity], [f.meaning], f.steps, f.lines)
                 for f in self.findings]
        if self.unknown:
            other = self.advice_card(
                f"{plural(len(self.unknown), 'error')} not recognised", "No advice", "badge-low",
                ["BlackBox Reader does not know what these mean, and it will not guess. "
                 "Searching the web for the exact wording may help."], (), self.unknown)
            cards.insert(counts[0] + counts[1], other)
        self.fixes_area.setWidget(self.card_page(label(intro, "muted", wrap=True), *cards))

    def fill_suspects(self):
        roles = {advice.STRONG: "badge-bad", advice.SOME: "badge-mid", advice.WEAK: "badge-low"}
        items = []
        if self.log.crashed:
            items.append(label(advice.CLUES_NOTE, "muted", wrap=True))
            if self.note:
                items.append(framed(col(label(self.note, wrap=True), margins=20)))
        items += [self.advice_card(s.name, s.strength, roles[s.strength], s.reasons, (), s.lines)
                  for s in self.ranked]
        self.suspects_area.setWidget(self.card_page(*items))

    @staticmethod
    def card_page(*items):
        page = QWidget()
        page.setObjectName("page")
        page.setLayout(col(*items, None, gap=14))
        return page

    def fill_system(self):
        self.empty(self.system_grid)
        details = dict(self.log.system)
        details["Plugins loaded"] = str(sum(t.status == "Loaded" for t in self.log.plugins))
        details["Log file"] = self.log.path
        for i, (k, v) in enumerate(details.items()):
            self.system_grid.addWidget(label(k, "muted"), i, 0, Qt.AlignmentFlag.AlignTop)
            self.system_grid.addWidget(label(v, wrap=True, select=True), i, 1)

    # ---------------------------------------------------- filtering
    def filter_lines(self):
        if not self.log:
            return
        self.search_wait.stop()
        levels = self.LEVELS[self.chips.checkedId()][1]
        area = self.area.currentText() if self.area.currentIndex() > 0 else ""
        source, query = self.source.lower(), self.search.text().strip().lower()
        base = self.log.lines if self.picked is None else [self.log.lines[i] for i in self.picked]
        rows = [x for x in base
                if (not levels or x.level in levels)
                and (not area or x.area == area)
                and (not source or x.source.lower() == source)
                and (not query or query in x.raw.lower())]
        self.lines_model.show(rows)
        self.shown.setText(f"{plural(len(rows), 'line')} shown" if rows else "No lines match")
        self.show_line(QModelIndex())

    def reset_filters(self):
        for w in (self.search, self.area):
            w.blockSignals(True)
        self.search.clear()
        self.area.setCurrentIndex(0)
        for w in (self.search, self.area):
            w.blockSignals(False)
        self.chips.button(0).setChecked(True)
        self.set_source("")

    def set_source(self, name, picked=None):
        """Filter by plugin or pack, or by a picked set of lines."""
        self.source = "" if picked is not None else name
        self.picked = picked
        self.source_button.setText(f"{shorten(name, 26)}  ×".replace("&", "&&"))
        self.source_button.setToolTip("Stop filtering by this name")
        self.source_button.setVisible(bool(name))
        self.source_button.setChecked(True)
        self.filter_lines()

    def clear_source(self):
        self.set_source("")

    def open_source(self, name):
        self.reset_filters()
        self.set_source(name)
        self.go("All lines")

    def open_picked(self, name, lines):
        self.reset_filters()
        self.set_source(name, lines)
        self.go("All lines")
        self.lines.selectRow(0)

    def open_selected(self, view, model):
        picked = view.selectionModel().selectedRows()
        if picked:
            self.open_source(model.rows[picked[0].row()][0])

    def focus_search(self):
        if self.log:
            self.go("All lines")
            self.search.setFocus()
            self.search.selectAll()

    def show_index(self, i):
        """Show line i of the whole log, with the lines around it."""
        self.reset_filters()
        self.go("All lines")
        if 0 <= i < len(self.lines_model.rows):
            index = self.lines_model.index(i, 0)
            self.lines.selectionModel().setCurrentIndex(
                index, QItemSelectionModel.SelectionFlag.ClearAndSelect
                | QItemSelectionModel.SelectionFlag.Rows)
            # wait for the page to be laid out before scrolling
            QTimer.singleShot(0, lambda: self.lines.scrollTo(
                self.lines_model.index(i, 0), QAbstractItemView.ScrollHint.PositionAtCenter))

    # ---------------------------------------------------- selected line
    def current_line(self):
        i = self.lines.currentIndex()
        return self.lines_model.rows[i.row()] if i.isValid() else None

    def show_line(self, index):
        x = self.lines_model.rows[index.row()] if index.isValid() else None
        self.d_level.setText(x.level if x else "")
        self.d_text.setPlainText(x.text if x else "Pick a line to read all of it here.")
        self.d_where.setText("\n".join(filter(None, (
            f"Line {x.number:,}", x.time and f"Time {x.time}", f"Area {x.area}",
            x.source and f"From {x.source}"))) if x else "")
        self.d_only.setVisible(bool(x and x.source))
        if x and x.source:
            self.d_only.setText(f"Show only {shorten(x.source, 22)}".replace("&", "&&"))
        self.d_context.setVisible(bool(x))
        self.d_copy.setVisible(bool(x))

    def only_this_source(self):
        x = self.current_line()
        if x:
            self.open_source(x.source)

    def show_in_context(self):
        x = self.current_line()
        if x:
            self.show_index(next(i for i, y in enumerate(self.log.lines) if y is x))

    def copy_line(self):
        x = self.current_line()
        if x:
            QApplication.clipboard().setText(x.raw)

    # ---------------------------------------------------- export
    def summary(self):
        report = advice.report_text(self.log, self.findings, self.unknown, self.ranked, self.note)
        return share.make_safe_like(self.log.text, report)

    def copy_summary(self):
        QApplication.clipboard().setText(self.summary())

    def save_summary(self):
        self.save("BlackBox summary.txt", self.summary())

    def save_safe_log(self):
        text, hidden = share.make_safe(self.log.text)
        if self.save("Log share-safe.txt", text):
            found = "\n".join(f"{n:,} {kind if n != 1 else re.sub('(?<=ss)es$|(?<!s)s$', '', kind)}" for kind, n in hidden.most_common())
            self.warn("Share-safe copy saved", (
                f"Hidden in the copy:\n{found}\n\n" if found else "No personal details were found.\n\n")
                + "Your original log is unchanged. Plugins can write anything into a log, so look "
                  "through the copy before you post it.")

    def save_lines(self):
        self.save("BlackBox lines.txt", "\n".join(x.raw for x in self.lines_model.rows) + "\n")

    def save(self, name, text):
        start = os.path.join(os.path.dirname(self.log.path), name)
        path, _ = QFileDialog.getSaveFileName(self, "Save", start, "Text (*.txt)")
        if not path:
            return False
        if os.path.abspath(path) == os.path.abspath(self.log.path):
            self.warn("Not saved", "That is the log you have open. Choose another name.")
            return False
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            self.warn("Could not save", f"{path}\n\n{e.strerror or e}")
            return False
        return True

    def open_support(self):
        if not QDesktopServices.openUrl(QUrl(SUPPORT_URL)):
            self.warn("Could not open your browser", f"The page is:\n{SUPPORT_URL}")

    def warn(self, title, text):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(text)
        box.exec()


# ============================================================
# Start
# ============================================================
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("BlackBox Reader")
    app.setStyle("Fusion")

    splash = None
    pix = QPixmap(resource_path("splash.png"))
    if not pix.isNull():
        splash = QSplashScreen(pix.scaledToHeight(420, Qt.TransformationMode.SmoothTransformation),
                               Qt.WindowType.WindowStaysOnTopHint)
        splash.show()
        app.processEvents()

    window = MainWindow()

    sound = resource_path("startup.mp3")
    if QMediaPlayer and window.sound_on() and os.path.exists(sound):
        window.audio = QAudioOutput()
        window.player = QMediaPlayer()
        window.player.setAudioOutput(window.audio)
        QTimer.singleShot(200, lambda: window.player.setSource(QUrl.fromLocalFile(sound)))
        QTimer.singleShot(300, window.player.play)

    def ready():
        window.show()
        if splash:
            splash.finish(window)
        if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):   # log dropped on the .exe
            window.open_log(sys.argv[1])

    QTimer.singleShot(1200 if splash else 0, ready)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
