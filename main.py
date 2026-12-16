#!/usr/bin/env python3
import ctypes
import ctypes.util
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
import xml.etree.ElementTree as ET

# ==============================================================================
# CONFIGURATION & CONSTANTS
# ==============================================================================
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
KEY_TXT_PATH = os.path.join(APP_DIR, "configs", "tmdb_key.txt")
LIBRARY_PATH = os.path.join(APP_DIR, "library.json")
CACHE_DIR = os.path.join(APP_DIR, "cache")
INPUT_CONF_PATH = os.path.join(APP_DIR, "input.conf")
SPLASH_PATH = os.path.join(APP_DIR, "images", "system", "splash.jpg")
APP_VERSION = "v1.2.0"


SCREEN_W = 640
SCREEN_H = 480

THEME = {
    "bg": (11, 26, 51),          # #0b1a33 Deep Midnight Navy
    "panel": (18, 38, 79),       # #12264f Royal Navy (bars, cards, rows, dialogs)
    "panel_hi": (28, 56, 112),   # Slightly brighter navy for selected list rows
    "gold": (212, 175, 55),      # #d4af37 Classic Gold (highlights, headers, active buttons)
    "gold_soft": (235, 205, 105),
    "text": (244, 241, 232),     # #f4f1e8 Warm Off-White (primary text)
    "text_muted": (195, 192, 180),
}

VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".m4v", ".webm", ".ts", ".flv", ".wmv", ".m3u", ".m3u8"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

MEDIA_ROOTS = [
    "/mnt/mmc/ROMS/Videos",
    "/mnt/sdcard/ROMS/Videos",
]

BUTTON_TO_MPV_KEY = {
    "A": "GAMEPAD_ACTION_DOWN",
    "B": "GAMEPAD_ACTION_RIGHT",
    "X": "GAMEPAD_ACTION_LEFT",
    "Y": "GAMEPAD_ACTION_UP",
    "L1": "GAMEPAD_LEFT_SHOULDER",
    "R1": "GAMEPAD_RIGHT_SHOULDER",
    "L2": "GAMEPAD_LEFT_TRIGGER",
    "R2": "GAMEPAD_RIGHT_TRIGGER",
    "SELECT": "GAMEPAD_BACK",
    "START": "GAMEPAD_START",
    "DPAD_LEFT": "GAMEPAD_DPAD_LEFT",
    "DPAD_RIGHT": "GAMEPAD_DPAD_RIGHT",
    "DPAD_UP": "GAMEPAD_DPAD_UP",
    "DPAD_DOWN": "GAMEPAD_DPAD_DOWN",
}

DEFAULT_CONFIG = {
    "tmdb_api_key": "",
    "xmltv_url": "",
    "custom_mpv_mapped": False,
    "autoplay": False,
    "scrape_language": "auto",
    "scrape_folders": [],
    "mpv_bindings": {
        "A": "cycle pause",
        "B": "quit",
        "X": "cycle sub",
        "Y": "show-progress",
        "L1": "seek -60",
        "R1": "seek 60",
        "L2": "seek -10",
        "R2": "seek 10",
        "SELECT": "cycle audio",
        "START": "cycle pause",
        "DPAD_LEFT": "seek -10",
        "DPAD_RIGHT": "seek 10",
        "DPAD_UP": "add volume 5",
        "DPAD_DOWN": "add volume -5",
    },
}

# ==============================================================================
# NATIVE SDL2 / SDL2_IMAGE / SDL2_TTF CTYPES BINDINGS
# ==============================================================================
def _load_lib(names):
    for name in names:
        try:
            return ctypes.CDLL(name)
        except OSError:
            pass
    found = ctypes.util.find_library(names[0].replace("lib", "").split(".")[0])
    if found:
        return ctypes.CDLL(found)
    raise RuntimeError(f"Could not load any of: {names}")

sdl = _load_lib(["libSDL2-2.0.so.0", "libSDL2.so"])
sdl_img = _load_lib(["libSDL2_image-2.0.so.0", "libSDL2_image.so"])
sdl_ttf = _load_lib(["libSDL2_ttf-2.0.so.0", "libSDL2_ttf.so"])

SDL_INIT_VIDEO = 0x00000020
SDL_INIT_GAMECONTROLLER = 0x00002000
SDL_WINDOW_SHOWN = 0x00000004
SDL_WINDOW_FULLSCREEN = 0x00000001
SDL_RENDERER_ACCELERATED = 0x00000002
SDL_RENDERER_PRESENTVSYNC = 0x00000004
SDL_BLENDMODE_BLEND = 0x00000001

SDL_QUIT = 0x100
SDL_KEYDOWN = 0x300
SDL_CONTROLLERAXISMOTION = 0x650
SDL_CONTROLLERBUTTONDOWN = 0x651
SDL_CONTROLLERDEVICEADDED = 0x653

SDL_CONTROLLER_BUTTON_A = 0
SDL_CONTROLLER_BUTTON_B = 1
SDL_CONTROLLER_BUTTON_X = 2
SDL_CONTROLLER_BUTTON_Y = 3
SDL_CONTROLLER_BUTTON_BACK = 4
SDL_CONTROLLER_BUTTON_GUIDE = 5
SDL_CONTROLLER_BUTTON_START = 6
SDL_CONTROLLER_BUTTON_LEFTSTICK = 7
SDL_CONTROLLER_BUTTON_RIGHTSTICK = 8
SDL_CONTROLLER_BUTTON_LEFTSHOULDER = 9
SDL_CONTROLLER_BUTTON_RIGHTSHOULDER = 10
SDL_CONTROLLER_BUTTON_DPAD_UP = 11
SDL_CONTROLLER_BUTTON_DPAD_DOWN = 12
SDL_CONTROLLER_BUTTON_DPAD_LEFT = 13
SDL_CONTROLLER_BUTTON_DPAD_RIGHT = 14
SDL_CONTROLLER_AXIS_LEFTY = 1
SDL_CONTROLLER_AXIS_TRIGGERLEFT = 4
SDL_CONTROLLER_AXIS_TRIGGERRIGHT = 5
SDL_CONTROLLER_AXIS_TRIGGERLEFT = 4
SDL_CONTROLLER_AXIS_TRIGGERRIGHT = 5

class SDL_Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]

class SDL_Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_uint8), ("g", ctypes.c_uint8), ("b", ctypes.c_uint8), ("a", ctypes.c_uint8)]

class SDL_ControllerButtonEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
        ("button", ctypes.c_uint8),
        ("state", ctypes.c_uint8),
        ("padding1", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
    ]

class SDL_ControllerAxisEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
        ("axis", ctypes.c_uint8),
        ("padding1", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
        ("padding3", ctypes.c_uint8),
        ("value", ctypes.c_int16),
        ("padding4", ctypes.c_uint16),
    ]

class SDL_Keysym(ctypes.Structure):
    _fields_ = [
        ("scancode", ctypes.c_int),
        ("sym", ctypes.c_int32),
        ("mod", ctypes.c_uint16),
        ("unused", ctypes.c_uint32),
    ]

class SDL_KeyboardEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("windowID", ctypes.c_uint32),
        ("state", ctypes.c_uint8),
        ("repeat", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
        ("padding3", ctypes.c_uint8),
        ("keysym", SDL_Keysym),
    ]

class SDL_Event(ctypes.Union):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("key", SDL_KeyboardEvent),
        ("cbutton", SDL_ControllerButtonEvent),
        ("caxis", SDL_ControllerAxisEvent),
        ("padding", ctypes.c_uint8 * 56),
    ]

sdl.SDL_Init.argtypes = [ctypes.c_uint32]
sdl.SDL_Init.restype = ctypes.c_int
sdl.SDL_Quit.argtypes = []
sdl.SDL_ShowCursor.argtypes = [ctypes.c_int]
sdl.SDL_CreateWindow.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
sdl.SDL_CreateWindow.restype = ctypes.c_void_p
sdl.SDL_DestroyWindow.argtypes = [ctypes.c_void_p]
sdl.SDL_CreateRenderer.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32]
sdl.SDL_CreateRenderer.restype = ctypes.c_void_p
sdl.SDL_DestroyRenderer.argtypes = [ctypes.c_void_p]
sdl.SDL_SetRenderDrawBlendMode.argtypes = [ctypes.c_void_p, ctypes.c_int]
sdl.SDL_SetRenderDrawColor.argtypes = [ctypes.c_void_p, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8]
sdl.SDL_RenderClear.argtypes = [ctypes.c_void_p]
sdl.SDL_RenderFillRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(SDL_Rect)]
sdl.SDL_RenderDrawRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(SDL_Rect)]
sdl.SDL_RenderCopy.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(SDL_Rect), ctypes.POINTER(SDL_Rect)]
sdl.SDL_RenderPresent.argtypes = [ctypes.c_void_p]
sdl.SDL_CreateTextureFromSurface.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
sdl.SDL_CreateTextureFromSurface.restype = ctypes.c_void_p
sdl.SDL_QueryTexture.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
sdl.SDL_DestroyTexture.argtypes = [ctypes.c_void_p]
sdl.SDL_FreeSurface.argtypes = [ctypes.c_void_p]
sdl.SDL_LockSurface.argtypes = [ctypes.c_void_p]
sdl.SDL_LockSurface.restype = ctypes.c_int
sdl.SDL_UnlockSurface.argtypes = [ctypes.c_void_p]
sdl_img.IMG_Load.argtypes = [ctypes.c_char_p]
sdl_img.IMG_Load.restype = ctypes.c_void_p
sdl.SDL_PollEvent.argtypes = [ctypes.POINTER(SDL_Event)]
sdl.SDL_PollEvent.restype = ctypes.c_int
sdl.SDL_Delay.argtypes = [ctypes.c_uint32]
sdl.SDL_Delay.argtypes = [ctypes.c_uint32]
sdl.SDL_GetTicks.argtypes = []
sdl.SDL_GetTicks.restype = ctypes.c_uint32
sdl.SDL_NumJoysticks.restype = ctypes.c_int
sdl.SDL_IsGameController.argtypes = [ctypes.c_int]
sdl.SDL_IsGameController.restype = ctypes.c_int
sdl.SDL_GameControllerOpen.argtypes = [ctypes.c_int]
sdl.SDL_GameControllerOpen.restype = ctypes.c_void_p
sdl.SDL_GameControllerClose.argtypes = [ctypes.c_void_p]

sdl_img.IMG_Init.argtypes = [ctypes.c_int]
sdl_img.IMG_Init.restype = ctypes.c_int
sdl_img.IMG_LoadTexture.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
sdl_img.IMG_LoadTexture.restype = ctypes.c_void_p

sdl_ttf.TTF_Init.restype = ctypes.c_int
sdl_ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
sdl_ttf.TTF_OpenFont.restype = ctypes.c_void_p
sdl_ttf.TTF_RenderUTF8_Blended.argtypes = [ctypes.c_void_p, ctypes.c_char_p, SDL_Color]
sdl_ttf.TTF_RenderUTF8_Blended.restype = ctypes.c_void_p
sdl_ttf.TTF_SizeUTF8.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]

