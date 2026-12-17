"""
Truth or Dare - Kivy frontend (dark mode, 4 tabs).

Start (Linux):   python frontend.py
Android:         use as main.py in your Buildozer project.

The UI is always English. Only the questions/tasks change language
(Settings -> QuestionLanguage). All game rules stay in your game logic.
"""
# --------------------------------------------------------------------------
# Kivy config - must happen BEFORE the window is created
# --------------------------------------------------------------------------
from kivy.config import Config

Config.set("input", "mouse", "mouse,disable_multitouch")

from kivy.utils import platform  # noqa: E402

if platform not in ("android", "ios"):
    # Phone-like window for desktop testing
    Config.set("graphics", "width", "420")
    Config.set("graphics", "height", "820")

import math  # noqa: E402
import random  # noqa: E402
import threading  # noqa: E402
from contextlib import contextmanager  # noqa: E402
from typing import get_args  # noqa: E402

try:
    import ctypes
except ImportError:  # pragma: no cover
    ctypes = None

from kivy.app import App  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle, Triangle  # noqa: E402
from kivy.metrics import dp, sp  # noqa: E402
from kivy.properties import BooleanProperty, ColorProperty, NumericProperty, StringProperty  # noqa: E402
from kivy.uix.anchorlayout import AnchorLayout  # noqa: E402
from kivy.uix.behaviors import ButtonBehavior  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.uix.gridlayout import GridLayout  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.modalview import ModalView  # noqa: E402
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402
from kivy.uix.slider import Slider  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402
from kivy.uix.widget import Widget  # noqa: E402
from kivy.utils import get_color_from_hex  # noqa: E402

# --------------------------------------------------------------------------
# Your game logic (module game_logic.py)
# --------------------------------------------------------------------------
from game_logic import (  # noqa: E402
    CustomQuestions,
    GameSession,
    Information,
    Player,
    QuestionLanguage,
)
from game_logic import on_start as init_game_data  # noqa: E402

# --------------------------------------------------------------------------
# Theme
# --------------------------------------------------------------------------
def hx(code):
    return get_color_from_hex(code)


def alpha(color, a):
    return [color[0], color[1], color[2], a]


def darken(color, f=0.75):
    return [color[0] * f, color[1] * f, color[2] * f, color[3]]


BG = hx("#1C1E22")
PANEL = hx("#16171A")
C_HOME = hx("#E5A33B")
C_GAME = hx("#397FBA")
C_CUSTOM = hx("#279D91")
C_SETTINGS = hx("#8585A8")
C_START = hx("#F28C28")
C_DELETE = hx("#D64545")
NEUTRAL = hx("#4A4F58")
TEXT = hx("#F2F3F5")
MUTED = hx("#A3A8B1")

# getCategorys() lists every table of the DB; this one is not a real category.
HIDDEN_CATEGORIES = {"custom_questions"}

MAX_CONTENT_WIDTH = dp(560)


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def pretty(value):
    return str(value).replace("_", " ").capitalize()


def err(exc):
    return f"{type(exc).__name__}: {exc}"


def options_of(value):
    """Information.getGenders() returns a Literal type, accept lists too."""
    if isinstance(value, (list, tuple)):
        return list(value)
    return list(get_args(value))


class GenerationTimeout(Exception):
    pass


@contextmanager
def time_limit(seconds):
    """Aborts a runaway loop in the (main) thread after `seconds`.

    Protects the UI from the endless loop in GameSession.generateQuestion()
    until that bug is fixed in the game logic.
    """
    if ctypes is None:
        yield
        return
    thread_id = threading.get_ident()
    lock = threading.Lock()
    flag = {"active": True}

    def fire():
        with lock:
            if flag["active"]:
                ctypes.pythonapi.PyThreadState_SetAsyncExc(
                    ctypes.c_ulong(thread_id), ctypes.py_object(GenerationTimeout)
                )

    timer = threading.Timer(seconds, fire)
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        with lock:
            flag["active"] = False
        timer.cancel()


# --------------------------------------------------------------------------
# Reusable components
# --------------------------------------------------------------------------
class VStack(BoxLayout):
    """Vertical stack whose height follows its children (children need a fixed height)."""

    def __init__(self, **kw):
        kw.setdefault("orientation", "vertical")
        kw.setdefault("spacing", dp(12))
        kw["size_hint_y"] = None
        super().__init__(**kw)
        self.bind(minimum_height=self.setter("height"))


class MaxWidth(AnchorLayout):
    """Centers one child and limits its width (tablets / desktop)."""

    def __init__(self, maxw=MAX_CONTENT_WIDTH, **kw):
        kw.setdefault("padding", [dp(16)])
        super().__init__(**kw)
        self.maxw = maxw
        self.bind(width=self._fit, padding=self._fit)

    def add_widget(self, widget, *args, **kwargs):
        super().add_widget(widget, *args, **kwargs)
        widget.size_hint_x = None
        if self.size_hint_y is None:
            widget.bind(height=self._track_height)
            self._track_height(widget, widget.height)
        self._fit()

    def _track_height(self, widget, h):
        self.height = h + self.padding[1] + self.padding[3]

    def _fit(self, *_):
        inner = self.width - self.padding[0] - self.padding[2]
        for child in self.children:
            child.width = max(0, min(inner, self.maxw))


class Card(BoxLayout):
    """Rounded grey panel. auto=True: height follows the content."""

    bg = ColorProperty(PANEL)

    def __init__(self, auto=True, **kw):
        kw.setdefault("orientation", "vertical")
        kw.setdefault("padding", dp(14))
        kw.setdefault("spacing", dp(10))
        if auto:
            kw["size_hint_y"] = None
        super().__init__(**kw)
        if auto:
            self.bind(minimum_height=self.setter("height"))
        with self.canvas.before:
            self._col = Color(*self.bg)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])
        self.bind(pos=self._upd, size=self._upd, bg=self._upd)
        self._upd()

    def _upd(self, *_):
        self._col.rgba = self.bg
        self._rect.pos = self.pos
        self._rect.size = self.size


class WrapLabel(Label):
    """Left-aligned label that wraps and grows in height."""

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("color", TEXT)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "top")
        kw.setdefault("font_size", sp(16))
        super().__init__(**kw)
        self.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
        self.bind(texture_size=lambda i, ts: setattr(i, "height", ts[1]))


class FillLabel(Label):
    """Label that fills its box (single line, shortened if too long)."""

    def __init__(self, **kw):
        kw.setdefault("color", TEXT)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "middle")
        kw.setdefault("shorten", True)
        kw.setdefault("shorten_from", "right")
        kw.setdefault("font_size", sp(16))
        super().__init__(**kw)
        self.bind(size=lambda i, s: setattr(i, "text_size", s))
        self.text_size = self.size


def section_label(text):
    return WrapLabel(text=text, font_size=sp(12), bold=True, color=MUTED)


def page_title(text, color):
    return WrapLabel(text=text, font_size=sp(30), bold=True, color=color)


class RoundButton(ButtonBehavior, Label):
    """Rounded button with visible pressed state (darkens)."""

    bg = ColorProperty(C_GAME)
    radius = NumericProperty(dp(14))

    def __init__(self, **kw):
        kw.setdefault("color", TEXT)
        kw.setdefault("bold", True)
        kw.setdefault("font_size", sp(16))
        kw.setdefault("halign", "center")
        kw.setdefault("valign", "middle")
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(52))
        super().__init__(**kw)
        with self.canvas.before:
            self._col = Color(*self.bg)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self.radius])
        self.bind(
            pos=self._draw, size=self._draw, bg=self._draw,
            state=self._draw, disabled=self._draw, radius=self._draw,
        )
        self.bind(size=lambda i, s: setattr(i, "text_size", s))
        self.text_size = self.size
        self._draw()

    def _draw(self, *_):
        col = list(self.bg)
        if self.state == "down" and not self.disabled:
            col = darken(col, 0.7)
        self._col.rgba = col
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._rect.radius = [self.radius]
        self.opacity = 0.45 if self.disabled else 1


class TogglePill(RoundButton):
    """Small ON/OFF button."""

    on = BooleanProperty(False)
    accent = ColorProperty(C_CUSTOM)

    def __init__(self, **kw):
        kw.setdefault("font_size", sp(14))
        super().__init__(**kw)
        self.bind(on=self._sync, accent=self._sync)
        self.bind(on_release=lambda *_: setattr(self, "on", not self.on))
        self._sync()

    def _sync(self, *_):
        self.text = "ON" if self.on else "OFF"
        self.bg = self.accent if self.on else NEUTRAL


class ChipGroup(GridLayout):
    """Single-choice chips (gender, sexuality, category, language ...)."""

    selected = StringProperty("")

    def __init__(self, options, accent, selected=None, cols=2, label=pretty, **kw):
        options = [str(o) for o in options]
        cols = max(1, min(cols, len(options) or 1))
        rows = math.ceil(len(options) / cols) if options else 1
        gap, h = dp(8), dp(46)
        super().__init__(cols=cols, spacing=gap, size_hint_y=None, height=rows * h + (rows - 1) * gap, **kw)
        self.accent = accent
        self.on_select = None
        self.chips = {}
        for opt in options:
            chip = RoundButton(text=label(opt), height=h, font_size=sp(15), radius=dp(12))
            chip.bind(on_release=lambda _b, v=opt: self.select(v))
            self.chips[opt] = chip
            self.add_widget(chip)
        first = options[0] if options else ""
        self.select(selected if selected in self.chips else first, notify=False)

    def select(self, value, notify=True):
        changed = value != self.selected
        self.selected = value
        for key, chip in self.chips.items():
            on = key == value
            chip.bg = self.accent if on else BG
            chip.color = TEXT if on else MUTED
        if notify and changed and self.on_select:
            self.on_select(value)

    def set_disabled(self, flag):
        for chip in self.chips.values():
            chip.disabled = flag