# ==============================================================================
# GRAPHICS & UI HELPER CLASS
# ==============================================================================
class UI:
    def __init__(self):
        self.window = None
        self.renderer = None
        self.controllers = []
        self.tex_cache = {}
        self.l2_held = False
        self.r2_held = False
        self.l2_held = False
        self.r2_held = False
        self.ly_dir = 0
        self.ly_next_tick = 0

        font_path = self._find_font()
        sdl_ttf.TTF_Init()
        self.font_lg = sdl_ttf.TTF_OpenFont(font_path.encode("utf-8"), 22)
        self.font_md = sdl_ttf.TTF_OpenFont(font_path.encode("utf-8"), 16)
        self.font_sm = sdl_ttf.TTF_OpenFont(font_path.encode("utf-8"), 13)
        self.init_video()

    def init_video(self):
        if self.window:
            return
        if sdl.SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMECONTROLLER) < 0:
            raise RuntimeError("SDL_Init failed")
        sdl_img.IMG_Init(1 | 2)
        sdl.SDL_ShowCursor(0)
        self.window = sdl.SDL_CreateWindow(
            b"MuxCine", 0, 0, SCREEN_W, SCREEN_H, SDL_WINDOW_SHOWN | SDL_WINDOW_FULLSCREEN
        )
        self.renderer = sdl.SDL_CreateRenderer(
            self.window, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC
        )
        sdl.SDL_SetRenderDrawBlendMode(self.renderer, SDL_BLENDMODE_BLEND)
        self._open_controllers()

    def suspend_video(self):
        """Releases display and controller handles so MPV has exclusive hardware access."""
        for tex in self.tex_cache.values():
            if tex:
                sdl.SDL_DestroyTexture(tex)
        self.tex_cache.clear()
        for ctrl in self.controllers:
            if ctrl:
                sdl.SDL_GameControllerClose(ctrl)
        self.controllers.clear()
        if self.renderer:
            sdl.SDL_DestroyRenderer(self.renderer)
            self.renderer = None
        if self.window:
            sdl.SDL_DestroyWindow(self.window)
            self.window = None
        sdl.SDL_Quit()

    def _find_font(self):
        candidates = [
            "/opt/muos/share/font/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/TTF/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        for root_dir in ("/opt/muos", "/usr/share/fonts"):
            if os.path.exists(root_dir):
                for r, _, files in os.walk(root_dir):
                    for f in files:
                        if f.lower().endswith(".ttf"):
                            return os.path.join(r, f)
        raise RuntimeError("No .ttf font found on device")

    def _open_controllers(self):
        for i in range(sdl.SDL_NumJoysticks()):
            if sdl.SDL_IsGameController(i):
                ctrl = sdl.SDL_GameControllerOpen(i)
                if ctrl:
                    self.controllers.append(ctrl)

    def clear(self, r=11, g=26, b=51):
        sdl.SDL_SetRenderDrawColor(self.renderer, r, g, b, 255)
        sdl.SDL_RenderClear(self.renderer)

    def fill_rect(self, x, y, w, h, r, g, b, a=255):
        sdl.SDL_SetRenderDrawColor(self.renderer, r, g, b, a)
        rect = SDL_Rect(int(x), int(y), int(w), int(h))
        sdl.SDL_RenderFillRect(self.renderer, ctypes.byref(rect))

    def draw_rect(self, x, y, w, h, r, g, b, a=255, thickness=2):
        sdl.SDL_SetRenderDrawColor(self.renderer, r, g, b, a)
        for i in range(thickness):
            rect = SDL_Rect(int(x + i), int(y + i), int(w - i * 2), int(h - i * 2))
            sdl.SDL_RenderDrawRect(self.renderer, ctypes.byref(rect))

    def text_width(self, font, text):
        if not text:
            return 0
        w = ctypes.c_int(0)
        h = ctypes.c_int(0)
        sdl_ttf.TTF_SizeUTF8(font, text.encode("utf-8", "ignore"), ctypes.byref(w), ctypes.byref(h))
        return w.value

    def draw_text(self, font, text, x, y, color=(244, 241, 232), max_w=None):
        if not text:
            return 0

        display = str(text)
        if max_w and self.text_width(font, display) > max_w:
            while len(display) > 1 and self.text_width(font, display + "...") > max_w:
                display = display[:-1]
            display += "..."

        col = SDL_Color(color[0], color[1], color[2], 255)
        surf = sdl_ttf.TTF_RenderUTF8_Blended(font, display.encode("utf-8", "ignore"), col)
        if not surf:
            return 0
        tex = sdl.SDL_CreateTextureFromSurface(self.renderer, surf)
        sdl.SDL_FreeSurface(surf)
        if not tex:
            return 0

        w = ctypes.c_int(0)
        h = ctypes.c_int(0)
        sdl.SDL_QueryTexture(tex, None, None, ctypes.byref(w), ctypes.byref(h))
        dst = SDL_Rect(int(x), int(y), w.value, h.value)
        sdl.SDL_RenderCopy(self.renderer, tex, None, ctypes.byref(dst))
        sdl.SDL_DestroyTexture(tex)
        return h.value

    def draw_wrapped(self, font, text, x, y, max_w, max_lines=6, line_h=19, color=(200, 208, 220), scroll_offset=0):
        words = (text or "No description available.").split()
        lines = []
        cur = ""
        for w in words:
            test = f"{cur} {w}".strip()
            if self.text_width(font, test) <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)

        total_lines = len(lines)
        start = max(0, min(scroll_offset, max(0, total_lines - max_lines)))
        visible_slice = lines[start : start + max_lines]

        for idx, line in enumerate(visible_slice):
            if idx == max_lines - 1 and (start + max_lines) < total_lines:
                while len(line) > 3 and self.text_width(font, line + "...") > max_w:
                    line = line[:-1]
                line += "..."
            self.draw_text(font, line, x, y + idx * line_h, color=color)

        return len(visible_slice), total_lines

    def draw_image(self, path, x, y, w, h, fit_aspect=False, align_left=False, fit_width=False):
        if not path or not os.path.exists(path):
            return 0
        if path not in self.tex_cache:
            tex = sdl_img.IMG_LoadTexture(self.renderer, path.encode("utf-8"))
            self.tex_cache[path] = tex
        tex = self.tex_cache.get(path)
        if not tex:
            return 0

        if fit_aspect or fit_width:
            iw = ctypes.c_int(0)
            ih = ctypes.c_int(0)
            sdl.SDL_QueryTexture(tex, None, None, ctypes.byref(iw), ctypes.byref(ih))
            if iw.value > 0 and ih.value > 0:
                if fit_width:
                    scale = w / iw.value
                    if h and (ih.value * scale) > h:
                        scale = h / ih.value
                else:
                    scale = min(w / iw.value, h / ih.value)
                dw = int(iw.value * scale)
                dh = int(ih.value * scale)
                dx = int(x) if (align_left or fit_width) else int(x + (w - dw) // 2)
                dy = int(y) if fit_width else int(y + (h - dh) // 2)
                dst = SDL_Rect(dx, dy, dw, dh)
                sdl.SDL_RenderCopy(self.renderer, tex, None, ctypes.byref(dst))
                return dh

        dst = SDL_Rect(int(x), int(y), int(w), int(h))
        sdl.SDL_RenderCopy(self.renderer, tex, None, ctypes.byref(dst))
        return int(h)

    def get_image_size(self, path):
        if not path or not os.path.exists(path):
            return 0, 0
        if path not in self.tex_cache:
            tex = sdl_img.IMG_LoadTexture(self.renderer, path.encode("utf-8"))
            self.tex_cache[path] = tex
        tex = self.tex_cache.get(path)
        if not tex:
            return 0, 0
        iw = ctypes.c_int(0)
        ih = ctypes.c_int(0)
        sdl.SDL_QueryTexture(tex, None, None, ctypes.byref(iw), ctypes.byref(ih))
        return iw.value, ih.value

    def present(self):
        sdl.SDL_RenderPresent(self.renderer)
        sdl.SDL_Delay(16)

    def poll_input(self):
        actions = []
        ev = SDL_Event()
        btn_map = {
            SDL_CONTROLLER_BUTTON_A: "A",
            SDL_CONTROLLER_BUTTON_B: "B",
            SDL_CONTROLLER_BUTTON_X: "X",
            SDL_CONTROLLER_BUTTON_Y: "Y",
            SDL_CONTROLLER_BUTTON_BACK: "SELECT",
            SDL_CONTROLLER_BUTTON_START: "START",
            SDL_CONTROLLER_BUTTON_LEFTSHOULDER: "L1",
            SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: "R1",
            SDL_CONTROLLER_BUTTON_DPAD_UP: "UP",
            SDL_CONTROLLER_BUTTON_DPAD_DOWN: "DOWN",
            SDL_CONTROLLER_BUTTON_DPAD_LEFT: "LEFT",
            SDL_CONTROLLER_BUTTON_DPAD_RIGHT: "RIGHT",
        }
        key_map = {
            1073741906: "UP",
            1073741905: "DOWN",
            1073741904: "LEFT",
            1073741903: "RIGHT",
            13: "A",
            27: "B",
            120: "X",
            121: "Y",
        }
        while sdl.SDL_PollEvent(ctypes.byref(ev)) != 0:
            if ev.type == SDL_QUIT:
                actions.append("QUIT")
            elif ev.type == SDL_CONTROLLERDEVICEADDED:
                self._open_controllers()
            elif ev.type == SDL_CONTROLLERBUTTONDOWN:
                mapped = btn_map.get(ev.cbutton.button)
                if mapped:
                    actions.append(mapped)
            elif ev.type == SDL_CONTROLLERAXISMOTION:
                if ev.caxis.axis == SDL_CONTROLLER_AXIS_LEFTY:
                    if ev.caxis.value < -14000:
                        if self.ly_dir != -1:
                            self.ly_dir = -1
                            self.ly_next_tick = sdl.SDL_GetTicks() + 300
                            actions.append("STICK_UP")
                    elif ev.caxis.value > 14000:
                        if self.ly_dir != 1:
                            self.ly_dir = 1
                            self.ly_next_tick = sdl.SDL_GetTicks() + 300
                            actions.append("STICK_DOWN")
                    elif abs(ev.caxis.value) < 8000:
                        self.ly_dir = 0
                elif ev.caxis.axis == SDL_CONTROLLER_AXIS_TRIGGERLEFT:
                    if ev.caxis.value > 16000 and not self.l2_held:
                        self.l2_held = True
                        actions.append("L2")
                    elif ev.caxis.value < 8000:
                        self.l2_held = False
                elif ev.caxis.axis == SDL_CONTROLLER_AXIS_TRIGGERRIGHT:
                    if ev.caxis.value > 16000 and not self.r2_held:
                        self.r2_held = True
                        actions.append("R2")
                    elif ev.caxis.value < 8000:
                        self.r2_held = False
            elif ev.type == SDL_KEYDOWN:
                mapped = key_map.get(ev.key.keysym.sym)
                if mapped:
                    actions.append(mapped)
        if self.ly_dir != 0:
            now_tick = sdl.SDL_GetTicks()
            if now_tick >= self.ly_next_tick:
                self.ly_next_tick = now_tick + 140
                actions.append("STICK_UP" if self.ly_dir == -1 else "STICK_DOWN")
        return actions

        return actions

    def cleanup(self):
        self.suspend_video()

# ==============================================================================
# DATA, SCRAPER & MPV HELPERS
# ==============================================================================
def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    err_msg = ""

    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "rb") as fb:
                raw = fb.read().decode("utf-8-sig", errors="replace")
            raw = raw.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
            data = json.loads(raw)
            if isinstance(data, dict):
                if "controls" in data and "mpv_bindings" not in data:
                    data["mpv_bindings"] = data["controls"]
                cfg.update(data)
        except Exception as e:
            err_msg = f"config.json error: {e}"

    cfg["tmdb_api_key"] = str(cfg.get("tmdb_api_key", "")).strip()

    if os.path.exists(KEY_TXT_PATH):
        try:
            with open(KEY_TXT_PATH, "rb") as fb:
                raw_txt = fb.read().decode("utf-8-sig", errors="ignore").strip()
            txt_key = raw_txt.splitlines()[0].strip() if raw_txt else ""
            if txt_key and txt_key != cfg["tmdb_api_key"]:
                cfg["tmdb_api_key"] = txt_key
                save_json(CONFIG_PATH, cfg)
                err_msg = ""
        except Exception as e:
            err_msg = f"tmdb_key.txt error: {e}"

    return cfg, err_msg

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "rb") as fb:
                raw = fb.read().decode("utf-8-sig", errors="replace")
            return json.loads(raw)
        except Exception:
            pass
    return json.loads(json.dumps(default))

def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        
WATCH_LATER_DIR = "/mnt/mmc/MUOS/mpv/watch_later"

def ensure_watch_later_dir():
    os.makedirs(WATCH_LATER_DIR, exist_ok=True)
    
MPV_CUSTOM_DIR = os.path.join(APP_DIR, "configs", "mpv_buttons")
MPV_BACKUP_DIR = os.path.join(APP_DIR, "configs", "mpv_backup")

MPV_DEST_FILES = {
    "ext-mpv.sh": "/opt/muos/script/launch/ext-mpv.sh",
    "ext-mpv-general.gptk": "/opt/muos/share/emulator/gptokeyb/ext-mpv-general.gptk",
    "input.conf": "/mnt/mmc/MUOS/mpv/input.conf",
    "mpv.conf": "/mnt/mmc/MUOS/mpv/mpv.conf",
}

def apply_mpv_button_mapping():
    """Backs up existing MuOS MPV configs (once) and copies custom configs from configs/mpv_buttons."""
    if not os.path.isdir(MPV_CUSTOM_DIR):
        raise RuntimeError("Folder configs/mpv_buttons not found.")

    os.makedirs(MPV_BACKUP_DIR, exist_ok=True)
    copied = 0
    for fname, dest in MPV_DEST_FILES.items():
        src = os.path.join(MPV_CUSTOM_DIR, fname)
        if not os.path.isfile(src):
            continue
        # Back up original MuOS file if not already backed up
        bak = os.path.join(MPV_BACKUP_DIR, fname)
        if os.path.exists(dest) and not os.path.exists(bak):
            shutil.copy2(dest, bak)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(src, dest)
        if fname.endswith(".sh"):
            os.chmod(dest, 0o755)
        copied += 1

    if copied == 0:
        raise RuntimeError("No matching MPV config files found in configs/mpv_buttons.")
    return copied

def restore_mpv_button_mapping():
    """Restores backed-up MuOS MPV configs from configs/mpv_backup."""
    if not os.path.isdir(MPV_BACKUP_DIR):
        raise RuntimeError("No MPV backup found.")
    restored = 0
    for fname, dest in MPV_DEST_FILES.items():
        bak = os.path.join(MPV_BACKUP_DIR, fname)
        if os.path.isfile(bak):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(bak, dest)
            if fname.endswith(".sh"):
                os.chmod(dest, 0o755)
            restored += 1
    if restored == 0:
        raise RuntimeError("Backup folder is empty.")
    return restored

_BAT_CAP_PATH = None

def get_status_bar_text():
    """Returns formatted '97% 10:29AM' string from sysfs battery capacity and system clock."""
    global _BAT_CAP_PATH
    if _BAT_CAP_PATH is None:
        _BAT_CAP_PATH = ""
        ps_dir = "/sys/class/power_supply"
        if os.path.isdir(ps_dir):
            for name in sorted(os.listdir(ps_dir)):
                cap_file = os.path.join(ps_dir, name, "capacity")
                if os.path.isfile(cap_file):
                    _BAT_CAP_PATH = cap_file
                    break

    bat_str = ""
    if _BAT_CAP_PATH:
        try:
            with open(_BAT_CAP_PATH, "r", encoding="utf-8") as f:
                pct = f.read().strip()
            if pct.isdigit():
                bat_str = f"{pct}% "
        except Exception:
            pass

    time_str = datetime.now().strftime("%I:%M%p").lstrip("0")
    return f"{bat_str}{time_str}"

def get_watch_later_path(video_path):
    md5_name = hashlib.md5(video_path.encode("utf-8")).hexdigest().upper()
    return os.path.join(WATCH_LATER_DIR, md5_name)