class InputBox(BoxLayout):
    """Rounded text input."""

    def __init__(self, hint="", multiline=False, height=dp(52), accent=C_GAME, **kw):
        super().__init__(size_hint_y=None, height=height, padding=[dp(14), dp(10)], **kw)
        with self.canvas.before:
            Color(*BG)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=self._upd, size=self._upd)
        self.input = TextInput(
            hint_text=hint,
            multiline=multiline,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=TEXT,
            hint_text_color=MUTED,
            cursor_color=accent,
            selection_color=alpha(accent, 0.4),
            font_size=sp(17),
            padding=[0, 0, 0, 0] if multiline else [0, dp(4), 0, 0],
            write_tab=False,
        )
        self.add_widget(self.input)

    def _upd(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size

    @property
    def text(self):
        return self.input.text

    @text.setter
    def text(self, value):
        self.input.text = value


def toggle_row(text, accent, on=False):
    row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
    row.add_widget(FillLabel(text=text, font_size=sp(16), shorten=False))
    pill = TogglePill(
        accent=accent, on=on, size_hint=(None, None), width=dp(76), height=dp(40),
        pos_hint={"center_y": 0.5},
    )
    row.add_widget(pill)
    return row, pill


def make_page():
    """Scrollable, width-limited page. Returns (scroll, stack)."""
    scroll = ScrollView(do_scroll_x=False, bar_width=dp(4), bar_color=alpha(MUTED, 0.6))
    wrap = MaxWidth(size_hint_y=None, anchor_y="top")
    stack = VStack()
    wrap.add_widget(stack)
    scroll.add_widget(wrap)
    return scroll, stack


def bottom_space():
    return Widget(size_hint_y=None, height=dp(8))


# --------------------------------------------------------------------------
# Icons (drawn with canvas instructions, no font/emoji needed)
# --------------------------------------------------------------------------
class Icon(Widget):
    kind = StringProperty("home")
    color = ColorProperty(TEXT)
    cutout = ColorProperty(PANEL)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, kind=self._draw, color=self._draw, cutout=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        s = min(self.width, self.height)
        if s <= 0:
            return
        cx, cy = self.center_x, self.center_y
        x0, y0 = cx - s / 2, cy - s / 2
        with self.canvas:
            Color(*self.color)
            if self.kind == "home":
                Triangle(points=[x0, y0 + s * 0.52, cx, y0 + s, x0 + s, y0 + s * 0.52])
                Rectangle(pos=(x0 + s * 0.16, y0 + s * 0.04), size=(s * 0.68, s * 0.52))
                Color(*self.cutout)
                Rectangle(pos=(cx - s * 0.11, y0 + s * 0.04), size=(s * 0.22, s * 0.32))
            elif self.kind == "game":
                RoundedRectangle(pos=(x0, y0 + s * 0.2), size=(s, s * 0.6), radius=[s * 0.28])
                Color(*self.cutout)
                Rectangle(pos=(x0 + s * 0.2, y0 + s * 0.45), size=(s * 0.26, s * 0.1))
                Rectangle(pos=(x0 + s * 0.28, y0 + s * 0.37), size=(s * 0.1, s * 0.26))
                Ellipse(pos=(x0 + s * 0.58, y0 + s * 0.5), size=(s * 0.12, s * 0.12))
                Ellipse(pos=(x0 + s * 0.74, y0 + s * 0.38), size=(s * 0.12, s * 0.12))
            elif self.kind == "pencil":
                Line(points=[x0 + s * 0.3, y0 + s * 0.3, x0 + s * 0.82, y0 + s * 0.82],
                     width=max(1.0, s * 0.11), cap="none")
                Triangle(points=[x0 + s * 0.1, y0 + s * 0.1, x0 + s * 0.21, y0 + s * 0.39,
                                 x0 + s * 0.39, y0 + s * 0.21])
                Line(points=[x0 + s * 0.55, y0 + s * 0.08, x0 + s * 0.92, y0 + s * 0.08],
                     width=max(1.0, s * 0.06), cap="none")
            elif self.kind == "gear":
                for i in range(8):
                    a = i * math.pi / 4
                    Line(points=[cx + math.cos(a) * s * 0.3, cy + math.sin(a) * s * 0.3,
                                 cx + math.cos(a) * s * 0.48, cy + math.sin(a) * s * 0.48],
                         width=max(1.0, s * 0.12), cap="none")
                Ellipse(pos=(cx - s * 0.36, cy - s * 0.36), size=(s * 0.72, s * 0.72))
                Color(*self.cutout)
                Ellipse(pos=(cx - s * 0.15, cy - s * 0.15), size=(s * 0.3, s * 0.3))


# --------------------------------------------------------------------------
# Navigation (always visible)
# --------------------------------------------------------------------------
class NavTab(ButtonBehavior, BoxLayout):
    active = BooleanProperty(False)

    def __init__(self, name, icon, accent, **kw):
        super().__init__(orientation="vertical", padding=[dp(4), dp(10)], spacing=dp(4), **kw)
        self.accent = accent
        self.icon = Icon(kind=icon, size_hint=(1, None), height=dp(28))
        self.lbl = Label(text=name, font_size=sp(12), bold=True, size_hint_y=None, height=dp(16))
        self.add_widget(self.icon)
        self.add_widget(self.lbl)
        with self.canvas.before:
            self._bgc = Color(*PANEL)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        with self.canvas.after:
            self._barc = Color(0, 0, 0, 0)
            self._bar = Rectangle(pos=self.pos, size=(self.width, dp(4)))
        self.bind(pos=self._upd, size=self._upd, state=self._upd, active=self._upd)
        self._upd()

    def _upd(self, *_):
        bg = BG if self.active else PANEL
        if self.state == "down":
            bg = darken(bg, 0.8)
        self._bgc.rgba = bg
        self._bg.pos, self._bg.size = self.pos, self.size
        self._barc.rgba = self.accent if self.active else (0, 0, 0, 0)
        self._bar.pos, self._bar.size = self.pos, (self.width, dp(4))
        self.icon.color = self.accent if self.active else alpha(self.accent, 0.65)
        self.icon.cutout = bg
        self.lbl.color = TEXT if self.active else MUTED


class NavBar(BoxLayout):
    def __init__(self, tabs, on_select, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(68), **kw)
        with self.canvas.before:
            Color(*PANEL)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)
        self.tabs = {}
        for key, label, icon, accent in tabs:
            tab = NavTab(label, icon, accent)
            tab.bind(on_release=lambda _t, k=key: on_select(k))
            self.tabs[key] = tab
            self.add_widget(tab)

    def _upd(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size

    def set_active(self, key):
        for k, tab in self.tabs.items():
            tab.active = k == key


# --------------------------------------------------------------------------
# App state (UI side only)
# --------------------------------------------------------------------------
class State:
    def __init__(self):
        self.phase = "players"        # players | categories | play
        self.players = []             # [{"name", "gender", "sexuality"}]
        self.cat_on = {}              # category -> bool
        self.cat_weight = {}          # category -> int
        self.session = None           # GameSession
        self.player_objs = []         # Player objects of the running game
        self.queue = []               # turn order
        self.last = None
        self.turn = None              # {"player", "category", "question"}
        self.language = None


# --------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------
class HomeScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="home", **kw)
        wrap = MaxWidth(padding=[dp(24)])
        col = VStack(spacing=dp(36))
        col.add_widget(WrapLabel(text="Truth or Dare", font_size=sp(46), bold=True,
                                 color=C_HOME, halign="center"))
        col.add_widget(RoundButton(text="START / NEW GAME", bg=C_START, height=dp(88),
                                   font_size=sp(22), radius=dp(24),
                                   on_release=lambda *_: app.start_pressed()))
        wrap.add_widget(col)
        self.add_widget(wrap)


class GameScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="game", **kw)
        self.app = app
        self.st = app.state
        self.holder = BoxLayout()
        self.add_widget(self.holder)
        self.show(self.st.phase)

    def show(self, phase):
        self.st.phase = phase
        self.holder.clear_widgets()
        getattr(self, "build_" + phase)()

    # ---------------- Phase 1: players ----------------
    def build_players(self):
        try:
            genders = options_of(Information.getGenders())
            sexes = options_of(Information.getSexualitys())
        except Exception as e:
            self.app.error("Could not load options", err(e))
            genders, sexes = [], []

        scroll, stack = make_page()
        stack.add_widget(page_title("Players", C_GAME))

        card = Card()
        card.add_widget(section_label("NAME"))
        self.name_box = InputBox(hint="Player name", accent=C_GAME)
        self.name_box.input.bind(on_text_validate=lambda *_: self.add_player())
        card.add_widget(self.name_box)
        card.add_widget(section_label("GENDER"))
        self.gender_chips = ChipGroup(genders, C_GAME, cols=2)
        card.add_widget(self.gender_chips)
        card.add_widget(section_label("SEXUALITY"))
        self.sex_chips = ChipGroup(sexes, C_GAME, cols=2)
        card.add_widget(self.sex_chips)
        card.add_widget(RoundButton(text="ADD PLAYER", bg=C_GAME, height=dp(54),
                                    on_release=lambda *_: self.add_player()))
        stack.add_widget(card)

        self.player_box = VStack()
        stack.add_widget(self.player_box)
        stack.add_widget(RoundButton(text="NEXT", bg=C_GAME, height=dp(60),
                                     on_release=lambda *_: self.players_next()))
        stack.add_widget(bottom_space())
        self.holder.add_widget(scroll)
        self.refresh_players()

    def refresh_players(self):
        box = self.player_box
        box.clear_widgets()
        players = self.st.players
        box.add_widget(section_label(f"PLAYERS ({len(players)})"))
        if not players:
            box.add_widget(WrapLabel(text="No players yet. Add at least two players.", color=MUTED))
        for i, p in enumerate(players):
            card = Card(auto=False, orientation="horizontal", size_hint_y=None,
                        height=dp(78), spacing=dp(10))
            left = BoxLayout(orientation="vertical")
            left.add_widget(FillLabel(text=p["name"], font_size=sp(19), bold=True))
            left.add_widget(FillLabel(text=f"{pretty(p['gender'])} \u00b7 {pretty(p['sexuality'])}",
                                      color=MUTED, font_size=sp(14)))
            card.add_widget(left)
            card.add_widget(RoundButton(
                text="REMOVE", bg=C_DELETE, size_hint=(None, None), width=dp(100), height=dp(44),
                font_size=sp(14), pos_hint={"center_y": 0.5},
                on_release=lambda *_, n=i: self.remove_player(n)))
            box.add_widget(card)

    def add_player(self):
        name = self.name_box.text.strip()
        if not name:
            return self.app.error("Name missing", "Please enter a player name.")
        if any(p["name"].lower() == name.lower() for p in self.st.players):
            return self.app.error("Name already used", f"There is already a player called \"{name}\".")
        gender, sex = self.gender_chips.selected, self.sex_chips.selected
        if not gender or not sex:
            return self.app.error("Options missing", "Gender / sexuality options could not be loaded.")
        self.st.players.append({"name": name, "gender": gender, "sexuality": sex})
        self.name_box.text = ""
        self.refresh_players()

    def remove_player(self, index):
        if 0 <= index < len(self.st.players):
            del self.st.players[index]
            self.refresh_players()

    def players_next(self):
        if len(self.st.players) < 2:
            return self.app.error("Not enough players", "Add at least two players to start.")
        self.show("categories")

    # ---------------- Phase 2: categories ----------------
    def build_categories(self):
        st = self.st
        try:
            cats = [c for c in Information.getCategorys() if c not in HIDDEN_CATEGORIES]
        except Exception as e:
            self.app.error("Could not load categories", err(e))
            cats = []
        for c in cats:
            st.cat_on.setdefault(c, True)
            st.cat_weight.setdefault(c, 5)
        self.cats = cats

        scroll, stack = make_page()
        stack.add_widget(page_title("Categories", C_GAME))
        stack.add_widget(WrapLabel(
            text="A higher weight makes a category appear more often. OFF or weight 0 = never.",
            color=MUTED, font_size=sp(14)))
        if not cats:
            stack.add_widget(WrapLabel(text="No categories found in the database.", color=MUTED))
        for c in cats:
            stack.add_widget(self.category_row(c))

        row = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(12))
        row.add_widget(RoundButton(text="BACK", bg=NEUTRAL, height=dp(60), size_hint_x=0.4,
                                   on_release=lambda *_: self.show("players")))
        row.add_widget(RoundButton(text="START GAME", bg=C_START, height=dp(60),
                                   on_release=lambda *_: self.start_game()))
        stack.add_widget(row)
        stack.add_widget(bottom_space())
        self.holder.add_widget(scroll)

    def category_row(self, c):
        st = self.st
        card = Card()
        top = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        name = FillLabel(text=pretty(c), font_size=sp(19), bold=True)
        value = FillLabel(text="", size_hint_x=None, width=dp(60), halign="right", color=C_GAME,
                          font_size=sp(18), bold=True)
        tog = TogglePill(accent=C_GAME, on=st.cat_on[c], size_hint=(None, None), width=dp(76),
                         height=dp(40), pos_hint={"center_y": 0.5})
        top.add_widget(name)
        top.add_widget(value)
        top.add_widget(tog)
        slider = Slider(min=0, max=10, step=1, value=st.cat_weight[c], size_hint_y=None,
                        height=dp(40), cursor_size=(dp(30), dp(30)), value_track=True,
                        value_track_color=C_GAME)

        def sync(*_):
            on = st.cat_on[c]
            st.cat_weight[c] = int(slider.value)
            slider.disabled = not on
            value.text = str(int(slider.value)) if on else "off"
            name.color = TEXT if on else MUTED

        def on_toggle(_i, val):
            st.cat_on[c] = val
            if val and slider.value == 0:
                slider.value = 5
            sync()

        slider.bind(value=sync)
        tog.bind(on=on_toggle)
        sync()
        card.add_widget(top)
        card.add_widget(slider)
        return card

    def start_game(self):
        st = self.st
        active = [c for c in self.cats if st.cat_on.get(c) and st.cat_weight.get(c, 0) > 0]
        if not active:
            return self.app.error("No category", "Activate at least one category with a weight above 0.")
        self.close_session()
        try:
            players = [Player(p["name"], p["gender"], p["sexuality"], []) for p in st.players]
            st.session = GameSession(players, active, [st.cat_weight[c] for c in active])
        except Exception as e:
            st.session = None
            return self.app.error(
                "Could not start the game",
                err(e) + "\n\nThis usually points to a bug in the game logic "
                         "(Player / GameSession constructor).")
        st.player_objs = players
        st.queue, st.last = [], None
        if self.advance():
            self.show("play")

    # ---------------- Phase 3: gameplay ----------------
    def advance(self):
        """Select next player + category. Returns True on success."""
        st = self.st
        try:
            if not st.queue:
                st.queue = list(st.player_objs)
                random.shuffle(st.queue)
                if len(st.queue) > 1 and st.queue[-1] is st.last:
                    st.queue[0], st.queue[-1] = st.queue[-1], st.queue[0]
            player = st.queue.pop()
            category = st.session.generateCategory()
        except Exception as e:
            self.app.error("Could not select the next round", err(e))
            return False
        st.last = player
        st.turn = {"player": player, "category": category, "question": None}
        return True

    def build_play(self):
        st = self.st
        turn = st.turn
        q = turn["question"]
        wrap = MaxWidth(anchor_y="center")
        col = BoxLayout(orientation="vertical", spacing=dp(12))

        # header: player + category (category is visible before TRUTH / DARE)
        head = Card(auto=False, orientation="horizontal", size_hint_y=None, height=dp(92))
        left = BoxLayout(orientation="vertical")
        left.add_widget(FillLabel(text="PLAYER", font_size=sp(12), bold=True, color=MUTED,
                                  size_hint_y=None, height=dp(18)))
        left.add_widget(FillLabel(text=turn["player"].Name, font_size=sp(26), bold=True))
        right = BoxLayout(orientation="vertical")
        right.add_widget(FillLabel(text="CATEGORY", font_size=sp(12), bold=True, color=MUTED,
                                   halign="right", size_hint_y=None, height=dp(18)))
        right.add_widget(FillLabel(text=pretty(turn["category"]), font_size=sp(26), bold=True,
                                   color=C_GAME, halign="right"))
        head.add_widget(left)
        head.add_widget(right)
        col.add_widget(head)

        # main card: the question is the center of the screen
        main = Card(auto=False, size_hint_y=1, padding=dp(18))
        if q is None:
            main.add_widget(FillLabel(
                text=f"{turn['player'].Name},\nTRUTH or DARE?", font_size=sp(30), bold=True,
                halign="center", shorten=False))
        else:
            main.add_widget(FillLabel(text=q.choice.upper(), font_size=sp(14), bold=True,
                                      color=C_GAME, size_hint_y=None, height=dp(22)))
            if getattr(q, "TowPlayer", False) and len(q.players) > 1:
                main.add_widget(FillLabel(text="  +  ".join(q.players), font_size=sp(16),
                                          color=MUTED, size_hint_y=None, height=dp(26)))
            sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
            lbl = Label(text=q.question, font_size=sp(26), color=TEXT, halign="center",
                        size_hint_y=None)
            lbl.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
            fit = lambda *_: setattr(lbl, "height", max(lbl.texture_size[1], sv.height))  # noqa: E731
            lbl.bind(texture_size=fit)
            sv.bind(height=fit)
            sv.add_widget(lbl)
            main.add_widget(sv)
        col.add_widget(main)

        # actions
        if q is None:
            row = BoxLayout(size_hint_y=None, height=dp(68), spacing=dp(12))
            row.add_widget(RoundButton(text="TRUTH", bg=C_GAME, height=dp(68), font_size=sp(20),
                                       on_release=lambda *_: self.choose("truth")))
            row.add_widget(RoundButton(text="DARE", bg=C_GAME, height=dp(68), font_size=sp(20),
                                       on_release=lambda *_: self.choose("dare")))
            col.add_widget(row)
            second = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(12))
            second.add_widget(RoundButton(text="SKIP", bg=NEUTRAL, height=dp(48),
                                          on_release=lambda *_: self.next_round()))
            second.add_widget(RoundButton(text="NEW GAME", bg=C_START, height=dp(48),
                                          on_release=lambda *_: self.confirm_new_game()))
            col.add_widget(second)
        else:
            col.add_widget(RoundButton(text="NEXT", bg=C_GAME, height=dp(68), font_size=sp(20),
                                       on_release=lambda *_: self.next_round()))
            col.add_widget(RoundButton(text="NEW GAME", bg=C_START, height=dp(48),
                                       on_release=lambda *_: self.confirm_new_game()))
        wrap.add_widget(col)
        self.holder.add_widget(wrap)

    def choose(self, choice):
        st = self.st
        turn = st.turn
        try:
            with time_limit(3.0):
                question = st.session.generateQuestion(turn["category"], choice, turn["player"])
            st.session.saveQuestion(question)
        except GenerationTimeout:
            return self.app.error(
                "No question found",
                f"No matching {choice} for category \"{pretty(turn['category'])}\" was found "
                "(empty table, everything already asked, or no eligible second player).\n\n"
                "Try the other option or skip to the next round.")
        except Exception as e:
            return self.app.error("Could not generate a question", err(e))
        turn["question"] = question
        self.show("play")

    def next_round(self):
        if self.advance():
            self.show("play")

    def confirm_new_game(self):
        self.app.confirm("Start a new game?", "The current game will be ended. "
                         "Your players and category settings are kept.", "NEW GAME", self.reset_game)

    def close_session(self):
        session = self.st.session
        self.st.session = None
        try:
            if session is not None:
                session.end()
        except Exception:
            pass

    def reset_game(self):
        self.close_session()
        self.st.turn = None
        self.st.queue, self.st.last = [], None
        self.show("players")


class CustomScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="custom", **kw)
        self.app = app
        self._cats = None
        self.q_box = None
        self.holder = BoxLayout()
        self.add_widget(self.holder)

    def on_pre_enter(self, *_):
        cats = self.load_categories()
        if cats != self._cats:
            self.build(cats)
        else:
            self.refresh_list()

    def load_categories(self):
        try:
            return [c for c in Information.getCategorys() if c not in HIDDEN_CATEGORIES]
        except Exception as e:
            self.app.error("Could not load categories", err(e))
            return []

    def build(self, cats):
        old_text = self.q_box.text if self.q_box is not None else ""
        self._cats = cats
        self.holder.clear_widgets()
        scroll, stack = make_page()
        stack.add_widget(page_title("Custom", C_CUSTOM))

        card = Card()
        card.add_widget(section_label("TYPE"))
        self.type_chips = ChipGroup(["truth", "dare"], C_CUSTOM, cols=2, label=lambda o: o.upper())
        card.add_widget(self.type_chips)
        card.add_widget(section_label("CATEGORY"))
        self.cat_chips = ChipGroup(cats, C_CUSTOM, cols=2)
        card.add_widget(self.cat_chips)
        if not cats:
            card.add_widget(WrapLabel(text="No categories available.", color=MUTED))
        card.add_widget(section_label("QUESTION / TASK"))
        self.q_box = InputBox(hint="Write it here. Use {p} for the second player.",
                              multiline=True, height=dp(120), accent=C_CUSTOM)
        self.q_box.text = old_text
        card.add_widget(self.q_box)
        row1, self.two_pill = toggle_row("Needs a second player", C_CUSTOM)
        row2, self.comp_pill = toggle_row("Respect compatibility", C_CUSTOM)
        self.comp_pill.disabled = True

        def on_two(_i, val):
            self.comp_pill.disabled = not val
            if not val:
                self.comp_pill.on = False

        self.two_pill.bind(on=on_two)
        card.add_widget(row1)
        card.add_widget(row2)
        card.add_widget(RoundButton(text="ADD QUESTION", bg=C_CUSTOM, height=dp(54),
                                    on_release=lambda *_: self.add_question()))
        stack.add_widget(card)

        self.list_box = VStack()
        stack.add_widget(self.list_box)
        stack.add_widget(bottom_space())
        self.holder.add_widget(scroll)
        self.refresh_list()

    def add_question(self):
        category = self.cat_chips.selected
        election = self.type_chips.selected
        text = " ".join(self.q_box.text.split())
        two = self.two_pill.on
        compatible = self.comp_pill.on and two
        if not category:
            return self.app.error("Category missing", "Please choose a category.")
        if not text:
            return self.app.error("Text missing", "Please write a question or task.")
        if two and "{p}" not in text:
            return self.app.error(
                "Second player missing",
                "A two-player question must contain {p} where the second player's name belongs, "
                "for example: \"Kiss {p} on the cheek.\"")
        try:
            CustomQuestions.createCustom(election, category, text, two, compatible)
        except Exception as e:
            return self.app.error("Could not save the question", err(e))
        self.q_box.text = ""
        self.two_pill.on = False
        self.refresh_list()

    def refresh_list(self):
        box = self.list_box
        box.clear_widgets()
        try:
            customs = CustomQuestions.getCustoms()
        except Exception as e:
            self.app.error("Could not load custom questions", err(e))
            customs = {}
        total = sum(len(v) for v in customs.values())
        box.add_widget(section_label(f"YOUR QUESTIONS ({total})"))
        if not total:
            box.add_widget(WrapLabel(text="Nothing here yet.", color=MUTED))
        # DB keys look like "truth_hot" / "dare_hot": group by category, tag with the type.
        grouped = {}
        for key, entries in customs.items():
            election, _, category = key.partition("_")
            if election not in ("truth", "dare") or not category:
                election, category = "", key
            for qid, text, two, comp in entries:
                grouped.setdefault(category, []).append((qid, election, text, two, comp))

        for category in sorted(grouped):
            box.add_widget(WrapLabel(text=pretty(category), font_size=sp(20), bold=True, color=C_CUSTOM))
            for qid, election, text, two, comp in sorted(grouped[category]):
                card = Card()
                card.add_widget(WrapLabel(text=text, font_size=sp(16)))
                row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
                tags = ([election.upper()] if election else []) + ["2 players" if two else "1 player"]
                if comp:
                    tags.append("compatibility")
                row.add_widget(FillLabel(text=" \u00b7 ".join(tags), color=MUTED, font_size=sp(13)))
                row.add_widget(RoundButton(
                    text="DELETE", bg=C_DELETE, size_hint=(None, None), width=dp(100), height=dp(44),
                    font_size=sp(14), pos_hint={"center_y": 0.5},
                    on_release=lambda *_, i=qid: self.delete(i)))
                card.add_widget(row)
                box.add_widget(card)

    def delete(self, qid):
        try:
            CustomQuestions.deleteCustom(qid)
        except Exception as e:
            self.app.error("Could not delete the question", err(e))
        self.refresh_list()


class SettingsScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="settings", **kw)
        self.app = app
        self.st = app.state
        try:
            options = list(QuestionLanguage.getOptions())
        except Exception as e:
            app.error("Could not load languages", err(e))
            options = []
        if self.st.language is None and options:
            self.st.language = options[0]

        scroll, stack = make_page()
        stack.add_widget(page_title("Settings", C_SETTINGS))
        card = Card()
        card.add_widget(section_label("QUESTION LANGUAGE"))
        card.add_widget(WrapLabel(
            text="Changes the language of the questions and tasks only. The app itself stays English.",
            color=MUTED, font_size=sp(14)))
        self.chips = ChipGroup(options, C_SETTINGS, selected=self.st.language, cols=2,
                               label=lambda o: o.upper())
        card.add_widget(self.chips)
        self.update_btn = RoundButton(text="UPDATE QUESTIONS", bg=C_SETTINGS, height=dp(54),
                                      on_release=lambda *_: self.run_update())
        card.add_widget(self.update_btn)
        self.status = WrapLabel(text="", color=MUTED, font_size=sp(14))
        card.add_widget(self.status)
        stack.add_widget(card)
        stack.add_widget(bottom_space())
        scroll_holder = BoxLayout()
        scroll_holder.add_widget(scroll)
        self.add_widget(scroll_holder)

    def run_update(self):
        lang = self.chips.selected
        if not lang:
            return self.app.error("No language", "No language options available.")
        if self.st.session is not None:
            return self.app.error(
                "Game running",
                "Updating the questions while a game is running is not possible. "
                "Finish the game first (Game tab -> NEW GAME).")
        previous = self.st.language
        self.status.text = f"Updating questions ({lang.upper()}) ... please wait."
        self.chips.set_disabled(True)
        self.update_btn.disabled = True

        def work():
            try:
                QuestionLanguage.updateLanguage(lang)
                error = None
            except Exception as e:  # noqa: BLE001
                error = e
            Clock.schedule_once(lambda _dt: done(error))

        def done(error):
            self.chips.set_disabled(False)
            self.update_btn.disabled = False
            if error is not None:
                self.chips.select(previous, notify=False)
                self.status.text = "Language was not changed."
                self.app.error("Could not change the language", err(error))
            else:
                self.st.language = lang
                self.status.text = f"Questions are now in {lang.upper()}."

        threading.Thread(target=work, daemon=True).start()


# --------------------------------------------------------------------------
# App
# --------------------------------------------------------------------------
TABS = [
    ("home", "HOME", "home", C_HOME),
    ("game", "GAME", "game", C_GAME),
    ("custom", "CUSTOM", "pencil", C_CUSTOM),
    ("settings", "SETTINGS", "gear", C_SETTINGS),
]


class TruthOrDareApp(App):
    title = "Truth or Dare"

    def build(self):
        Window.clearcolor = BG
        Window.softinput_mode = "below_target"
        self.state = State()

        # Creates / migrates the question DB (version check) before any screen reads it.
        self.startup_error = None
        try:
            init_game_data()
        except Exception as e:
            self.startup_error = err(e)

        root = BoxLayout(orientation="vertical")
        self.nav = NavBar(TABS, self.go_tab)
        self.sm = ScreenManager(transition=NoTransition())
        self.sm.add_widget(HomeScreen(self))
        self.sm.add_widget(GameScreen(self))
        self.sm.add_widget(CustomScreen(self))
        self.sm.add_widget(SettingsScreen(self))
        root.add_widget(self.nav)
        root.add_widget(self.sm)

        self.go_tab("home")
        Window.bind(on_keyboard=self._on_keyboard)
        if self.startup_error:
            Clock.schedule_once(
                lambda _dt: self.error("Database setup failed", self.startup_error), 0.2)
        return root

    def go_tab(self, key):
        self.sm.current = key
        self.nav.set_active(key)

    def start_pressed(self):
        # Running game -> shows it directly, otherwise the setup continues.
        self.go_tab("game")

    def _on_keyboard(self, _window, key, *_):
        if key == 27 and self.sm.current != "home":  # Android back button
            self.go_tab("home")
            return True
        return False

    # ---- dialogs ----
    def _dialog(self, title, text, buttons):
        view = ModalView(size_hint=(None, None), auto_dismiss=True, background="",
                         background_color=(0, 0, 0, 0), overlay_color=(0, 0, 0, 0.65))
        view.width = min(Window.width * 0.9, dp(440))
        card = Card(padding=dp(18), spacing=dp(14))
        card.add_widget(WrapLabel(text=title, font_size=sp(20), bold=True))
        card.add_widget(WrapLabel(text=text, font_size=sp(15), color=MUTED))
        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        for label, bg, callback in buttons:
            def handler(*_, cb=callback):
                view.dismiss()
                if cb:
                    cb()
            row.add_widget(RoundButton(text=label, bg=bg, height=dp(50), on_release=handler))
        card.add_widget(row)
        view.add_widget(card)
        card.bind(height=lambda _i, h: setattr(view, "height", h))
        view.height = card.height
        view.open()

    def error(self, title, text):
        self._dialog(title, text, [("OK", NEUTRAL, None)])

    def confirm(self, title, text, yes_label, on_yes):
        self._dialog(title, text, [("CANCEL", NEUTRAL, None), (yes_label, C_START, on_yes)])