def get_watch_status(video_path, library):
    """Returns 'in_progress', 'watched', or None."""
    wl_path = get_watch_later_path(video_path)
    if os.path.exists(wl_path):
        try:
            with open(wl_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("start="):
                        pos = float(line.split("=", 1)[1].strip())
                        if pos > 5.0:
                            return "in_progress"
        except Exception:
            return "in_progress"
    if library.get(video_path, {}).get("watched"):
        return "watched"
    return None

def update_watch_status_after_play(video_path, library):
    """Marks video in-progress if watch_later exists, or watched if cleared on completion."""
    wl_path = get_watch_later_path(video_path)
    entry = library.setdefault(video_path, {})
    entry["watched"] = not os.path.exists(wl_path)
    save_json(LIBRARY_PATH, library)
    
def toggle_watched_status(video_path, library):
    """Toggles a video between Watched and Unwatched (also clearing watch_later if present)."""
    wl_path = get_watch_later_path(video_path)
    if os.path.exists(wl_path):
        try:
            os.remove(wl_path)
        except OSError:
            pass
    entry = library.setdefault(video_path, {})
    new_state = not bool(entry.get("watched"))
    entry["watched"] = new_state
    save_json(LIBRARY_PATH, library)
    return "Watched" if new_state else "Unwatched"
    
SCRAPABLE_NAMES = {
    "movies", "shows", "cartoons", "anime", "documentaries",
    "programas", "comicas", "peliculas",
}

def is_scrapable_path(path):
    """Returns True if path is a root scrapable folder or inside one."""
    norm = os.path.normpath(path)
    for root in MEDIA_ROOTS:
        r_norm = os.path.normpath(root)
        if norm.startswith(r_norm + os.sep):
            rel = norm[len(r_norm) + 1:]
            top_folder = rel.split(os.sep)[0].lower()
            return top_folder in SCRAPABLE_NAMES
    return False

def folder_has_media(folder_path):

    """Returns True if folder_path (or any subfolder) contains at least one video or .xml file."""
    if os.path.basename(folder_path).lower() == "livetv":
        return True
    try:
        for root, _, files in os.walk(folder_path):
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in VIDEO_EXTS or ext == ".xml":
                    return True
    except OSError:
        pass
    return False
    
def cleanup_orphaned_library(library):
    """Removes library entries whose media paths no longer exist and deletes unused cache images."""
    removed_entries = 0
    for path in list(library.keys()):
        if not os.path.exists(path):
            del library[path]
            removed_entries += 1

    used_posters = set()
    for meta in library.values():
        if isinstance(meta, dict):
            if meta.get("poster"):
                used_posters.add(os.path.normpath(meta["poster"]))
            if meta.get("logo"):
                used_posters.add(os.path.normpath(meta["logo"]))

    removed_images = 0
    if os.path.isdir(CACHE_DIR):
        for fname in os.listdir(CACHE_DIR):
            fpath = os.path.normpath(os.path.join(CACHE_DIR, fname))
            if os.path.isfile(fpath) and fpath not in used_posters:
                try:
                    os.remove(fpath)
                    removed_images += 1
                except OSError:
                    pass

    save_json(LIBRARY_PATH, library)
    return removed_entries, removed_images

def clear_item_metadata(target_path, library, ui):
    """Deletes scraped metadata and cached poster for a specific item (and children if a folder)."""
    norm_target = os.path.normpath(target_path)
    to_remove = []
    for path in list(library.keys()):
        p_norm = os.path.normpath(path)
        if p_norm == norm_target or p_norm.startswith(norm_target + os.sep):
            to_remove.append(path)

    for path in to_remove:
        poster = library[path].get("poster")
        if poster and os.path.normpath(poster).startswith(os.path.normpath(CACHE_DIR) + os.sep):
            if poster in ui.tex_cache:
                sdl.SDL_DestroyTexture(ui.tex_cache.pop(poster))
            if os.path.exists(poster):
                try:
                    os.remove(poster)
                except OSError:
                    pass
        del library[path]

    save_json(LIBRARY_PATH, library)
    return len(to_remove)

def delete_media_file(file_path, library, ui):
    """Permanently deletes a media file from the SD card and cleans up its metadata and watch_later state."""
    if not os.path.isfile(file_path):
        raise RuntimeError("File does not exist.")

    # 1. Clear Windows/FAT Read-Only (0x01) and System (0x04) attributes via Linux FAT_IOCTL_SET_ATTRIBUTES
    try:
        import fcntl
        import struct
        FAT_IOCTL_GET_ATTRIBUTES = 0x80047210
        FAT_IOCTL_SET_ATTRIBUTES = 0x40047211
        fd = os.open(file_path, os.O_RDONLY)
        try:
            buf = fcntl.ioctl(fd, FAT_IOCTL_GET_ATTRIBUTES, struct.pack("<I", 0))
            attrs = struct.unpack("<I", buf)[0]
            new_attrs = attrs & ~0x07  # Clear Read-Only, Hidden, System bits
            if new_attrs != attrs:
                fcntl.ioctl(fd, FAT_IOCTL_SET_ATTRIBUTES, struct.pack("<I", new_attrs))
        finally:
            os.close(fd)
    except Exception:
        pass

    # 2. Clear Linux immutable/append-only attributes & chmod if supported
    subprocess.run(["chattr", "-i", "-a", file_path], capture_output=True, check=False)
    try:
        os.chmod(file_path, 0o777)
    except OSError:
        pass

    # 3. Delete file
    try:
        os.remove(file_path)
    except OSError as e:
        res = subprocess.run(["rm", "-f", file_path], capture_output=True, text=True, check=False)
        if os.path.exists(file_path):
            # Gather mount info to show why the kernel blocked deletion
            mnt_info = ""
            try:
                with open("/proc/mounts", "r", encoding="utf-8") as mf:
                    for line in mf:
                        if "/mnt/" in line:
                            mnt_info += line.strip() + " | "
            except Exception:
                pass
            detail = res.stderr.strip() or str(e)
            print(f"DELETE FAILED: path={file_path} err={detail} mounts={mnt_info}")
            raise RuntimeError(f"{detail}")

    # 4. Remove any MPV watch_later file for this video
    wl_path = get_watch_later_path(file_path)
    if os.path.exists(wl_path):
        try:
            os.remove(wl_path)
        except OSError:
            pass

    # 5. Clean up scraped metadata & cached poster if present
    clear_item_metadata(file_path, library, ui)

def _parse_xmltv_time(ts_str):
    """Parses XMLTV timestamp 'YYYYMMDDHHMMSS [+/-HHMM]' into a timezone-aware datetime."""
    if not ts_str:
        return None
    parts = ts_str.strip().split()
    dt_part = parts[0][:14]
    try:
        dt = datetime.strptime(dt_part, "%Y%m%d%H%M%S")
    except ValueError:
        return None
    if len(parts) > 1 and len(parts[1]) == 5 and parts[1][0] in ("+", "-"):
        sign = 1 if parts[1][0] == "+" else -1
        hh = int(parts[1][1:3])
        mm = int(parts[1][3:5])
        tz = timezone(timedelta(hours=sign * hh, minutes=sign * mm))
        return dt.replace(tzinfo=tz)
    return dt.astimezone()

def _load_xml_sources(livetv_folder, xmltv_source):
    """Collects parsed ElementTree roots from xmltv_source, any .txt/.url links, and all .xml files in LiveTV."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    roots = []
    sources = []

    if xmltv_source:
        sources.append(("primary", xmltv_source.strip()))

    if os.path.isdir(livetv_folder):
        for fn in sorted(os.listdir(livetv_folder)):
            full = os.path.join(livetv_folder, fn)
            ext = os.path.splitext(fn)[1].lower()
            if ext == ".xml":
                sources.append((fn, full))
            elif ext in {".txt", ".url"}:
                try:
                    with open(full, "r", encoding="utf-8", errors="ignore") as f:
                        url_line = f.readline().strip()
                    if url_line and url_line != xmltv_source:
                        sources.append((fn, url_line))
                except OSError:
                    pass

    seen_targets = set()
    for label, src in sources:
        if not src or src in seen_targets:
            continue
        seen_targets.add(src)
        xml_bytes = None
        cache_key = hashlib.md5(src.encode("utf-8")).hexdigest()[:12]
        cached_xml = os.path.join(CACHE_DIR, f"xmltv_{cache_key}.xml")

        if os.path.isfile(src):
            try:
                with open(src, "rb") as f:
                    xml_bytes = f.read()
            except OSError:
                pass
        else:
            try:
                req = urllib.request.Request(src, headers={"User-Agent": "MuxCine/1.2"})
                with urllib.request.urlopen(req, timeout=6) as resp:
                    xml_bytes = resp.read()
                with open(cached_xml, "wb") as f:
                    f.write(xml_bytes)
            except Exception as e:
                print(f"XMLTV fetch failed for {label} ({e}), checking cache...")
                if os.path.exists(cached_xml):
                    try:
                        with open(cached_xml, "rb") as f:
                            xml_bytes = f.read()
                    except OSError:
                        pass

        if xml_bytes:
            try:
                roots.append(ET.fromstring(xml_bytes))
            except ET.ParseError as e:
                print(f"XMLTV parse error in {label}: {e}")

    return roots

def fetch_and_load_xmltv(livetv_folder, xmltv_source):
    """Fetches and merges all XMLTV guides in LiveTV and filters strictly to local .m3u/.m3u8 files."""
    m3u_map = {}
    if os.path.isdir(livetv_folder):
        for f in sorted(os.listdir(livetv_folder)):
            stem, ext = os.path.splitext(f)
            if ext.lower() in {".m3u", ".m3u8"}:
                m3u_map[stem.lower().strip()] = (stem, os.path.join(livetv_folder, f))

    if not m3u_map:
        raise RuntimeError("No .m3u or .m3u8 channels found in LiveTV.")

    roots = _load_xml_sources(livetv_folder, xmltv_source)

    # No XMLTV available: return only local .m3u channels with has_guide=False
    if not roots:
        return [
            {
                "id": stem,
                "name": stem,
                "m3u_path": m_path,
                "programmes": [],
                "has_guide": False,
            }
            for _, (stem, m_path) in sorted(m3u_map.items())
        ]

    channels_by_m3u = {}
    channel_order = []

    for root in roots:
        local_cid_to_m3u = {}

        for ch in root.findall("channel"):
            cid = ch.attrib.get("id", "")
            names = [dn.text.strip() for dn in ch.findall("display-name") if dn.text and dn.text.strip()]
            cname = names[0] if names else cid or "Unknown Channel"

            matched_m3u = None
            for candidate in names + [cid]:
                key = candidate.lower().strip()
                if key in m3u_map:
                    matched_m3u = m3u_map[key][1]
                    break
            if not matched_m3u:
                for stem_key, (_, m_path) in m3u_map.items():
                    if any(stem_key in n.lower() or n.lower() in stem_key for n in names):
                        matched_m3u = m_path
                        break

            if not matched_m3u:
                continue

            local_cid_to_m3u[cid] = matched_m3u
            if matched_m3u not in channels_by_m3u:
                channels_by_m3u[matched_m3u] = {
                    "id": cid,
                    "name": cname,
                    "m3u_path": matched_m3u,
                    "programmes": [],
                    "has_guide": True,
                }
                channel_order.append(matched_m3u)

        for prog in root.findall("programme"):
            cid = prog.attrib.get("channel", "")
            m_path = local_cid_to_m3u.get(cid)
            if not m_path:
                continue
            start_dt = _parse_xmltv_time(prog.attrib.get("start", ""))
            stop_dt = _parse_xmltv_time(prog.attrib.get("stop", ""))
            title_el = prog.find("title")
            channels_by_m3u[m_path]["programmes"].append({
                "start": start_dt,
                "stop": stop_dt,
                "title": (title_el.text or "Untitled").strip() if title_el is not None else "Untitled",
            })

    result = []
    for m_path in channel_order:
        ch_data = channels_by_m3u[m_path]
        ch_data["programmes"].sort(key=lambda p: p["start"] or datetime.min.replace(tzinfo=timezone.utc))
        result.append(ch_data)

    # Include any remaining local .m3u files that weren't listed in any XMLTV file
    for _, (stem, m_path) in sorted(m3u_map.items()):
        if m_path not in channels_by_m3u:
            result.append({
                "id": stem,
                "name": stem,
                "m3u_path": m_path,
                "programmes": [],
                "has_guide": True,
            })

    return result

def write_mpv_input_conf(bindings):
    lines = ["# Auto-generated by MuxCine"]
    for btn, cmd in bindings.items():
        mpv_key = BUTTON_TO_MPV_KEY.get(btn)
        if mpv_key and cmd:
            lines.append(f"{mpv_key} {cmd}")
    lines.append('a no-osd cycle-values video-aspect-override "4:3" "-1" ; show-text "Aspect: ${video-aspect-override}"')
    with open(INPUT_CONF_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

def find_folder_image(folder_path):
    if not os.path.isdir(folder_path):
        return None
    for preferred in ("poster.jpg", "poster.png", "folder.jpg", "folder.png", "cover.jpg", "cover.png"):
        p = os.path.join(folder_path, preferred)
        if os.path.exists(p):
            return p
    for name in sorted(os.listdir(folder_path)):
        if os.path.splitext(name)[1].lower() in IMAGE_EXTS:
            return os.path.join(folder_path, name)
    return None

def clean_title_and_year(filename, is_dir=False):
    if is_dir:
        stem = filename
    else:
        base, ext = os.path.splitext(filename)
        stem = base if ext.lower() in VIDEO_EXTS else filename
    m_year = re.search(r"[\(\[\.\s](19\d{2}|20\d{2})[\)\]\.\s]?", stem)
    year = m_year.group(1) if m_year else ""
    title = stem[: m_year.start()] if m_year else stem
    # Convert underscores and separator dots to spaces, while preserving acronyms like M.A.S.K.
    title = title.replace("_", " ")
    title = re.sub(r"(?<!\b[A-Za-z])\.(?![A-Za-z]\b)", " ", title)
    title = re.sub(r"\s+", " ", title).strip(" -_")
    return title or stem, year

def parse_season_ep(filename):
    m = re.search(r"[Ss](\d{1,2})[Ee](\d{1,3})", filename)
    if m:
        return int(m.group(1)), int(m.group(2))
    m2 = re.search(r"(\d{1,2})x(\d{1,3})", filename)
    if m2:
        return int(m2.group(1)), int(m2.group(2))
    m3 = re.search(r"(?:^|[\s\.\-_])(?:[Ee][Pp]?|Episode\s*)(\d{1,3})(?:[\s\.\-_]|$)", os.path.splitext(filename)[0])
    if m3:
        return None, int(m3.group(1))
    return None, None

def tmdb_get(endpoint, api_key, params=None, lang=None):
    params = dict(params or {})
    if lang and "language" not in params:
        params["language"] = lang
    headers = {"User-Agent": "MuxCine/1.0"}
    if len(api_key) > 40 or api_key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        params["api_key"] = api_key
    base_url = "https://" + "api.themoviedb.org" + "/3"
    url = f"{base_url}{endpoint}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))

SCRAPE_LANGUAGES = [
    ("auto", "Auto-Detect (Match Title)"),
    ("en-US", "English (en-US)"),
    ("es-MX", "Español - Latinoamérica (es-MX)"),
    ("es-ES", "Español - España (es-ES)"),
    ("pt-BR", "Português - Brasil (pt-BR)"),
    ("fr-FR", "Français (fr-FR)"),
    ("de-DE", "Deutsch (de-DE)"),
    ("it-IT", "Italiano (it-IT)"),
    ("ja-JP", "日本語 (ja-JP)"),
    ("ko-KR", "한국어 (ko-KR)"),
]

def _norm_title(s):
    return "".join(ch.lower() for ch in (s or "") if ch.isalnum())

def detect_preferred_lang(local_title, item, api_key, media_type="tv", configured_lang="auto"):
    """Returns explicit configured_lang if set, otherwise auto-detects matching TMDB translation."""
    if configured_lang and configured_lang != "auto":
        return configured_lang

    loc_norm = _norm_title(local_title)
    if not loc_norm:
        return None

    en_title = item.get("name" if media_type == "tv" else "title", "")
    if _norm_title(en_title) == loc_norm:
        return None

    orig_lang = item.get("original_language", "")
    orig_title = item.get("original_name" if media_type == "tv" else "original_title", "")
    if orig_lang and orig_lang != "en" and _norm_title(orig_title) == loc_norm:
        return orig_lang

    try:
        trans_data = tmdb_get(f"/{media_type}/{item['id']}/translations", api_key)
        matches = []
        for tr in trans_data.get("translations", []):
            iso = tr.get("iso_639_1")
            data = tr.get("data") or {}
            tr_title = data.get("name" if media_type == "tv" else "title", "")
            if iso and iso != "en" and _norm_title(tr_title) == loc_norm:
                matches.append(iso)
        if orig_lang in matches:
            return orig_lang
        if "es" in matches:
            return "es"
        if matches:
            return matches[0]
    except Exception:
        pass

    return None

class _SDL_Surface_Header(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_uint32),
        ("format", ctypes.c_void_p),
        ("w", ctypes.c_int),
        ("h", ctypes.c_int),
        ("pitch", ctypes.c_int),
        ("pixels", ctypes.c_void_p),
    ]

def trim_transparent_png(png_path):
    """Uses SDL2_image to trim empty transparent margins from any PNG format (including interlaced)."""
    surf_ptr = sdl_img.IMG_Load(png_path.encode("utf-8"))
    if not surf_ptr:
        return
    try:
        surf = ctypes.cast(surf_ptr, ctypes.POINTER(_SDL_Surface_Header)).contents
        w, h, pitch = surf.w, surf.h, surf.pitch
        if w <= 0 or h <= 0 or not surf.pixels:
            return
        bpp = pitch // w
        if bpp != 4:
            return

        sdl.SDL_LockSurface(surf_ptr)
        try:
            buf = (ctypes.c_uint8 * (h * pitch)).from_address(surf.pixels)
            min_x, min_y, max_x, max_y = w, h, -1, -1
            for y in range(h):
                row_off = y * pitch
                for x in range(w):
                    if buf[row_off + x * 4 + 3] > 10:
                        if x < min_x: min_x = x
                        if x > max_x: max_x = x
                        if y < min_y: min_y = y
                        if y > max_y: max_y = y
        finally:
            sdl.SDL_UnlockSurface(surf_ptr)

        if max_x < min_x or max_y < min_y:
            return
        if min_x == 0 and min_y == 0 and max_x == w - 1 and max_y == h - 1:
            return

        import struct, zlib
        nw, nh = max_x - min_x + 1, max_y - min_y + 1
        sdl.SDL_LockSurface(surf_ptr)
        try:
            buf = (ctypes.c_uint8 * (h * pitch)).from_address(surf.pixels)
            raw_rows = bytearray()
            for y in range(min_y, max_y + 1):
                raw_rows.append(0)
                start = y * pitch + min_x * 4
                end = y * pitch + (max_x + 1) * 4
                raw_rows.extend(buf[start:end])
        finally:
            sdl.SDL_UnlockSurface(surf_ptr)

        def _chunk(ct, cd):
            return struct.pack(">I", len(cd)) + ct + cd + struct.pack(">I", zlib.crc32(ct + cd) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", nw, nh, 8, 6, 0, 0, 0)
        out = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw_rows), 6)) + _chunk(b"IEND", b"")
        with open(png_path, "wb") as f:
            f.write(out)
    finally:
        sdl.SDL_FreeSurface(surf_ptr)

def download_image(img_path, local_dest, size="w342", force=False):
    if not img_path:
        return None
    if os.path.exists(local_dest) and not force:
        if local_dest.lower().endswith(".png"):
            trim_transparent_png(local_dest)
        return local_dest
    os.makedirs(os.path.dirname(local_dest), exist_ok=True)
    url = "https://" + "image.tmdb.org" + "/t/p/" + f"{size}{img_path}"
    try:
        urllib.request.urlretrieve(url, local_dest)
        if local_dest.lower().endswith(".png"):
            trim_transparent_png(local_dest)
        return local_dest
    except Exception:
        return None

def download_image(img_path, local_dest, size="w342", force=False):
    if not img_path:
        return None
    if os.path.exists(local_dest) and not force:
        return local_dest
    os.makedirs(os.path.dirname(local_dest), exist_ok=True)
    url = f"https://image.tmdb.org/t/p/{size}{img_path}"
    try:
        urllib.request.urlretrieve(url, local_dest)
        return local_dest
    except Exception:
        return None

def is_tv_show_folder(folder_path):
    for entry in os.listdir(folder_path):
        sub = os.path.join(folder_path, entry)
        if os.path.isdir(sub) and re.search(r"season|specials|^s\d+", entry, re.I):
            return True
    return False

def _count_scrape_items(targets):
    """Counts total episodes and movie files across selected folders for the progress bar."""
    total = 0
    for root_folder in targets:
        if not os.path.isdir(root_folder):
            continue
        root_lower = os.path.basename(root_folder).lower()
        is_shows_root = root_lower in {"shows", "cartoons", "anime", "programas", "comicas"}
        for entry in sorted(os.listdir(root_folder)):
            full_path = os.path.join(root_folder, entry)
            if os.path.isdir(full_path) and (is_shows_root or is_tv_show_folder(full_path)):
                for s_entry in sorted(os.listdir(full_path)):
                    s_path = os.path.join(full_path, s_entry)
                    if os.path.isdir(s_path):
                        for ep_file in os.listdir(s_path):
                            if os.path.splitext(ep_file)[1].lower() in VIDEO_EXTS:
                                total += 1
            else:
                if os.path.isfile(full_path) and os.path.splitext(entry)[1].lower() in VIDEO_EXTS:
                    total += 1
                elif os.path.isdir(full_path):
                    if any(os.path.splitext(f)[1].lower() in VIDEO_EXTS for f in os.listdir(full_path)):
                        total += 1
    return max(1, total)

def _render_scrape_progress(ui, folder_name, breadcrumb, done, total, scraped_count, lang_label=""):
    """Draws the 640x480 scraping progress screen with progress bar and Stop Scraping button."""
    ui.clear()
    ui.fill_rect(0, 0, SCREEN_W, 42, *THEME["panel"])
    ui.draw_text(ui.font_lg, "Scraping TMDB Metadata...", 16, 9, color=THEME["gold"], max_w=420)
    status_txt = get_status_bar_text()
    hw = ui.text_width(ui.font_md, status_txt)
    ui.draw_text(ui.font_md, status_txt, SCREEN_W - hw - 16, 12, color=THEME["text"])

    ui.draw_text(ui.font_md, f"Folder: {folder_name}", 24, 62, color=THEME["text_muted"], max_w=SCREEN_W - 48)
    if lang_label:
        ui.draw_text(ui.font_md, f"Language: {lang_label}", 24, 86, color=THEME["gold_soft"], max_w=SCREEN_W - 48)
    ui.draw_text(ui.font_md, breadcrumb, 24, 114, color=THEME["text"], max_w=SCREEN_W - 48)

    # Progress Bar
    bx, by, bw, bh = 24, 156, SCREEN_W - 48, 34
    ui.fill_rect(bx, by, bw, bh, *THEME["panel"])
    ui.draw_rect(bx, by, bw, bh, *THEME["gold"], thickness=2)

    ratio = min(1.0, max(0.0, done / max(1, total)))
    fill_w = int((bw - 6) * ratio)
    if fill_w > 0:
        ui.fill_rect(bx + 3, by + 3, fill_w, bh - 6, *THEME["gold"])

    pct_txt = f"{int(ratio * 100)}%  ({done}/{total})"
    pw = ui.text_width(ui.font_md, pct_txt)
    ui.draw_text(
        ui.font_md,
        pct_txt,
        bx + (bw - pw) // 2,
        by + 7,
        color=THEME["bg"] if ratio > 0.52 else THEME["text"],
    )

    ui.draw_text(ui.font_sm, f"Updated items: {scraped_count}", 24, 202, color=THEME["gold_soft"])

    # Stop Scraping Button (highlighted in gold)
    stop_w, stop_h = 240, 38
    stop_x = (SCREEN_W - stop_w) // 2
    stop_y = 376
    ui.fill_rect(stop_x, stop_y, stop_w, stop_h, *THEME["gold"])
    ui.draw_rect(stop_x - 2, stop_y - 2, stop_w + 4, stop_h + 4, *THEME["gold_soft"], thickness=2)
    stop_lbl = "Stop Scraping"
    sx = stop_x + (stop_w - ui.text_width(ui.font_md, stop_lbl)) // 2
    ui.draw_text(ui.font_md, stop_lbl, sx, stop_y + 9, color=THEME["bg"])

    ui.fill_rect(0, SCREEN_H - 30, SCREEN_W, 30, *THEME["panel"])
    ui.draw_text(ui.font_sm, "[A / B / START] Stop Scraping & Save Progress", 14, SCREEN_H - 22, color=THEME["text"], max_w=612)
    ui.present()

    for act in ui.poll_input():
        if act in ("A", "B", "START", "QUIT"):
            return True
    return False

def scrape_selected_folders(ui, config, library):
    api_key = config.get("tmdb_api_key", "").strip()
    targets = config.get("scrape_folders", [])
    configured_lang = config.get("scrape_language", "auto")
    if not api_key:
        return "Missing tmdb_api_key in config.json!"
    if not targets:
        return "No folders selected to scrape."
    try:
        socket.create_connection(("api.themoviedb.org", 443), timeout=5).close()
    except OSError as e:
        return f"No Internet / DNS error ({e})"

    os.makedirs(CACHE_DIR, exist_ok=True)
    scraped_count = 0
    done_items = 0
    stop_requested = False
    lang_label = dict(SCRAPE_LANGUAGES).get(configured_lang, configured_lang)
    total_items = _count_scrape_items(targets)

    for root_folder in targets:
        if stop_requested or not os.path.isdir(root_folder):
            continue
        folder_label = os.path.basename(root_folder)
        entries = sorted(os.listdir(root_folder))
        for entry in entries:
            if stop_requested:
                break
            full_path = os.path.join(root_folder, entry)

            try:
                root_lower = folder_label.lower()
                is_shows_root = root_lower in {"shows", "cartoons", "anime", "programas", "comicas"}
                if os.path.isdir(full_path) and (is_shows_root or is_tv_show_folder(full_path)):
                    if _render_scrape_progress(ui, folder_label, f"{entry}", done_items, total_items, scraped_count, lang_label):
                        stop_requested = True
                        break

                    show_title, show_year = clean_title_and_year(entry, is_dir=True)
                    candidates = [show_title]
                    if "." in show_title:
                        candidates.append(show_title.replace(".", ""))
                    elif show_title.isalpha() and 2 <= len(show_title) <= 8:
                        candidates.append(".".join(show_title.upper()) + ".")

                    res = []
                    for cand in candidates:
                        if show_year:
                            res = tmdb_get("/search/tv", api_key, {"query": cand, "first_air_date_year": show_year}).get("results", [])
                        if not res:
                            res = tmdb_get("/search/tv", api_key, {"query": cand}).get("results", [])
                        if res:
                            break
                    if not res:
                        for s_e in os.listdir(full_path):
                            sp = os.path.join(full_path, s_e)
                            if os.path.isdir(sp):
                                done_items += sum(1 for f in os.listdir(sp) if os.path.splitext(f)[1].lower() in VIDEO_EXTS)
                        continue

                    show = res[0]
                    tv_id = show["id"]

                    pref_lang = detect_preferred_lang(show_title, show, api_key, media_type="tv", configured_lang=configured_lang)
                    if pref_lang:
                        try:
                            localized_show = tmdb_get(f"/tv/{tv_id}", api_key, lang=pref_lang)
                            if localized_show.get("name"):
                                show = localized_show
                        except Exception:
                            pass

                    poster_file = download_image(
                        show.get("poster_path"),
                        os.path.join(CACHE_DIR, f"tv_{tv_id}.jpg"),
                        size="w342",
                    )

                    logo_file = None
                    try:
                        lang_prefix = (pref_lang or "en")[:2]
                        inc_langs = f"{lang_prefix},en,null" if lang_prefix != "en" else "en,null"
                        imgs_data = tmdb_get(f"/tv/{tv_id}/images", api_key, {"include_image_language": inc_langs})
                        png_logos = [
                            lg for lg in imgs_data.get("logos", [])
                            if str(lg.get("file_path", "")).lower().endswith(".png")
                        ]
                        png_logos.sort(
                            key=lambda lg: (
                                0 if lg.get("iso_639_1") == lang_prefix else (1 if lg.get("iso_639_1") == "en" else 2),
                                -float(lg.get("vote_average", 0)),
                            )
                        )
                        if png_logos:
                            logo_file = download_image(
                                png_logos[0]["file_path"],
                                os.path.join(CACHE_DIR, f"tv_{tv_id}_logo.png"),
                                size="w500",
                            )
                    except Exception:
                        pass

                    resolved_show_name = show.get("name", show_title)
                    library[full_path] = {
                        "type": "tv_show",
                        "orientation": "portrait",
                        "title": resolved_show_name,
                        "year": (show.get("first_air_date") or "")[:4],
                        "overview": show.get("overview", ""),
                        "poster": poster_file or find_folder_image(full_path),
                    }
                    scraped_count += 1

                    for s_entry in sorted(os.listdir(full_path)):
                        if stop_requested:
                            break
                        s_path = os.path.join(full_path, s_entry)
                        if not os.path.isdir(s_path):
                            continue
                        if re.search(r"special", s_entry, re.I):
                            season_num = 0
                        else:
                            m_s = re.search(r"(\d+)", s_entry)
                            season_num = int(m_s.group(1)) if m_s else 1
                        season_data = {}
                        try:
                            season_data = tmdb_get(f"/tv/{tv_id}/season/{season_num}", api_key, lang=pref_lang)
                        except Exception:
                            pass
                        ep_lookup = {
                            ep.get("episode_number"): ep for ep in season_data.get("episodes", [])
                        }
                        s_poster = download_image(
                            season_data.get("poster_path"),
                            os.path.join(CACHE_DIR, f"tv_{tv_id}_s{season_num}.jpg"),
                            size="w342",
                        )
                        library[s_path] = {
                            "type": "tv_season",
                            "orientation": "portrait",
                            "title": season_data.get("name", s_entry),
                            "year": (season_data.get("air_date") or "")[:4],
                            "overview": season_data.get("overview") or show.get("overview", ""),
                            "poster": s_poster or poster_file,
                        }

                        for ep_file in sorted(os.listdir(s_path)):
                            ep_full = os.path.join(s_path, ep_file)
                            if os.path.splitext(ep_file)[1].lower() not in VIDEO_EXTS:
                                continue

                            breadcrumb = f"{resolved_show_name} > {s_entry} > {ep_file}"
                            if _render_scrape_progress(ui, folder_label, breadcrumb, done_items, total_items, scraped_count, lang_label):
                                stop_requested = True
                                break

                            s_parsed, e_parsed = parse_season_ep(ep_file)
                            s_num = s_parsed if s_parsed is not None else season_num
                            ep_meta = ep_lookup.get(e_parsed or 0, {})

                            if e_parsed and not ep_meta.get("still_path"):
                                try:
                                    ep_meta = tmdb_get(f"/tv/{tv_id}/season/{s_num}/episode/{e_parsed}", api_key, lang=pref_lang)
                                except Exception:
                                    pass

                            ep_still = None
                            if ep_meta.get("still_path"):
                                ep_still = download_image(
                                    ep_meta.get("still_path"),
                                    os.path.join(CACHE_DIR, f"tv_{tv_id}_s{s_num}_e{e_parsed}.jpg"),
                                    size="w500",
                                )

                            directors = [
                                c.get("name")
                                for c in ep_meta.get("crew", [])
                                if c.get("job") == "Director" and c.get("name")
                            ]
                            director_str = ", ".join(directors)

                            raw_air = ep_meta.get("air_date") or show.get("first_air_date") or ""
                            air_date_fmt = raw_air
                            if len(raw_air) >= 10:
                                try:
                                    dt_air = datetime.strptime(raw_air[:10], "%Y-%m-%d")
                                    air_date_fmt = f"{dt_air.strftime('%b')} {dt_air.day}, {dt_air.year}"
                                except ValueError:
                                    pass

                            ep_runtime = ep_meta.get("runtime")
                            runtime_str = f"{ep_runtime} minutes" if ep_runtime else ""
                            ep_label = f"S{s_num:02d}E{(e_parsed or 0):02d}" if e_parsed else ""
                            ep_title = ep_meta.get("name") or clean_title_and_year(ep_file)[0]
                            display_ep_title = f"{ep_label} - {ep_title}" if ep_label else ep_title
                            season_ep_text = f"Season {s_num:02d}, Episode {(e_parsed or 0):02d}" if e_parsed else ""

                            library[ep_full] = {
                                "type": "episode",
                                "orientation": "landscape",
                                "title": display_ep_title,
                                "show_title": resolved_show_name,
                                "episode_title": ep_title,
                                "season_ep_label": season_ep_text,
                                "subtitle": f"{resolved_show_name} ({ep_label})".strip(),
                                "year": raw_air[:4],
                                "air_date": air_date_fmt,
                                "director": director_str,
                                "runtime": runtime_str,
                                "overview": ep_meta.get("overview") or show.get("overview", ""),
                                "poster": ep_still or s_poster or poster_file,
                                "logo": logo_file,
                                "has_still": bool(ep_still),
                            }
                            scraped_count += 1
                            done_items += 1

                else:
                    target_video = None
                    if os.path.isfile(full_path) and os.path.splitext(entry)[1].lower() in VIDEO_EXTS:
                        target_video = full_path
                    elif os.path.isdir(full_path):
                        for f in sorted(os.listdir(full_path)):
                            if os.path.splitext(f)[1].lower() in VIDEO_EXTS:
                                target_video = os.path.join(full_path, f)
                                break
                    if not target_video:
                        continue

                    breadcrumb = f"{folder_label} > {os.path.basename(target_video)}"
                    if _render_scrape_progress(ui, folder_label, breadcrumb, done_items, total_items, scraped_count, lang_label):
                        stop_requested = True
                        break

                    m_title, m_year = clean_title_and_year(entry, is_dir=os.path.isdir(full_path))
                    params = {"query": m_title}
                    if m_year:
                        params["year"] = m_year
                    res = tmdb_get("/search/movie", api_key, params).get("results", [])
                    if not res and m_year:
                        res = tmdb_get("/search/movie", api_key, {"query": m_title}).get("results", [])
                    if not res:
                        done_items += 1
                        continue
                    movie = res[0]
                    mv_id = movie["id"]

                    pref_lang = detect_preferred_lang(m_title, movie, api_key, media_type="movie", configured_lang=configured_lang)
                    if pref_lang:
                        try:
                            localized_movie = tmdb_get(f"/movie/{mv_id}", api_key, lang=pref_lang)
                            if localized_movie.get("title"):
                                movie = localized_movie
                        except Exception:
                            pass

                    poster_file = download_image(
                        movie.get("poster_path"),
                        os.path.join(CACHE_DIR, f"mv_{mv_id}.jpg"),
                        size="w342",
                    )

                    meta = {
                        "type": "movie",
                        "orientation": "portrait",
                        "title": movie.get("title", m_title),
                        "year": (movie.get("release_date") or m_year)[:4],
                        "overview": movie.get("overview", ""),
                        "poster": poster_file or find_folder_image(full_path if os.path.isdir(full_path) else root_folder),
                    }
                    library[target_video] = meta
                    if os.path.isdir(full_path):
                        library[full_path] = meta
                    scraped_count += 1
                    done_items += 1
            except Exception as e:
                print(f"Scrape error on {entry}: {e}")

    save_json(LIBRARY_PATH, library)
    if stop_requested:
        return f"Scraping stopped! Saved {scraped_count} item{'s' if scraped_count != 1 else ''}."
    return f"Scrape complete! Updated {scraped_count} items."

# ==============================================================================
# APPLICATION SCREENS
# ==============================================================================
class MuxCineApp:
    def __init__(self):
        self.ui = UI()
        ensure_watch_later_dir()
        self.config, self.cfg_err = load_config()
        self.library = load_json(LIBRARY_PATH, {})
        write_mpv_input_conf(self.config["mpv_bindings"])

        self.screen = "HOME"
        self.nav_stack = []
        self.sel_stack = []
        self.items = []
        self.sel_idx = 0
        self.detail_item = None
        self.detail_btn_idx = 0
        self.detail_scroll = 0
        self.status_msg = ""
        self.poster_target = None
        self.picker_dir = ""
        self.picker_items = []
        self.guide_channels = []
        self.guide_ch_idx = 0
        self.guide_prog_offset = 0

        self.load_home_folders()

    def load_home_folders(self):
        self.nav_stack = []
        self.items = []
        for root in MEDIA_ROOTS:
            if os.path.isdir(root):
                for entry in sorted(os.listdir(root)):
                    full = os.path.join(root, entry)
                    if os.path.isdir(full) and folder_has_media(full):
                        meta = self.library.get(full, {})
                        self.items.append({
                            "path": full,
                            "is_dir": True,
                            "type": meta.get("type", "folder"),
                            "orientation": meta.get("orientation", "portrait"),
                            "title": meta.get("title", entry),
                            "year": meta.get("year", ""),
                            "overview": meta.get("overview", f"Media folder: {full}"),
                            "poster": meta.get("poster") or find_folder_image(full),
                        })
        self.sel_idx = 0

    def load_directory(self, folder_path):
        self.items = []
        if not os.path.isdir(folder_path):
            return
        scrapable = is_scrapable_path(folder_path)
        for entry in sorted(os.listdir(folder_path)):
            full = os.path.join(folder_path, entry)
            meta = self.library.get(full, {})
            if os.path.isdir(full):
                if not folder_has_media(full):
                    continue
                videos = [
                    os.path.join(full, f)
                    for f in sorted(os.listdir(full))
                    if os.path.splitext(f)[1].lower() in VIDEO_EXTS
                ]
                sub_dirs = [f for f in os.listdir(full) if os.path.isdir(os.path.join(full, f))]
                if scrapable and len(videos) == 1 and not sub_dirs:
                    v_path = videos[0]
                    v_meta = self.library.get(v_path, meta)
                    t, y = clean_title_and_year(entry)
                    self.items.append({
                        "path": v_path,
                        "is_dir": False,
                        "type": v_meta.get("type", "movie"),
                        "orientation": v_meta.get("orientation", "portrait"),
                        "title": v_meta.get("title", t),
                        "subtitle": v_meta.get("subtitle", ""),
                        "year": v_meta.get("year", y),
                        "overview": v_meta.get("overview", ""),
                        "poster": v_meta.get("poster") or find_folder_image(full),
                    })
                else:
                    self.items.append({
                        "path": full,
                        "is_dir": True,
                        "type": meta.get("type", "folder"),
                        "orientation": meta.get("orientation", "portrait"),
                        "title": meta.get("title", entry),
                        "subtitle": meta.get("subtitle", ""),
                        "year": meta.get("year", ""),
                        "overview": meta.get("overview", ""),
                        "poster": meta.get("poster") or find_folder_image(full),
                    })
            elif os.path.splitext(entry)[1].lower() in VIDEO_EXTS:
                t, y = clean_title_and_year(entry)
                is_ep = scrapable and (meta.get("type") == "episode" or bool(re.search(r"[Ss]\d+[Ee]\d+|\d+x\d+", entry)))
                self.items.append({
                    "path": full,
                    "is_dir": False,
                    "type": meta.get("type", "episode" if is_ep else "video"),
                    "orientation": meta.get("orientation", "landscape" if is_ep else "portrait"),
                    "title": meta.get("title", t) if scrapable else os.path.splitext(entry)[0],
                    "show_title": meta.get("show_title", ""),
                    "episode_title": meta.get("episode_title", ""),
                    "season_ep_label": meta.get("season_ep_label", ""),
                    "subtitle": meta.get("subtitle", ""),
                    "year": meta.get("year", y),
                    "air_date": meta.get("air_date", ""),
                    "director": meta.get("director", ""),
                    "runtime": meta.get("runtime", ""),
                    "overview": meta.get("overview", ""),
                    "poster": meta.get("poster") or find_folder_image(folder_path),
                    "logo": meta.get("logo"),
                })
            elif not scrapable and os.path.splitext(entry)[1].lower() == ".xml":
                self.items.append({
                    "path": full,
                    "is_dir": False,
                    "type": "xmltv",
                    "orientation": "portrait",
                    "title": os.path.splitext(entry)[0],
                    "subtitle": "XMLTV Guide",
                    "year": "",
                    "overview": "",
                    "poster": None,
                })
        self.sel_idx = 0

    def _find_mpv_bin(self):
        candidates = [
            "/usr/bin/mpv",
            "/usr/local/bin/mpv",
            "/opt/muos/bin/mpv",
        ]
        for c in candidates:
            if os.path.isfile(c) and os.access(c, os.X_OK):
                return c
        return "mpv"

    def launch_mpv(self, video_path, restart=False, playlist_paths=None, start_index=0):
        log_path = os.path.join(APP_DIR, "mpv_play.log")
        ext_script = "/opt/muos/script/launch/ext-mpv.sh"
        wl_path = get_watch_later_path(video_path)
        mpv_bin = self._find_mpv_bin()

        if restart and os.path.exists(wl_path):
            try:
                os.remove(wl_path)
            except OSError:
                pass

        extra_mpv_flags = ""
        extra_mpv_args = []
        target_arg = video_path
        orig_mpv_input = "/mnt/mmc/MUOS/mpv/input.conf"
        bak_mpv_input = "/tmp/muxcine_bin/input.conf.bak"
        swapped_livetv_input = False

        if playlist_paths and len(playlist_paths) > 1:
            os.makedirs("/tmp/muxcine_bin", exist_ok=True)
            master_m3u = "/tmp/muxcine_bin/livetv_all.m3u"
            with open(master_m3u, "w", encoding="utf-8") as mf:
                mf.write("#EXTM3U\n")
                for ch_name, ch_m3u in playlist_paths:
                    stream_target = ch_m3u
                    try:
                        with open(ch_m3u, "r", encoding="utf-8", errors="ignore") as chf:
                            for line in chf:
                                s = line.strip()
                                if s and not s.startswith("#"):
                                    stream_target = s
                                    break
                    except OSError:
                        pass
                    mf.write(f"#EXTINF:-1,{ch_name}\n{stream_target}\n")

            # L2 = k, R2 = l in ext-mpv-general.gptk (also include stock PGDWN/PGUP/3/4)
            livetv_rules = (
                'k playlist-prev ; show-text "Channel: ${media-title}"\n'
                'l playlist-next ; show-text "Channel: ${media-title}"\n'
                'PGDWN playlist-prev ; show-text "Channel: ${media-title}"\n'
                'PGUP playlist-next ; show-text "Channel: ${media-title}"\n'
                '3 playlist-prev ; show-text "Channel: ${media-title}"\n'
                '4 playlist-next ; show-text "Channel: ${media-title}"\n'
            )

            livetv_conf = "/tmp/muxcine_bin/livetv_input.conf"
            with open(livetv_conf, "w", encoding="utf-8") as cf:
                if os.path.exists(orig_mpv_input):
                    with open(orig_mpv_input, "r", encoding="utf-8", errors="ignore") as of:
                        cf.write(of.read() + "\n")
                cf.write("# MuxCine LiveTV override\n" + livetv_rules)

            if os.path.exists(orig_mpv_input):
                shutil.copy2(orig_mpv_input, bak_mpv_input)
                with open(orig_mpv_input, "a", encoding="utf-8") as of:
                    of.write("\n# MuxCine LiveTV override\n" + livetv_rules)
                swapped_livetv_input = True

            target_arg = master_m3u
            extra_mpv_flags = f'--playlist-start={start_index} --input-conf="{livetv_conf}" '
            extra_mpv_args = [f"--playlist-start={start_index}", f"--input-conf={livetv_conf}"]

        self.ui.suspend_video()
        if os.path.exists(ext_script):
            shim_dir = "/tmp/muxcine_bin"
            shim_mpv = os.path.join(shim_dir, "mpv")
            os.makedirs(shim_dir, exist_ok=True)
            with open(shim_mpv, "w", encoding="utf-8") as sf:
                sf.write(
                    f'#!/bin/sh\n'
                    f'exec "{mpv_bin}" --save-position-on-quit '
                    f'--watch-later-directory="{WATCH_LATER_DIR}" {extra_mpv_flags}"$@"\n'
                )
            os.chmod(shim_mpv, 0o755)

            shell_cmd = (
                f'. /opt/muos/script/var/func.sh; '
                f'ORIG_IDLE_DISP=$(GET_VAR "config" "settings/power/idle_display"); '
                f'ORIG_IDLE_SLEEP=$(GET_VAR "config" "settings/power/idle_sleep"); '
                f'SET_VAR "config" "settings/power/idle_display" "0"; '
                f'SET_VAR "config" "settings/power/idle_sleep" "0"; '
                f'export PATH="{shim_dir}:$PATH"; '
                f'killall -9 gptokeyb2 2>/dev/null; '
                f'/bin/sh "{ext_script}" "MuxCine" "ext-mpv-general" "{target_arg}"; '
                f'SET_VAR "config" "settings/power/idle_display" "${{ORIG_IDLE_DISP:-0}}"; '
                f'SET_VAR "config" "settings/power/idle_sleep" "${{ORIG_IDLE_SLEEP:-0}}"; '
                f'killall -9 gptokeyb2 2>/dev/null; '
                f'GPTOKEYB "python3" ""'
            )
            cmd = ["/bin/sh", "-c", shell_cmd]
        else:
            cmd = [
                mpv_bin,
                "--fullscreen",
                "--keepaspect=yes",
                "--panscan=1.0",
                "--resume-playback=yes",
                "--save-position-on-quit",
                f"--watch-later-directory={WATCH_LATER_DIR}",
                "--input-gamepad=no",
                "--input-conf=/mnt/mmc/MUOS/mpv/input.conf",
                "--include=/mnt/mmc/MUOS/mpv/mpv.conf",
                "--video-align-x=0",
                "--video-align-y=0",
                *extra_mpv_args,
                target_arg,
            ]
        try:
            with open(log_path, "w", encoding="utf-8") as lf:
                lf.write(f"CMD: {' '.join(cmd)}\n")
                lf.flush()
                res = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, check=False)
                if res.returncode != 0:
                    self.status_msg = f"MPV exited ({res.returncode}) - check mpv_play.log"
                elif not playlist_paths:
                    update_watch_status_after_play(video_path, self.library)
        except Exception as e:
            self.status_msg = f"MPV error: {e}"
        finally:
            if swapped_livetv_input and os.path.exists(bak_mpv_input):
                shutil.move(bak_mpv_input, orig_mpv_input)
            self.ui.init_video()

    def play_video_with_autoplay(self, video_path, restart=False):
        """Plays video_path, and if autoplay is enabled, advances through remaining folder videos until user quits early."""
        if not self.config.get("autoplay"):
            self.launch_mpv(video_path, restart=restart)
            return

        # Build ordered list of playable video files in the current folder
        folder_videos = [
            it["path"]
            for it in self.items
            if not it.get("is_dir") and os.path.splitext(it["path"])[1].lower() in VIDEO_EXTS
        ]
        if video_path not in folder_videos:
            self.launch_mpv(video_path, restart=restart)
            return

        start_idx = folder_videos.index(video_path)
        for idx in range(start_idx, len(folder_videos)):
            cur_path = folder_videos[idx]
            cur_restart = restart if idx == start_idx else False
            self.launch_mpv(cur_path, restart=cur_restart)

            # Sync selection cursor to the last played video
            for i, it in enumerate(self.items):
                if it.get("path") == cur_path:
                    self.sel_idx = i
                    if self.screen == "DETAIL":
                        self.detail_item = it
                    break

            # If MPV wrote a watch_later file (user quit mid-video) or an error occurred, stop autoplay
            if self.status_msg or get_watch_status(cur_path, self.library) != "watched":
                break

    def draw_header(self, title, hint=""):
        self.ui.fill_rect(0, 0, SCREEN_W, 42, *THEME["panel"])
        self.ui.draw_text(self.ui.font_lg, title, 16, 9, color=THEME["gold"], max_w=420)
        status_txt = get_status_bar_text()
        hw = self.ui.text_width(self.ui.font_md, status_txt)
        self.ui.draw_text(self.ui.font_md, status_txt, SCREEN_W - hw - 16, 12, color=THEME["text"])

    def draw_footer(self, text):
        self.ui.fill_rect(0, SCREEN_H - 30, SCREEN_W, 30, *THEME["panel"])
        self.ui.draw_text(self.ui.font_sm, text, 14, SCREEN_H - 22, color=THEME["text"], max_w=612)

    def _is_landscape_view(self):
        if not self.items:
            return False
        ep_count = sum(1 for it in self.items if it.get("orientation") == "landscape" or it.get("type") == "episode")
        return ep_count > len(self.items) / 2

    def draw_watch_badge(self, x, y, status):
        if not status:
            return
        bx, by, bw, bh = x + 6, y + 6, 22, 22
        if status == "in_progress":
            self.ui.fill_rect(bx, by, bw, bh, 235, 155, 30, 235)
            self.ui.draw_rect(bx, by, bw, bh, 255, 220, 120, thickness=1)
            self.ui.fill_rect(bx + 6, by + 5, 4, 12, 255, 255, 255)
            self.ui.fill_rect(bx + 12, by + 5, 4, 12, 255, 255, 255)
        elif status == "watched":
            self.ui.fill_rect(bx, by, bw, bh, 38, 175, 96, 235)
            self.ui.draw_rect(bx, by, bw, bh, 150, 245, 185, thickness=1)
            for i in range(4):
                self.ui.fill_rect(bx + 5 + i, by + 11 + i, 2, 3, 255, 255, 255)
            for i in range(7):
                self.ui.fill_rect(bx + 8 + i, by + 14 - i, 2, 3, 255, 255, 255)

    def render_grid(self, header_title):
        self.ui.clear()
        self.draw_header(header_title)

        if not self.items:
            self.ui.draw_text(
                self.ui.font_md,
                "No media found in /mnt/mmc/ROMS/Videos or /mnt/sdcard/ROMS/Videos",
                40,
                210,
                color=(200, 200, 210),
            )
            self.draw_footer("[B] Back / Exit   [X] Scrape Manager   [Y] MPV Controls")
            self.ui.present()
            return

        landscape = self._is_landscape_view()
        if landscape:
            # 3 columns x 3 rows of 16:9 landscape episode thumbnails
            cols = 3
            rows = 3
            card_w = 190
            card_h = 118
            gap_x = 15
            gap_y = 12
            margin_x = 20
            margin_y = 50
            poster_h = 92
        else:
            # 4 columns x 2 rows of 2:3 portrait posters
            cols = 4
            rows = 2
            card_w = 136
            card_h = 176
            gap_x = 18
            gap_y = 16
            margin_x = 21
            margin_y = 54
            poster_h = 144

        per_page = cols * rows
        page = self.sel_idx // per_page
        start = page * per_page

        for i in range(per_page):
            idx = start + i
            if idx >= len(self.items):
                break
            item = self.items[idx]
            r = i // cols
            c = i % cols
            x = margin_x + c * (card_w + gap_x)
            y = margin_y + r * (card_h + gap_y)

            selected = idx == self.sel_idx
            self.ui.fill_rect(x, y, card_w, card_h, *THEME["panel"])

            img_x, img_y, img_w, img_h = x + 4, y + 4, card_w - 8, poster_h
            if landscape and item.get("poster"):
                iw, ih = self.ui.get_image_size(item.get("poster"))
                if iw > 0 and ih > 0 and (iw / ih) < 1.55:
                    img_w = int(poster_h * (iw / ih))
                    img_x = x + (card_w - img_w) // 2

            self.ui.fill_rect(img_x, img_y, img_w, img_h, *THEME["bg"])
            if not self.ui.draw_image(item.get("poster"), img_x, img_y, img_w, img_h, fit_aspect=landscape):
                self.ui.fill_rect(x + 4, y + 4, card_w - 8, poster_h, 24, 48, 96)
                tag = "FOLDER" if item["is_dir"] else ("EPISODE" if landscape else "VIDEO")
                tx = x + (card_w - self.ui.text_width(self.ui.font_sm, tag)) // 2
                self.ui.draw_text(self.ui.font_sm, tag, tx, y + (poster_h // 2) - 6, color=THEME["text_muted"])

            self.ui.draw_text(
                self.ui.font_sm,
                item["title"],
                x + 6,
                y + poster_h + 6,
                color=THEME["gold_soft"] if selected else THEME["text"],
                max_w=card_w - 12,
            )

            if not item["is_dir"]:
                w_status = get_watch_status(item["path"], self.library)
                self.draw_watch_badge(x + 4, y + 4, w_status)

            if selected:
                self.ui.draw_rect(x - 2, y - 2, card_w + 4, card_h + 4, *THEME["gold"], thickness=3)

        if self.status_msg:
            footer = self.status_msg
        elif self.screen == "BROWSE" and self.nav_stack and is_scrapable_path(self.nav_stack[-1]):
            footer = f"[A] Open  [START] Menu  [SELECT] Clear  [B] Back  ({self.sel_idx + 1}/{len(self.items)})"
        elif self.screen == "BROWSE":
            footer = f"[A] Open  [START] Menu  [B] Back  ({self.sel_idx + 1}/{len(self.items)})"
        else:
            footer = f"[A] Open  [START] Menu  ({self.sel_idx + 1}/{len(self.items)})"
        self.draw_footer(footer)
        self.ui.present()
        return cols

    def render_list_view(self, header_title):
        self.ui.clear()
        self.draw_header(header_title, "[A] Play   [B] Back")

        lx = 20
        lw = SCREEN_W - 40

        if not self.items:
            self.ui.draw_text(self.ui.font_md, "This folder is empty.", lx + 12, 120, color=(180, 190, 205))
            self.draw_footer("[B] Back")
            self.ui.present()
            return

        visible = 9
        start = max(0, self.sel_idx - visible + 1)
        for row_i, idx in enumerate(range(start, min(len(self.items), start + visible))):
            item = self.items[idx]
            y = 54 + row_i * 42
            selected = idx == self.sel_idx
            self.ui.fill_rect(lx, y, lw, 36, *(THEME["panel_hi"] if selected else THEME["panel"]))
            if selected:
                self.ui.draw_rect(lx, y, lw, 36, *THEME["gold"], thickness=2)

            text_x = lx + 12
            if item["is_dir"]:
                self.ui.draw_text(self.ui.font_sm, "[DIR]", text_x, y + 10, color=THEME["gold"])
                text_x += 46
            elif item.get("type") == "xmltv":
                self.ui.draw_text(self.ui.font_sm, "[EPG]", text_x, y + 10, color=THEME["gold_soft"])
                text_x += 48
            else:
                w_status = get_watch_status(item["path"], self.library)
                by = y + 11  # 14x14 badge centered in 36px row (y+11 to y+25)
                if w_status == "in_progress":
                    self.ui.fill_rect(text_x, by, 14, 14, 235, 155, 30)
                    self.ui.fill_rect(text_x + 3, by + 3, 3, 8, 255, 255, 255)
                    self.ui.fill_rect(text_x + 8, by + 3, 3, 8, 255, 255, 255)
                    text_x += 22
                elif w_status == "watched":
                    self.ui.fill_rect(text_x, by, 14, 14, 38, 175, 96)
                    for i in range(3):
                        self.ui.fill_rect(text_x + 2 + i, by + 6 + i, 2, 2, 255, 255, 255)
                    for i in range(5):
                        self.ui.fill_rect(text_x + 4 + i, by + 8 - i, 2, 2, 255, 255, 255)
                    text_x += 22

            self.ui.draw_text(
                self.ui.font_md,
                item["title"],
                text_x,
                y + 8,
                color=THEME["text"],
                max_w=lw - (text_x - lx) - 12,
            )

        footer = self.status_msg or f"[A] Play  [START] Menu  [B] Back  ({self.sel_idx + 1}/{len(self.items)})"
        self.draw_footer(footer)
        self.ui.present()

    def open_poster_picker(self, target_folder):
        self.poster_target = target_folder
        start_dir = target_folder if os.path.isdir(target_folder) else "/mnt"
        self.load_picker_dir(start_dir)
        self.screen = "POSTER_PICKER"

    def load_picker_dir(self, folder_path):
        self.picker_dir = folder_path
        self.picker_items = []
        parent = os.path.dirname(folder_path)
        if parent and parent != folder_path and os.path.isdir(parent):
            self.picker_items.append({"name": ".. (Parent Folder)", "path": parent, "is_dir": True})
        if os.path.isdir(folder_path):
            for entry in sorted(os.listdir(folder_path)):
                full = os.path.join(folder_path, entry)
                if os.path.isdir(full):
                    self.picker_items.append({"name": f"[DIR] {entry}", "path": full, "is_dir": True})
                elif os.path.splitext(entry)[1].lower() in {".jpg", ".jpeg", ".png"}:
                    self.picker_items.append({"name": entry, "path": full, "is_dir": False})
        self.sel_idx = 0

    def render_poster_picker(self):
        self.ui.clear()
        target_name = os.path.basename(self.poster_target or "")
        self.draw_header(f"Poster: {target_name}", "[A] Select   [B] Cancel")

        self.ui.draw_text(self.ui.font_sm, f"Path: {self.picker_dir}", 20, 48, color=THEME["text_muted"], max_w=600)

        lx, lw = 20, 390
        visible = 10
        start = max(0, self.sel_idx - visible + 1)
        for row_i, idx in enumerate(range(start, min(len(self.picker_items), start + visible))):
            it = self.picker_items[idx]
            y = 74 + row_i * 36
            is_cur = idx == self.sel_idx
            self.ui.fill_rect(lx, y - 2, lw, 32, *(THEME["panel_hi"] if is_cur else THEME["panel"]))
            if is_cur:
                self.ui.draw_rect(lx, y - 2, lw, 32, *THEME["gold"], thickness=2)
            col = THEME["gold_soft"] if is_cur else (THEME["gold"] if it["is_dir"] else THEME["text"])
            self.ui.draw_text(self.ui.font_md, it["name"], lx + 10, y + 5, color=col, max_w=lw - 20)

        px, py, pw, ph = 430, 82, 186, 279
        self.ui.fill_rect(px - 2, py - 2, pw + 4, ph + 4, *THEME["gold"])
        self.ui.fill_rect(px, py, pw, ph, *THEME["panel"])
        cur_item = self.picker_items[self.sel_idx] if self.picker_items else None
        if cur_item and not cur_item["is_dir"]:
            self.ui.draw_image(cur_item["path"], px, py, pw, ph, fit_aspect=True)
        else:
            self.ui.draw_text(self.ui.font_sm, "Image Preview", px + 46, py + 132, color=THEME["text_muted"])

        self.draw_footer("[A] Open Folder / Apply Poster   [B] Cancel")
        self.ui.present()

    def render_tv_guide(self):
        self.ui.clear()
        now = datetime.now().astimezone()
        time_str = now.strftime("%I:%M %p").lstrip("0")
        has_guide = any(ch.get("has_guide", bool(ch.get("programmes"))) for ch in self.guide_channels)
        header_title = "Live TV Guide" if has_guide else "Live TV Channels"
        self.draw_header(header_title, f"Now: {time_str}")

        if not self.guide_channels:
            self.ui.draw_text(self.ui.font_md, "No .m3u channels found in LiveTV.", 40, 210, color=THEME["text_muted"])
            self.draw_footer("[B] Back")
            self.ui.present()
            return

        cx = 16
        cw = 200 if has_guide else (SCREEN_W - 32)
        visible_ch = 9
        ch_start = max(0, self.guide_ch_idx - visible_ch + 1)
        for row_i, idx in enumerate(range(ch_start, min(len(self.guide_channels), ch_start + visible_ch))):
            ch = self.guide_channels[idx]
            y = 52 + row_i * 42
            is_cur = idx == self.guide_ch_idx
            self.ui.fill_rect(cx, y, cw, 36, *(THEME["panel_hi"] if is_cur else THEME["panel"]))
            if is_cur:
                self.ui.draw_rect(cx, y, cw, 36, *THEME["gold"], thickness=2)
            self.ui.draw_text(
                self.ui.font_md,
                ch["name"],
                cx + 12,
                y + 8,
                color=THEME["gold_soft"] if is_cur else THEME["text"],
                max_w=cw - 24,
            )

        cur_ch = self.guide_channels[self.guide_ch_idx]
        play_hint = "[A] Watch  " if cur_ch.get("m3u_path") else ""

        if not has_guide:
            self.draw_footer(f"{play_hint}[START] Menu  [B] Back  ({self.guide_ch_idx + 1}/{len(self.guide_channels)})")
            self.ui.present()
            return

        rx, rw = 228, SCREEN_W - 228 - 16
        progs = cur_ch["programmes"]

        now_idx = 0
        for i, p in enumerate(progs):
            if p["stop"] and p["stop"] > now:
                now_idx = i
                break
            elif p["start"] and p["start"] >= now:
                now_idx = i
                break

        start_p = min(max(0, now_idx + self.guide_prog_offset), max(0, len(progs) - 1))
        shown_progs = progs[start_p : start_p + 6]

        if not shown_progs:
            self.ui.draw_text(self.ui.font_md, "No schedule data for this channel.", rx + 10, 80, color=THEME["text_muted"])
        else:
            for row_i, p in enumerate(shown_progs):
                py = 52 + row_i * 64
                is_live = (p["start"] is not None and p["stop"] is not None and p["start"] <= now < p["stop"])
                self.ui.fill_rect(rx, py, rw, 58, *(THEME["panel_hi"] if is_live else THEME["panel"]))
                if is_live:
                    self.ui.draw_rect(rx, py, rw, 58, *THEME["gold"], thickness=2)

                s_txt = p["start"].astimezone().strftime("%I:%M %p").lstrip("0") if p["start"] else ""
                e_txt = p["stop"].astimezone().strftime("%I:%M %p").lstrip("0") if p["stop"] else ""
                badge = "ON NOW  " if is_live else ""
                t_col = THEME["gold"] if is_live else THEME["text_muted"]
                self.ui.draw_text(self.ui.font_sm, f"{badge}{s_txt} - {e_txt}".strip(" -"), rx + 10, py + 6, color=t_col, max_w=rw - 20)
                self.ui.draw_text(self.ui.font_md, p["title"], rx + 10, py + 24, color=THEME["text"], max_w=rw - 20)

        self.draw_footer(f"{play_hint}[START] Menu  [L/R] Time  [B] Back")
        self.ui.present()

    def render_detail(self):
        self.ui.clear()
        item = self.detail_item
        self.draw_header("Media Details", "[Stick/L1/R1] Scroll   [B] Back")

        is_landscape = item.get("orientation") == "landscape" or item.get("type") == "episode"
        is_resumable = (get_watch_status(item["path"], self.library) == "in_progress")

        if is_landscape:
            # Parse Show Title, Episode Name, and Season/Episode from existing or new metadata
            show_name = item.get("show_title", "")
            ep_name = item.get("episode_title", "")
            se_label = item.get("season_ep_label", "")

            if not show_name:
                sub = item.get("subtitle", "")
                m_sub = re.match(r"^(.*?)\s*\(S(\d+)E(\d+)\)$", sub)
                if m_sub:
                    show_name = m_sub.group(1).strip()
                    se_label = f"Season {int(m_sub.group(2)):02d}, Episode {int(m_sub.group(3)):02d}"
                else:
                    show_name = sub or "Unknown Show"

            if not ep_name:
                raw_title = item.get("title", "")
                m_title = re.match(r"^S(\d+)E(\d+)\s*-\s*(.*)$", raw_title)
                if m_title:
                    if not se_label:
                        se_label = f"Season {int(m_title.group(1)):02d}, Episode {int(m_title.group(2)):02d}"
                    ep_name = m_title.group(3).strip()
                else:
                    ep_name = raw_title

            # Left Column Top: Screenshot (fills full 260px column width in true 4:3 or 16:9 aspect)
            px, py, pw = 24, 58, 260
            iw, ih = self.ui.get_image_size(item.get("poster"))
            if iw > 0 and ih > 0:
                ph = min(215, max(120, int(pw * (ih / iw))))
            else:
                ph = 146
            self.ui.fill_rect(px - 2, py - 2, pw + 4, ph + 4, *THEME["gold"])
            self.ui.fill_rect(px, py, pw, ph, *THEME["panel"])
            if not self.ui.draw_image(item.get("poster"), px, py, pw, ph):
                self.ui.draw_text(self.ui.font_md, "No Screenshot", px + 76, py + (ph // 2) - 8, color=THEME["text_muted"])

            # Right Column: Clearlogo + Episode Title + Episode Details + Synopsis
            rx = 304
            rw = SCREEN_W - rx - 20

            # 1. Show Clearlogo (full right-column width, left-aligned)
            logo_path = item.get("logo")
            if logo_path and logo_path not in self.ui.tex_cache and os.path.exists(logo_path):
                trim_transparent_png(logo_path)
            logo_y, max_logo_h = 52, 130
            drawn_h = self.ui.draw_image(logo_path, rx, logo_y, rw, max_logo_h, fit_width=True)
            if drawn_h:
                y_cursor = logo_y + drawn_h + 8
            else:
                show_lines, _ = self.ui.draw_wrapped(
                    self.ui.font_lg, show_name, rx, logo_y, rw, max_lines=1, line_h=24, color=THEME["gold"]
                )
                y_cursor = logo_y + show_lines * 24 + 6

            # 2. Episode Title (Large font, Gold)
            ep_lines, _ = self.ui.draw_wrapped(
                self.ui.font_lg, ep_name, rx, y_cursor, rw, max_lines=2, line_h=24, color=THEME["gold"]
            )
            y_cursor += ep_lines * 24 + 4

            # 3. Season XX, Episode XX (Small font, White)
            if se_label:
                self.ui.draw_text(self.ui.font_sm, se_label, rx, y_cursor, color=THEME["text"], max_w=rw)
                y_cursor += 17

            # 4. Air Date (Small font, White)
            air_disp = item.get("air_date") or item.get("year") or "Unknown"
            self.ui.draw_text(self.ui.font_sm, f"Air Date: {air_disp}", rx, y_cursor, color=THEME["text"], max_w=rw)
            y_cursor += 17

            # 5. Directed by (Small font, White)
            dir_disp = item.get("director") or "Unknown"
            self.ui.draw_text(self.ui.font_sm, f"Directed by: {dir_disp}", rx, y_cursor, color=THEME["text"], max_w=rw)
            y_cursor += 17

            # 6. Runtime (Small font, White)
            run_disp = item.get("runtime") or "Unknown"
            self.ui.draw_text(self.ui.font_sm, f"Runtime: {run_disp}", rx, y_cursor, color=THEME["text"], max_w=rw)
            y_cursor += 17 + 14  # One empty line below Runtime

            # 7. Episode Synopsis inside the right column down to the footer margin
            syn_lines = max(3, (438 - y_cursor) // 18)
            _, total_syn = self.ui.draw_wrapped(
                self.ui.font_sm,
                item.get("overview") or "No synopsis available. Press [X] on the folder screen to scrape TMDB metadata.",
                rx,
                y_cursor,
                rw,
                max_lines=syn_lines,
                line_h=18,
                color=THEME["text"],
                scroll_offset=self.detail_scroll,
            )
            self.detail_max_scroll = max(0, total_syn - syn_lines)

            # Left Column Bottom: Stacked Action Buttons
            bx, bw = 24, 260
            if is_resumable:
                by1, bh = 356, 36
                sel1 = (self.detail_btn_idx == 0)
                self.ui.fill_rect(bx, by1, bw, bh, *(THEME["gold"] if sel1 else THEME["panel"]))
                self.ui.draw_rect(bx - 2, by1 - 2, bw + 4, bh + 4, *(THEME["gold_soft"] if sel1 else THEME["gold"]), thickness=2 if sel1 else 1)
                lbl1 = "Resume Playback"
                lx1 = bx + (bw - self.ui.text_width(self.ui.font_md, lbl1)) // 2
                self.ui.draw_text(self.ui.font_md, lbl1, lx1, by1 + 8, color=THEME["bg"] if sel1 else THEME["text"])

                by2 = 400
                sel2 = (self.detail_btn_idx == 1)
                self.ui.fill_rect(bx, by2, bw, bh, *(THEME["gold"] if sel2 else THEME["panel"]))
                self.ui.draw_rect(bx - 2, by2 - 2, bw + 4, bh + 4, *(THEME["gold_soft"] if sel2 else THEME["gold"]), thickness=2 if sel2 else 1)
                lbl2 = "Play From Beginning"
                lx2 = bx + (bw - self.ui.text_width(self.ui.font_md, lbl2)) // 2
                self.ui.draw_text(self.ui.font_md, lbl2, lx2, by2 + 8, color=THEME["bg"] if sel2 else THEME["text"])
            else:
                by, bh = 392, 38
                self.ui.fill_rect(bx, by, bw, bh, *THEME["gold"])
                self.ui.draw_rect(bx - 2, by - 2, bw + 4, bh + 4, *THEME["gold_soft"], thickness=2)
                lbl = "Play Video"
                lx = bx + (bw - self.ui.text_width(self.ui.font_md, lbl)) // 2
                self.ui.draw_text(self.ui.font_md, lbl, lx, by + 9, color=THEME["bg"])
        else:
            # Portrait Movie Layout
            px, py, pw, ph = 22, 58, 250, 375
            self.ui.fill_rect(px - 2, py - 2, pw + 4, ph + 4, *THEME["gold"])
            self.ui.fill_rect(px, py, pw, ph, *THEME["panel"])
            if not self.ui.draw_image(item.get("poster"), px, py, pw, ph):
                self.ui.draw_text(self.ui.font_md, "No Poster", px + 84, py + 175, color=THEME["text_muted"])

            rx = 294
            rw = SCREEN_W - rx - 20
            title_lines, _ = self.ui.draw_wrapped(
                self.ui.font_lg, item["title"], rx, 58, rw, max_lines=2, line_h=25, color=THEME["text"]
            )
            y_cursor = 58 + title_lines * 25 + 4

            if item.get("subtitle"):
                self.ui.draw_text(self.ui.font_md, item["subtitle"], rx, y_cursor, color=THEME["gold"], max_w=rw)
                y_cursor += 22

            year_str = f"Year: {item['year']}" if item.get("year") else "Year: Unknown"
            self.ui.draw_text(self.ui.font_md, year_str, rx, y_cursor, color=THEME["text_muted"])
            y_cursor += 26

            btn_top = 354 if is_resumable else 388
            syn_lines = max(3, (btn_top - y_cursor - 8) // 19)
            _, total_syn = self.ui.draw_wrapped(
                self.ui.font_sm,
                item.get("overview") or "No synopsis available. Press [X] on the folder screen to scrape TMDB metadata.",
                rx,
                y_cursor,
                rw,
                max_lines=syn_lines,
                line_h=19,
                color=THEME["text"],
                scroll_offset=self.detail_scroll,
            )
            self.detail_max_scroll = max(0, total_syn - syn_lines)

            bx = rx
            bw = rw
            if is_resumable:
                by1, bh = 356, 36
                sel1 = (self.detail_btn_idx == 0)
                self.ui.fill_rect(bx, by1, bw, bh, *(THEME["gold"] if sel1 else THEME["panel"]))
                self.ui.draw_rect(bx - 2, by1 - 2, bw + 4, bh + 4, *(THEME["gold_soft"] if sel1 else THEME["gold"]), thickness=2 if sel1 else 1)
                self.ui.draw_text(self.ui.font_md, "Resume Playback", bx + 18, by1 + 8, color=THEME["bg"] if sel1 else THEME["text"])

                by2 = 400
                sel2 = (self.detail_btn_idx == 1)
                self.ui.fill_rect(bx, by2, bw, bh, *(THEME["gold"] if sel2 else THEME["panel"]))
                self.ui.draw_rect(bx - 2, by2 - 2, bw + 4, bh + 4, *(THEME["gold_soft"] if sel2 else THEME["gold"]), thickness=2 if sel2 else 1)
                self.ui.draw_text(self.ui.font_md, "Play From Beginning", bx + 18, by2 + 8, color=THEME["bg"] if sel2 else THEME["text"])
            else:
                by, bh = 392, 38
                self.ui.fill_rect(bx, by, bw, bh, *THEME["gold"])
                self.ui.draw_rect(bx - 2, by - 2, bw + 4, bh + 4, *THEME["gold_soft"], thickness=2)
                self.ui.draw_text(self.ui.font_md, "Play Video", bx + 18, by + 9, color=THEME["bg"])

        scroll_tag = f"  [Stick/L1/R1] Scroll ({self.detail_scroll + 1}/{self.detail_max_scroll + 1})" if getattr(self, "detail_max_scroll", 0) > 0 else ""
        self.draw_footer(self.status_msg or f"{os.path.basename(item['path'])}{scroll_tag}")
        self.ui.present()

    def render_scrape_manager(self):
        self.ui.clear()
        key = self.config.get("tmdb_api_key", "").strip()
        header_title = f"TMDB API Key: {key}" if key else "No TMDB API Key found!"
        self.draw_header(header_title, "[START] Run Scrape   [B] Back")

        all_folders = []
        for root in MEDIA_ROOTS:
            if os.path.isdir(root):
                for entry in sorted(os.listdir(root)):
                    full = os.path.join(root, entry)
                    if os.path.isdir(full) and entry.lower() in SCRAPABLE_NAMES and folder_has_media(full):
                        all_folders.append(full)

        lang_code = self.config.get("scrape_language", "auto")
        lang_disp = dict(SCRAPE_LANGUAGES).get(lang_code, lang_code)
        y0 = 50
        self.ui.fill_rect(16, y0 - 2, SCREEN_W - 32, 30, *(THEME["panel_hi"] if self.sel_idx == 0 else THEME["panel"]))
        if self.sel_idx == 0:
            self.ui.draw_rect(16, y0 - 2, SCREEN_W - 32, 30, *THEME["gold"], thickness=2)
        self.ui.draw_text(
            self.ui.font_md,
            f"[LANG] Scrape Language: {lang_disp}",
            24,
            y0 + 3,
            color=THEME["gold_soft"] if self.sel_idx == 0 else THEME["text"],
            max_w=SCREEN_W - 48,
        )

        # Item 6: Legend for Scrape Language
        if lang_code == "auto":
            legend_txt = "Legend: Auto-Detect matches each title to its TMDB language automatically."
        else:
            legend_txt = f"Legend: Forces titles, synopses & logos to {lang_disp} when available."
        self.ui.draw_text(self.ui.font_sm, legend_txt, 20, y0 + 33, color=THEME["text_muted"], max_w=SCREEN_W - 40)

        selected_set = set(self.config.get("scrape_folders", []))
        for idx, folder in enumerate(all_folders[:9]):
            row_idx = idx + 1
            y = 108 + idx * 32
            is_cur = (row_idx == self.sel_idx)
            self.ui.fill_rect(16, y - 2, SCREEN_W - 32, 28, *(THEME["panel_hi"] if is_cur else THEME["panel"]))
            if is_cur:
                self.ui.draw_rect(16, y - 2, SCREEN_W - 32, 28, *THEME["gold"], thickness=2)
            checked = "[X]" if folder in selected_set else "[  ]"
            self.ui.draw_text(
                self.ui.font_md,
                f"{checked}  {os.path.basename(folder)}  ({folder})",
                24,
                y + 2,
                color=THEME["gold_soft"] if is_cur else THEME["text"],
                max_w=SCREEN_W - 48,
            )

        self.draw_footer(self.status_msg or "[A] Select/Toggle  [START] Scrape  [SELECT] Clean Unused  [B] Back")
        self.ui.present()
        return all_folders

    def confirm_dialog(self, title, message):
        """Displays a modal Yes/No confirmation box. Returns True if [A] pressed, False if [B]."""
        bw, bh = 460, 150
        bx = (SCREEN_W - bw) // 2
        by = (SCREEN_H - bh) // 2

        while True:
            self.ui.fill_rect(0, 0, SCREEN_W, SCREEN_H, 5, 12, 24, a=195)
            self.ui.fill_rect(bx, by, bw, bh, *THEME["panel"], a=255)
            self.ui.draw_rect(bx, by, bw, bh, *THEME["gold"], thickness=2)

            self.ui.draw_text(self.ui.font_lg, title, bx + 20, by + 16, color=THEME["gold"], max_w=bw - 40)
            self.ui.draw_wrapped(self.ui.font_md, message, bx + 20, by + 52, bw - 40, max_lines=3, line_h=20, color=THEME["text"])

            self.ui.fill_rect(bx + 20, by + bh - 42, 195, 28, *THEME["gold"])
            self.ui.draw_text(self.ui.font_sm, "[A] Yes, Confirm", bx + 56, by + bh - 35, color=THEME["bg"])

            self.ui.fill_rect(bx + bw - 215, by + bh - 42, 195, 28, *THEME["panel_hi"])
            self.ui.draw_rect(bx + bw - 215, by + bh - 42, 195, 28, *THEME["gold"], thickness=1)
            self.ui.draw_text(self.ui.font_sm, "[B] No, Cancel", bx + bw - 165, by + bh - 35, color=THEME["text"])

            self.ui.present()

            for act in self.ui.poll_input():
                if act == "A":
                    return True
                elif act in ("B", "QUIT"):
                    return False

    def resume_choice_dialog(self, title):
        """Prompts Resume vs Play From Beginning for list-view videos. Returns 'resume', 'restart', or None."""
        bw, bh = 420, 178
        bx = (SCREEN_W - bw) // 2
        by = (SCREEN_H - bh) // 2
        choice = 0

        while True:
            self.ui.fill_rect(0, 0, SCREEN_W, SCREEN_H, 5, 12, 24, a=195)
            self.ui.fill_rect(bx, by, bw, bh, *THEME["panel"], a=255)
            self.ui.draw_rect(bx, by, bw, bh, *THEME["gold"], thickness=2)

            self.ui.draw_text(self.ui.font_md, title, bx + 20, by + 16, color=THEME["gold"], max_w=bw - 40)

            opts = ["Resume Playback", "Play From Beginning"]
            for idx, label in enumerate(opts):
                oy = by + 54 + idx * 46
                sel = (idx == choice)
                self.ui.fill_rect(bx + 20, oy, bw - 40, 36, *(THEME["gold"] if sel else THEME["panel_hi"]))
                if sel:
                    self.ui.draw_rect(bx + 18, oy - 2, bw - 36, 40, *THEME["gold_soft"], thickness=2)
                self.ui.draw_text(self.ui.font_md, label, bx + 36, oy + 8, color=THEME["bg"] if sel else THEME["text"])

            self.draw_footer("[UP/DOWN] Select   [A] Confirm   [B] Cancel")
            self.ui.present()

            for act in self.ui.poll_input():
                if act in ("UP", "DOWN"):
                    choice = 1 - choice
                elif act == "A":
                    return "restart" if choice == 1 else "resume"
                elif act in ("B", "QUIT"):
                    return None

    def context_menu(self, title, options):
        """Displays a centered pop-up context menu. options = list of (action_id, label). Returns action_id or None."""
        if not options:
            return None
        idx = 0
        bw = 400
        row_h = 38
        bh = 58 + len(options) * row_h
        bx = (SCREEN_W - bw) // 2
        by = (SCREEN_H - bh) // 2

        while True:
            self.ui.fill_rect(0, 0, SCREEN_W, SCREEN_H, 5, 12, 24, a=195)
            self.ui.fill_rect(bx, by, bw, bh, *THEME["panel"], a=255)
            self.ui.draw_rect(bx, by, bw, bh, *THEME["gold"], thickness=2)

            self.ui.draw_text(self.ui.font_lg, title, bx + 18, by + 14, color=THEME["gold"], max_w=bw - 36)

            for i, (_, label) in enumerate(options):
                oy = by + 48 + i * row_h
                sel = (i == idx)
                self.ui.fill_rect(bx + 16, oy, bw - 32, row_h - 4, *(THEME["gold"] if sel else THEME["panel_hi"]))
                if sel:
                    self.ui.draw_rect(bx + 14, oy - 2, bw - 28, row_h, *THEME["gold_soft"], thickness=2)
                self.ui.draw_text(self.ui.font_md, label, bx + 28, oy + 7, color=THEME["bg"] if sel else THEME["text"])

            self.draw_footer("[UP/DOWN] Move   [A] Select   [B / START] Close")
            self.ui.present()

            for act in self.ui.poll_input():
                if act == "UP":
                    idx = (idx - 1) % len(options)
                elif act == "DOWN":
                    idx = (idx + 1) % len(options)
                elif act == "A":
                    return options[idx][0]
                elif act in ("B", "START", "QUIT"):
                    return None

    def pick_file(self, title, start_dir, allowed_exts):
        """Modal file browser for selecting a file with allowed_exts (e.g. {'.txt'} or {'.xml', '.txt'})."""
        cur_dir = start_dir if os.path.isdir(start_dir) else "/mnt"
        idx = 0

        def list_entries(d):
            entries = []
            parent = os.path.dirname(d)
            if parent and parent != d and os.path.isdir(parent):
                entries.append({"name": ".. (Parent Folder)", "path": parent, "is_dir": True})
            if os.path.isdir(d):
                for name in sorted(os.listdir(d)):
                    full = os.path.join(d, name)
                    if os.path.isdir(full):
                        entries.append({"name": f"[DIR] {name}", "path": full, "is_dir": True})
                    elif os.path.splitext(name)[1].lower() in allowed_exts:
                        entries.append({"name": name, "path": full, "is_dir": False})
            return entries

        entries = list_entries(cur_dir)

        while True:
            self.ui.clear()
            self.draw_header(title, "[A] Select   [B] Cancel")
            self.ui.draw_text(self.ui.font_sm, f"Path: {cur_dir}", 20, 48, color=THEME["text_muted"], max_w=600)

            lx, lw = 20, SCREEN_W - 40
            visible = 10
            start = max(0, idx - visible + 1)
            for row_i, i in enumerate(range(start, min(len(entries), start + visible))):
                it = entries[i]
                y = 74 + row_i * 36
                is_cur = (i == idx)
                self.ui.fill_rect(lx, y - 2, lw, 32, *(THEME["panel_hi"] if is_cur else THEME["panel"]))
                if is_cur:
                    self.ui.draw_rect(lx, y - 2, lw, 32, *THEME["gold"], thickness=2)
                col = THEME["gold_soft"] if is_cur else (THEME["gold"] if it["is_dir"] else THEME["text"])
                self.ui.draw_text(self.ui.font_md, it["name"], lx + 10, y + 5, color=col, max_w=lw - 20)

            self.draw_footer("[A] Open Folder / Pick File   [B] Cancel")
            self.ui.present()

            for act in self.ui.poll_input():
                if act == "UP" and entries:
                    idx = (idx - 1) % len(entries)
                elif act == "DOWN" and entries:
                    idx = (idx + 1) % len(entries)
                elif act == "A" and entries:
                    picked = entries[idx]
                    if picked["is_dir"]:
                        cur_dir = picked["path"]
                        entries = list_entries(cur_dir)
                        idx = 0
                    else:
                        return picked["path"]
                elif act in ("B", "QUIT"):
                    return None

    def show_splash(self, duration_ms=1800):
        if not os.path.exists(SPLASH_PATH):
            return
        self.ui.clear()
        self.ui.draw_image(SPLASH_PATH, 0, 0, SCREEN_W, SCREEN_H, fit_aspect=True)
        vw = self.ui.text_width(self.ui.font_sm, APP_VERSION)
        self.ui.draw_text(self.ui.font_sm, APP_VERSION, SCREEN_W - vw - 16, SCREEN_H - 26, color=THEME["gold_soft"])
        self.ui.present()

        elapsed = 0
        step = 50
        while elapsed < duration_ms:
            sdl.SDL_Delay(step)
            elapsed += step
            if self.ui.poll_input():
                break

        # Free splash texture from cache so it doesn't stay in RAM
        tex = self.ui.tex_cache.pop(SPLASH_PATH, None)
        if tex:
            sdl.SDL_DestroyTexture(tex)

    def show_mpv_controls_help(self):
        """Displays a scrollable window of the custom MPV button mapping."""
        controls = [
            ("UP", "Increase Volume"),
            ("DOWN", "Decrease Volume"),
            ("LEFT", "Rewind 30 Seconds"),
            ("RIGHT", "Forward 30 Seconds"),
            ("SELECT", "Toggle Available Subtitles"),
            ("START", "Play/Pause"),
            ("B", "Exit Video"),
            ("A", "Show Filename/Timestamp"),
            ("Y", "Enable/Disable Subtitles"),
            ("X", "Toggle Fullscreen/Widescreen"),
            ("L1", "Previous Chapter"),
            ("R1", "Next Chapter"),
            ("L2", "Rewind 5 Minutes"),
            ("R2", "Forward 5 Minutes"),
        ]
        scroll = 0
        visible = 9
        max_scroll = max(0, len(controls) - visible)

        while True:
            self.ui.clear()
            self.draw_header("MPV Controls")

            lx, lw = 24, SCREEN_W - 48
            for row_i, idx in enumerate(range(scroll, min(len(controls), scroll + visible))):
                btn, desc = controls[idx]
                y = 52 + row_i * 42
                self.ui.fill_rect(lx, y, lw, 36, *THEME["panel"])
                self.ui.draw_rect(lx, y, lw, 36, *THEME["gold"], thickness=1)

                # Gold button badge on left
                self.ui.fill_rect(lx + 8, y + 5, 96, 26, *THEME["gold"])
                bw = self.ui.text_width(self.ui.font_sm, btn)
                self.ui.draw_text(self.ui.font_sm, btn, lx + 8 + (96 - bw) // 2, y + 10, color=THEME["bg"])

                # Action description on right
                self.ui.draw_text(self.ui.font_md, desc, lx + 120, y + 8, color=THEME["text"], max_w=lw - 132)

            self.draw_footer(f"[UP/DOWN] Scroll ({scroll + 1}-{min(len(controls), scroll + visible)}/{len(controls)})   [B] Back")
            self.ui.present()

            for act in self.ui.poll_input():
                if act == "UP":
                    scroll = max(0, scroll - 1)
                elif act == "DOWN":
                    scroll = min(max_scroll, scroll + 1)
                elif act in ("B", "QUIT"):
                    return

    def run(self):
        self.show_splash()
        running = True
        while running:
            if self.screen in ("HOME", "BROWSE"):
                is_non_scrapable = (self.screen == "BROWSE") and self.nav_stack and (not is_scrapable_path(self.nav_stack[-1]))
                has_subdirs = any(it["is_dir"] for it in self.items)
                in_list_mode = is_non_scrapable and (not has_subdirs)
                title = "MuxCine" if self.screen == "HOME" else os.path.basename(self.nav_stack[-1])
                if in_list_mode:
                    self.render_list_view(title)
                    cols = 1
                else:
                    cols = self.render_grid(title) or 4

                for act in self.ui.poll_input():
                    self.status_msg = ""
                    if act == "QUIT":
                        running = False
                    elif act == "LEFT" and self.items and not in_list_mode:
                        self.sel_idx = (self.sel_idx - 1) % len(self.items)
                    elif act == "RIGHT" and self.items and not in_list_mode:
                        self.sel_idx = (self.sel_idx + 1) % len(self.items)
                    elif act == "UP" and self.items:
                        self.sel_idx = (self.sel_idx - cols) % len(self.items)
                    elif act == "DOWN" and self.items:
                        self.sel_idx = (self.sel_idx + cols) % len(self.items)
                    elif act == "A" and self.items:
                        chosen = self.items[self.sel_idx]
                        if chosen["is_dir"] and os.path.basename(chosen["path"]).lower() == "livetv":
                            saved_home_idx = self.sel_idx
                            self.ui.clear()
                            self.draw_header("Live TV Guide", "")
                            self.ui.draw_text(self.ui.font_md, "Fetching latest TV guide...", 40, 210, color=(110, 195, 255))
                            self.ui.present()
                            try:
                                url = self.config.get("xmltv_url", "")
                                self.guide_channels = fetch_and_load_xmltv(chosen["path"], url)
                                self.guide_ch_idx = 0
                                self.guide_prog_offset = 0
                                self.sel_stack = [saved_home_idx]
                                self.screen = "TV_GUIDE"
                            except Exception as e:
                                self.status_msg = f"Guide error: {e}"
                        elif chosen["is_dir"]:
                            self.sel_stack.append(self.sel_idx)
                            self.nav_stack.append(chosen["path"])
                            self.load_directory(chosen["path"])
                            self.screen = "BROWSE"
                        elif is_non_scrapable:
                            if get_watch_status(chosen["path"], self.library) == "in_progress":
                                res_act = self.resume_choice_dialog(chosen["title"])
                                if res_act == "resume":
                                    self.play_video_with_autoplay(chosen["path"], restart=False)
                                elif res_act == "restart":
                                    self.play_video_with_autoplay(chosen["path"], restart=True)
                            else:
                                self.play_video_with_autoplay(chosen["path"], restart=False)
                        else:
                            self.detail_item = chosen
                            self.detail_btn_idx = 0
                            self.detail_scroll = 0
                            self.status_msg = ""
                            self.screen = "DETAIL"
                    elif act == "B":
                        if self.screen == "BROWSE":
                            self.nav_stack.pop()
                            prev_idx = self.sel_stack.pop() if self.sel_stack else 0
                            if self.nav_stack:
                                self.load_directory(self.nav_stack[-1])
                            else:
                                self.load_home_folders()
                                self.screen = "HOME"
                            if self.items:
                                self.sel_idx = min(prev_idx, len(self.items) - 1)
                    elif act == "X":
                        if self.screen == "HOME" or (self.nav_stack and is_scrapable_path(self.nav_stack[-1])):
                            self.config, self.cfg_err = load_config()
                            self.sel_idx = 0
                            self.status_msg = ""
                            self.screen = "SCRAPE"
                    elif act == "Y":
                        if (self.screen == "HOME" or is_non_scrapable) and self.items:
                            chosen = self.items[self.sel_idx]
                            if chosen["is_dir"]:
                                self.open_poster_picker(chosen["path"])
                        elif in_list_mode:
                            if self.items and self.items[self.sel_idx]["is_dir"]:
                                self.open_poster_picker(self.items[self.sel_idx]["path"])
                            else:
                                self.open_poster_picker(self.nav_stack[-1])
                    elif act == "SELECT":
                        if self.screen == "BROWSE" and self.nav_stack and is_scrapable_path(self.nav_stack[-1]) and self.items:
                            chosen = self.items[self.sel_idx]
                            if self.confirm_dialog("Clear Metadata?", f"Delete scraped info & art for '{chosen['title']}'?"):
                                cleared = clear_item_metadata(chosen["path"], self.library, self.ui)
                                self.load_directory(self.nav_stack[-1])
                                self.status_msg = f"Deleted metadata for {chosen['title']} ({cleared} item{'s' if cleared != 1 else ''})"
                            else:
                                self.status_msg = "Cancelled."
                    elif act == "START":
                        chosen = self.items[self.sel_idx] if self.items else None
                        if self.screen == "HOME":
                            while True:
                                opts = []
                                if chosen and chosen["is_dir"]:
                                    opts.append(("set_poster", "Set Folder Poster"))
                                opts.append(("scrape_mgr", "Open Scrape Manager"))
                                opts.append(("refresh", "Refresh Home Folders"))
                                opts.append(("settings", "Settings  >"))
                                opts.append(("quit_app", "Quit MuxCine"))

                                choice = self.context_menu("Options", opts)
                                if choice is None:
                                    break
                                elif choice == "set_poster" and chosen:
                                    self.open_poster_picker(chosen["path"])
                                    break
                                elif choice == "scrape_mgr":
                                    self.config, self.cfg_err = load_config()
                                    self.sel_idx = 0
                                    self.status_msg = ""
                                    self.screen = "SCRAPE"
                                    break
                                elif choice == "refresh":
                                    self.load_home_folders()
                                    self.status_msg = "Folders refreshed."
                                    break
                                elif choice == "quit_app":
                                    running = False
                                    break
                                elif choice == "settings":
                                    while True:
                                        s_opts = []
                                        if self.config.get("custom_mpv_mapped"):
                                            s_opts.append(("view_mpv_map", "MPV Button Mapping"))
                                            s_opts.append(("restore_mpv_map", "Restore Default MPV Mapping"))
                                        else:
                                            s_opts.append(("apply_mpv_map", "Apply MPV Button Mapping"))
                                        ap_box = "[X]" if self.config.get("autoplay") else "[  ]"
                                        s_opts.append(("toggle_autoplay", f"{ap_box} Auto-Play Next Video"))

                                        s_choice = self.context_menu("Settings", s_opts)
                                        if s_choice is None:
                                            break
                                        elif s_choice == "view_mpv_map":
                                            self.show_mpv_controls_help()
                                        elif s_choice == "apply_mpv_map":
                                            if self.confirm_dialog(
                                                "Override MPV Buttons?",
                                                "Regular MuOS MPV button mappings will be overridden (a backup will be saved). Continue?",
                                            ):
                                                try:
                                                    cnt = apply_mpv_button_mapping()
                                                    self.config["custom_mpv_mapped"] = True
                                                    save_json(CONFIG_PATH, self.config)
                                                    self.status_msg = f"Applied {cnt} MPV config file(s) & backed up originals!"
                                                except Exception as e:
                                                    self.status_msg = f"MPV map error: {e}"
                                            else:
                                                self.status_msg = "Cancelled."
                                            break
                                        elif s_choice == "restore_mpv_map":
                                            if self.confirm_dialog(
                                                "Restore MPV Mapping?",
                                                "Restore your original backed-up MuOS MPV button configuration?",
                                            ):
                                                try:
                                                    cnt = restore_mpv_button_mapping()
                                                    self.config["custom_mpv_mapped"] = False
                                                    save_json(CONFIG_PATH, self.config)
                                                    self.status_msg = f"Restored {cnt} original MPV config file(s)!"
                                                except Exception as e:
                                                    self.status_msg = f"Restore error: {e}"
                                            else:
                                                self.status_msg = "Cancelled."
                                            break
                                        elif s_choice == "toggle_autoplay":
                                            new_ap = not bool(self.config.get("autoplay"))
                                            self.config["autoplay"] = new_ap
                                            save_json(CONFIG_PATH, self.config)
                        else:
                            opts = []
                            if is_non_scrapable:
                                if chosen and chosen["is_dir"]:
                                    opts.append(("set_poster", "Set Folder Poster"))
                                elif chosen and not chosen["is_dir"]:
                                    opts.append(("toggle_watch", "Toggle Watched / Unwatched"))
                                    if get_watch_status(chosen["path"], self.library) == "in_progress":
                                        opts.append(("reset_resume", "Reset Resume Position"))
                                    opts.append(("delete_file", "Delete File From SD Card"))
                            else:
                                if chosen and not chosen["is_dir"]:
                                    opts.append(("toggle_watch", "Toggle Watched / Unwatched"))
                                if chosen:
                                    opts.append(("clear_meta", "Clear Item Metadata"))
                                if chosen and not chosen["is_dir"]:
                                    opts.append(("delete_file", "Delete File From SD Card"))
                                opts.append(("scrape_mgr", "Open Scrape Manager"))
                            ap_box = "[X]" if self.config.get("autoplay") else "[  ]"
                            opts.append(("toggle_autoplay", f"{ap_box} Auto-Play Next Video"))

                            while True:
                                choice = self.context_menu("Options", opts)
                                if choice is None:
                                    break
                                elif choice == "set_poster" and chosen:
                                    self.open_poster_picker(chosen["path"])
                                    break
                                elif choice == "scrape_mgr":
                                    self.config, self.cfg_err = load_config()
                                    self.sel_idx = 0
                                    self.status_msg = ""
                                    self.screen = "SCRAPE"
                                    break
                                elif choice == "toggle_watch" and chosen:
                                    state = toggle_watched_status(chosen["path"], self.library)
                                    self.status_msg = f"Marked as {state}"
                                    break
                                elif choice == "reset_resume" and chosen:
                                    wl = get_watch_later_path(chosen["path"])
                                    if os.path.exists(wl):
                                        os.remove(wl)
                                    self.status_msg = "Resume position cleared."
                                    break
                                elif choice == "clear_meta" and chosen:
                                    if self.confirm_dialog("Clear Metadata?", f"Delete scraped info & art for '{chosen['title']}'?"):
                                        cleared = clear_item_metadata(chosen["path"], self.library, self.ui)
                                        self.load_directory(self.nav_stack[-1])
                                        self.status_msg = f"Deleted metadata for {chosen['title']} ({cleared} item{'s' if cleared != 1 else ''})"
                                    else:
                                        self.status_msg = "Cancelled."
                                    break
                                elif choice == "delete_file" and chosen and not chosen["is_dir"]:
                                    if self.confirm_dialog(
                                        "Delete File?",
                                        "File will be deleted from SD Card. This is non-reversible. Are you sure you want to delete this file?",
                                    ):
                                        try:
                                            prev_idx = self.sel_idx
                                            del_title = chosen["title"]
                                            delete_media_file(chosen["path"], self.library, self.ui)
                                            if self.nav_stack:
                                                self.load_directory(self.nav_stack[-1])
                                            else:
                                                self.load_home_folders()
                                            if self.items:
                                                self.sel_idx = min(prev_idx, len(self.items) - 1)
                                            self.status_msg = f"Deleted: {del_title}"
                                        except Exception as e:
                                            self.status_msg = f"Delete failed: {e}"
                                        break
                                elif choice == "toggle_autoplay":
                                    new_ap = not bool(self.config.get("autoplay"))
                                    self.config["autoplay"] = new_ap
                                    save_json(CONFIG_PATH, self.config)
                                    ap_box = "[X]" if new_ap else "[  ]"
                                    opts = [
                                        ("toggle_autoplay", f"{ap_box} Auto-Play Next Video") if k == "toggle_autoplay" else (k, lbl)
                                        for k, lbl in opts
                                    ]

            elif self.screen == "DETAIL":
                self.render_detail()
                is_resumable = (get_watch_status(self.detail_item["path"], self.library) == "in_progress")
                for act in self.ui.poll_input():
                    if act == "QUIT":
                        running = False
                    elif act in ("L1", "L2", "STICK_UP"):
                        self.detail_scroll = max(0, self.detail_scroll - 1)
                    elif act in ("R1", "R2", "STICK_DOWN"):
                        self.detail_scroll = min(getattr(self, "detail_max_scroll", 0), self.detail_scroll + 1)
                    elif act in ("UP", "DOWN", "LEFT", "RIGHT") and is_resumable:
                        self.detail_btn_idx = 1 - self.detail_btn_idx
                    elif act in ("A", "START"):
                        restart = is_resumable and (self.detail_btn_idx == 1)
                        self.play_video_with_autoplay(self.detail_item["path"], restart=restart)
                        self.detail_btn_idx = 0
                    elif act == "B":
                        self.detail_btn_idx = 0
                        self.detail_scroll = 0
                        self.status_msg = ""
                        self.screen = "BROWSE" if self.nav_stack else "HOME"

            elif self.screen == "SCRAPE":
                folders = self.render_scrape_manager()
                total_rows = len(folders) + 1
                for act in self.ui.poll_input():
                    if act == "QUIT":
                        running = False
                    elif act == "UP":
                        self.sel_idx = (self.sel_idx - 1) % total_rows
                    elif act == "DOWN":
                        self.sel_idx = (self.sel_idx + 1) % total_rows
                    elif act == "A":
                        if self.sel_idx == 0:
                            picked_lang = self.context_menu("Select Scrape Language", SCRAPE_LANGUAGES)
                            if picked_lang:
                                self.config["scrape_language"] = picked_lang
                                save_json(CONFIG_PATH, self.config)
                                self.status_msg = f"Scrape language set to {dict(SCRAPE_LANGUAGES).get(picked_lang, picked_lang)}"
                        elif folders:
                            f = folders[self.sel_idx - 1]
                            lst = self.config.setdefault("scrape_folders", [])
                            if f in lst:
                                lst.remove(f)
                            else:
                                lst.append(f)
                            save_json(CONFIG_PATH, self.config)
                    elif act == "START":
                        self.status_msg = scrape_selected_folders(self.ui, self.config, self.library)
                        if self.nav_stack:
                            self.load_directory(self.nav_stack[-1])
                        else:
                            self.load_home_folders()
                    elif act == "SELECT":
                        if self.confirm_dialog("Clean Unused Data?", "Delete metadata for missing files & unused cached art?"):
                            rem_entries, rem_imgs = cleanup_orphaned_library(self.library)
                            self.status_msg = f"Deleted {rem_entries} missing entr{'ies' if rem_entries != 1 else 'y'} & {rem_imgs} unused image{'s' if rem_imgs != 1 else ''}"
                        else:
                            self.status_msg = "Cleanup cancelled."
                    elif act == "B":
                        self.sel_idx = 0
                        self.screen = "BROWSE" if self.nav_stack else "HOME"

            elif self.screen == "POSTER_PICKER":
                self.render_poster_picker()
                for act in self.ui.poll_input():
                    if act == "QUIT":
                        running = False
                    elif act == "UP" and self.picker_items:
                        self.sel_idx = (self.sel_idx - 1) % len(self.picker_items)
                    elif act == "DOWN" and self.picker_items:
                        self.sel_idx = (self.sel_idx + 1) % len(self.picker_items)
                    elif act == "A" and self.picker_items:
                        picked = self.picker_items[self.sel_idx]
                        if picked["is_dir"]:
                            self.load_picker_dir(picked["path"])
                        else:
                            entry = self.library.setdefault(self.poster_target, {})
                            entry["poster"] = picked["path"]
                            save_json(LIBRARY_PATH, self.library)
                            self.status_msg = f"Poster updated for {os.path.basename(self.poster_target)}"
                            if self.nav_stack:
                                self.load_directory(self.nav_stack[-1])
                                self.screen = "BROWSE"
                            else:
                                self.load_home_folders()
                                self.screen = "HOME"
                    elif act == "B":
                        self.sel_idx = 0
                        self.screen = "BROWSE" if self.nav_stack else "HOME"
                        
            elif self.screen == "TV_GUIDE":
                self.render_tv_guide()
                for act in self.ui.poll_input():
                    if act == "QUIT":
                     running = False
                    elif act == "UP" and self.guide_channels:
                        self.guide_ch_idx = (self.guide_ch_idx - 1) % len(self.guide_channels)
                        self.guide_prog_offset = 0
                    elif act == "DOWN" and self.guide_channels:
                        self.guide_ch_idx = (self.guide_ch_idx + 1) % len(self.guide_channels)
                        self.guide_prog_offset = 0
                    elif act == "LEFT":
                        self.guide_prog_offset -= 1
                    elif act == "RIGHT":
                        self.guide_prog_offset += 1
                    elif act == "A" and self.guide_channels:
                        playable = [
                            (ch["name"], ch["m3u_path"])
                            for ch in self.guide_channels
                            if ch.get("m3u_path") and os.path.exists(ch["m3u_path"])
                        ]
                        cur_m3u = self.guide_channels[self.guide_ch_idx].get("m3u_path")
                        if cur_m3u and os.path.exists(cur_m3u):
                            start_idx = next(
                                (i for i, (_, p) in enumerate(playable) if p == cur_m3u),
                                0,
                            )
                            self.launch_mpv(cur_m3u, playlist_paths=playable, start_index=start_idx)
                    elif act == "B":
                        self.screen = "BROWSE" if self.nav_stack else "HOME"
                    elif act == "START":
                        choice = self.context_menu("TV Guide Options", [
                            ("refresh_guide", "Refresh TV Guide"),
                            ("replace_guide", "Replace TV Guide (.xml / .txt)"),
                            ("jump_now", "Jump to Current Time"),
                        ])
                        livetv_dir = "/mnt/mmc/ROMS/Videos/LiveTV"
                        for r in MEDIA_ROOTS:
                            cand = os.path.join(r, "LiveTV")
                            if os.path.isdir(cand):
                                livetv_dir = cand
                                break
                        if choice == "refresh_guide":
                            try:
                                url = self.config.get("xmltv_url", "")
                                self.guide_channels = fetch_and_load_xmltv(livetv_dir, url)
                                self.guide_prog_offset = 0
                            except Exception as e:
                                self.status_msg = f"Guide refresh failed: {e}"
                        elif choice == "replace_guide":
                            picked = self.pick_file("Select XMLTV (.xml) or URL (.txt)", "/mnt/mmc", {".xml", ".txt", ".url"})
                            if picked:
                                try:
                                    if os.path.splitext(picked)[1].lower() in {".txt", ".url"}:
                                        with open(picked, "r", encoding="utf-8", errors="ignore") as f:
                                            new_src = f.readline().strip()
                                    else:
                                        new_src = picked
                                    if new_src:
                                        self.config["xmltv_url"] = new_src
                                        save_json(CONFIG_PATH, self.config)
                                        self.guide_channels = fetch_and_load_xmltv(livetv_dir, new_src)
                                        self.guide_ch_idx = 0
                                        self.guide_prog_offset = 0
                                except Exception as e:
                                    self.status_msg = f"Replace guide failed: {e}"
                        elif choice == "jump_now":
                            self.guide_prog_offset = 0

        self.ui.cleanup()

if __name__ == "__main__":
    MuxCineApp().run()
