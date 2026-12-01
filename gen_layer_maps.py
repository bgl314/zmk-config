#!/usr/bin/env python3
"""
gen_layer_maps.py - render each layer of a ZMK keymap as two small 1-bit maps
(left half, right half) and emit them as a C header for a display widget.

    python3 gen_layer_maps.py config/corne.keymap -o config/layer_maps.h \
            --preview preview.png [--thumbs]

Needs Pillow (only for --preview). No C preprocessor required: every binding
in a ZMK keymap starts with '&', so layers are tokenised by splitting on it.
"""
import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# --------------------------------------------------------------------------
# Layout - edit to taste
# --------------------------------------------------------------------------
CELL_W, CELL_H = 13, 17   # one key cell; its last column/row is the dotted border
GRID_COLS = 5             # columns per half (outer pinky column is skipped)
MAIN_ROWS = 3

# Positions inside a layer's `bindings` for a 42-key Corne keymap: 6 columns
# x 3 rows per half, then 3 thumbs per half. The outermost column of each half
# (0 and 11 in a row) does not exist on a 36-key board, so it is skipped.
KEYS_PER_LAYER = 42
LEFT_MAIN = [[12 * r + c for c in range(1, 6)] for r in range(3)]
RIGHT_MAIN = [[12 * r + c for c in range(6, 11)] for r in range(3)]
LEFT_THUMBS = [36, 37, 38]
RIGHT_THUMBS = [39, 40, 41]

# label in your keymap -> (3-char header name, 2-char name on layer keys, full name)
LAYER_NAMES = {
    "CMAK": ("COL", "CM", "COLEMAK"),
    "GAMES": ("GAM", "GM", "GAMES"),
    "GM_QWE": ("QWE", "QW", "QWERTY"),
    "GM_ALT": ("ALT", "AL", "GAMEALT"),
    "12345": ("NUM", "12", "123456"),
    "squeak!": ("MSE", "MS", "MOUSE"),     # guess - not in your list
    "NAV": ("NAV", "NV", "NAV"),
    "ADJUST": ("ADJ", "AJ", "ADJUST"),
    "PWD": ("PWD", "PW", "PWD"),
}

# Custom behaviors from your keymap: name -> (text, has_second_action)
CUSTOM = {
    "z_ret": ("Z", True),
    "td_paren": ("()", False),
    "td_cbr": ("{}", False),
    "td_bkt": ("[]", False),
    "td_ltgt": ("<>", False),
    "caps_word": ("CW", False),
    "pwd_d": ("PD", False),
    "pwd_s": ("PS", False),
    "pwd_n": ("PN", False),
    "pwd_l": ("PL", False),
}

# behaviors whose params are (hold, tap)
HOLD_TAPS = {"lt", "mt", "hml", "hmr", "hhm", "tm"}
LAYER_BEHAVIORS = {"mo", "to", "sl", "tog"}
MARK_HOLD = False         # underline the glyph of hold-tap keys

# --------------------------------------------------------------------------
# 3x5 pixel font
# --------------------------------------------------------------------------
SP, UP, DN, LT_, RT_ = "\u2423", "\u2191", "\u2193", "\u2190", "\u2192"
FONT = {
    "A": (".#.", "#.#", "###", "#.#", "#.#"),
    "B": ("##.", "#.#", "##.", "#.#", "##."),
    "C": (".##", "#..", "#..", "#..", ".##"),
    "D": ("##.", "#.#", "#.#", "#.#", "##."),
    "E": ("###", "#..", "##.", "#..", "###"),
    "F": ("###", "#..", "##.", "#..", "#.."),
    "G": (".##", "#..", "#.#", "#.#", ".##"),
    "H": ("#.#", "#.#", "###", "#.#", "#.#"),
    "I": ("###", ".#.", ".#.", ".#.", "###"),
    "J": ("..#", "..#", "..#", "#.#", ".#."),
    "K": ("#.#", "#.#", "##.", "#.#", "#.#"),
    "L": ("#..", "#..", "#..", "#..", "###"),
    "M": ("#.#", "###", "###", "#.#", "#.#"),
    "N": ("##.", "#.#", "#.#", "#.#", "#.#"),
    "O": (".#.", "#.#", "#.#", "#.#", ".#."),
    "P": ("##.", "#.#", "##.", "#..", "#.."),
    "Q": (".#.", "#.#", "#.#", "##.", ".##"),
    "R": ("##.", "#.#", "##.", "#.#", "#.#"),
    "S": (".##", "#..", ".#.", "..#", "##."),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "U": ("#.#", "#.#", "#.#", "#.#", "###"),
    "V": ("#.#", "#.#", "#.#", "#.#", ".#."),
    "W": ("#.#", "#.#", "###", "###", "#.#"),
    "X": ("#.#", "#.#", ".#.", "#.#", "#.#"),
    "Y": ("#.#", "#.#", ".#.", ".#.", ".#."),
    "Z": ("###", "..#", ".#.", "#..", "###"),
    "0": ("###", "#.#", "#.#", "#.#", "###"),
    "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("##.", "..#", ".#.", "#..", "###"),
    "3": ("##.", "..#", ".#.", "..#", "##."),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "##.", "..#", "##."),
    "6": (".##", "#..", "###", "#.#", "###"),
    "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "#.#", "###", "#.#", "###"),
    "9": ("###", "#.#", "###", "..#", "##."),
    "-": ("...", "...", "###", "...", "..."),
    "+": ("...", ".#.", "###", ".#.", "..."),
    "=": ("...", "###", "...", "###", "..."),
    "/": ("..#", "..#", ".#.", "#..", "#.."),
    "\\": ("#..", "#..", ".#.", "..#", "..#"),
    ",": ("...", "...", "...", ".#.", "#.."),
    ".": ("...", "...", "...", "...", ".#."),
    ";": ("...", ".#.", "...", ".#.", "#.."),
    ":": ("...", ".#.", "...", ".#.", "..."),
    "'": (".#.", ".#.", "...", "...", "..."),
    '"': ("#.#", "#.#", "...", "...", "..."),
    "`": ("#..", ".#.", "...", "...", "..."),
    "[": ("##.", "#..", "#..", "#..", "##."),
    "]": (".##", "..#", "..#", "..#", ".##"),
    "(": (".#.", "#..", "#..", "#..", ".#."),
    ")": (".#.", "..#", "..#", "..#", ".#."),
    "{": (".##", ".#.", "##.", ".#.", ".##"),
    "}": ("##.", ".#.", ".##", ".#.", "##."),
    "<": ("..#", ".#.", "#..", ".#.", "..#"),
    ">": ("#..", ".#.", "..#", ".#.", "#.."),
    "!": (".#.", ".#.", ".#.", "...", ".#."),
    "@": (".#.", "#.#", "###", "#..", ".##"),
    "#": ("#.#", "###", "#.#", "###", "#.#"),
    "$": (".##", "##.", ".#.", ".##", "##."),
    "%": ("#.#", "..#", ".#.", "#..", "#.#"),
    "^": (".#.", "#.#", "...", "...", "..."),
    "&": (".#.", "#.#", ".#.", "#.#", ".##"),
    "*": ("#.#", ".#.", "###", ".#.", "#.#"),
    "_": ("...", "...", "...", "...", "###"),
    "|": (".#.", ".#.", ".#.", ".#.", ".#."),
    "~": ("...", ".##", "##.", "...", "..."),
    "?": ("##.", "..#", ".#.", "...", ".#."),
    SP: ("...", "...", "#.#", "#.#", "###"),
    # arrows are 5 wide
    UP: ("..#..", ".###.", "#.#.#", "..#..", "..#.."),
    DN: ("..#..", "..#..", "#.#.#", ".###.", "..#.."),
    LT_: ("..#..", ".#...", "#####", ".#...", "..#.."),
    RT_: ("..#..", "...#.", "#####", "...#.", "..#.."),
}
for _k, _v in FONT.items():
    assert len(_v) == 5 and len({len(r) for r in _v}) == 1, f"bad glyph {_k!r}"

# --------------------------------------------------------------------------
# Keycode -> label
# --------------------------------------------------------------------------
KC = {
    "SQT": "'", "DQT": '"', "COMMA": ",", "DOT": ".", "FSLH": "/", "BSLH": "\\",
    "SEMI": ";", "COLON": ":", "MINUS": "-", "EQUAL": "=", "LBKT": "[", "RBKT": "]",
    "LBRC": "{", "RBRC": "}", "LPAR": "(", "RPAR": ")", "GRAVE": "`", "TILDE": "~",
    "EXCL": "!", "AT": "@", "HASH": "#", "DLLR": "$", "PRCNT": "%", "CARET": "^",
    "AMPS": "&", "STAR": "*", "UNDER": "_", "PLUS": "+", "PIPE": "|", "LT": "<",
    "GT": ">", "QMARK": "?",
    "TAB": "TAB", "ESC": "ESC", "BSPC": "BS", "BKSP": "BS", "DEL": "DEL",
    "RET": "RET", "RETURN": "RET", "ENTER": "RET", "SPACE": SP, "SPC": SP,
    "CAPS": "CP", "KP_NUM": "NM", "KP_DIVIDE": "/", "KP_MULTIPLY": "*",
    "KP_MINUS": "-", "KP_PLUS": "+", "KP_EQUAL": "=", "KP_DOT": ".",
    "C_VOL_UP": "V+", "C_VOL_DN": "V-", "C_MUTE": "MUT",
    "PG_UP": "PU", "PG_DN": "PD", "HOME": "HM", "END": "END",
    "UP": UP, "DOWN": DN, "LEFT": LT_, "RIGHT": RT_,
    "PSCRN": "PS", "INSERT": "IN",
    "LSHFT": "SH", "RSHFT": "SH", "LCTRL": "CT", "RCTRL": "CT",
    "LCTL": "CT", "RCTL": "CT", "LALT": "AL", "RALT": "AL",
    "LGUI": "GU", "RGUI": "GU",
}
MOUSE_BTN = {"LCLK": "LB", "MCLK": "MB", "RCLK": "RB"}


def kc_text(kc):
    kc = kc.strip()
    m = re.fullmatch(r"([LR])([CSAG])\((.+)\)", kc)
    if m:  # modifier wrapper, e.g. LC(Z) -> ^Z
        return {"C": "^", "S": "+", "A": "A", "G": "G"}[m.group(2)] + kc_text(m.group(3))
    if kc in KC:
        return KC[kc]
    if re.fullmatch(r"[A-Z]", kc):
        return kc
    m = re.fullmatch(r"(?:KP_)?N(\d)", kc)
    if m:
        return m.group(1)
    if re.fullmatch(r"F\d{1,2}", kc):
        return kc[1:]           # F-keys show just the number
    return kc[:3].upper()


@dataclass
class Key:
    text: str = ""
    kind: str = "key"      # key | trans | none | layer | sticky
    hold: bool = False     # has a second (hold / double-tap) action
    big: bool = False      # force 2x even for multi-character text (F-keys)


def direction(token):
    return KC.get(token.split("_")[-1], "?")


def convert(name, params, resolve_layer):
    """One '&name p1 p2' binding -> Key."""
    if name == "trans":
        return Key(kind="trans")
    if name == "none":
        return Key(kind="none")
    if name == "kp":
        return Key(kc_text(params[0]), big=bool(re.fullmatch(r"F\d{1,2}", params[0])))
    if name in LAYER_BEHAVIORS:
        return Key(resolve_layer(params[0])[1], "layer")
    if name in HOLD_TAPS:
        return Key(kc_text(params[1]), hold=True)
    if name == "sk":
        return Key(kc_text(params[0])[:2], "sticky")
    if name == "bt":
        cmd = params[0]
        t = {"BT_PRV": "B<", "BT_NXT": "B>", "BT_CLR": "BC", "BT_CLR_ALL": "BCA"}.get(cmd)
        if cmd == "BT_SEL":
            t = "B" + (params[1] if len(params) > 1 else "?")
        return Key(t or "BT")
    if name == "mmv":
        return Key(direction(params[0]))
    if name == "msc":
        return Key("S" + direction(params[0]))
    if name == "mkp":
        return Key(MOUSE_BTN.get(params[0], params[0][:2]))
    if name in CUSTOM:
        text, hold = CUSTOM[name]
        return Key(text, hold=hold)
    return Key(name[:3].upper())


# --------------------------------------------------------------------------
# Keymap parsing
# --------------------------------------------------------------------------
def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def parse_keymap(text):
    t = strip_comments(text)
    defines = {m.group(1): int(m.group(2))
               for m in re.finditer(r"^\s*#define\s+(\w+)\s+(\d+)\s*$", t, re.M)}
    m = re.search(r'compatible\s*=\s*"zmk,keymap"\s*;', t)
    if not m:
        sys.exit("error: no node with compatible = \"zmk,keymap\" found")
    layers = []
    for node in re.finditer(r"([\w-]+)\s*\{(.*?)\}\s*;", t[m.end():], re.S):
        body = node.group(2)
        b = re.search(r"bindings\s*=\s*<(.*?)>\s*;", body, re.S)
        if not b:
            continue
        label = re.search(r'label\s*=\s*"([^"]*)"', body)
        # every binding starts with '&', so split on it
        bindings = [tok.split() for tok in b.group(1).split("&")[1:]]
        layers.append({"node": node.group(1),
                       "label": label.group(1) if label else node.group(1),
                       "bindings": bindings})
    return defines, layers


def layer_names(label):
    if label in LAYER_NAMES:
        return LAYER_NAMES[label]
    alnum = re.sub(r"[^A-Za-z0-9]", "", label).upper()
    return alnum[:3], alnum[:2], alnum[:8]


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
class Bitmap:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[0] * w for _ in range(h)]

    def set(self, x, y, v=1):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = v

    def rect(self, x0, y0, x1, y1, v=1, fill=False):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if fill or y in (y0, y1) or x in (x0, x1):
                    self.set(x, y, v)

    def pack(self):
        """MSB-first, rows padded to 4-byte aligned stride (LVGL 9), 1 = ink."""
        raw_stride = (self.w + 7) // 8
        stride = (raw_stride + 3) & ~3  # round up to multiple of 4 bytes (9 -> 12)
        pad = stride - raw_stride
        out = bytearray()
        for row in self.px:
            for bx in range(raw_stride):
                b = 0
                for i in range(8):
                    x = bx * 8 + i
                    b = (b << 1) | (row[x] if x < self.w else 0)
                out.append(b)
            out.extend(b"\x00" * pad)
        return bytes(out)


def glyph(ch):
    return FONT.get(ch, FONT["?"])


def text_width(txt, s, gap=None):
    """Scaled glyph widths plus `gap` real pixels between glyphs (default: s)."""
    gap = s if gap is None else gap
    return sum(len(glyph(c)[0]) for c in txt) * s + (len(txt) - 1) * gap


def draw_text(bm, x, y, txt, s, v=1, gap=None, sy=None):
    """s = horizontal scale, sy = vertical scale (default s)."""
    gap = s if gap is None else gap
    sy = s if sy is None else sy
    for ch in txt:
        for ry, row in enumerate(glyph(ch)):
            for rx, c in enumerate(row):
                if c == "#":
                    for dy in range(sy):
                        for dx in range(s):
                            bm.set(x + rx * s + dx, y + ry * sy + dy, v)
        x += len(glyph(ch)[0]) * s + gap


def draw_key(bm, cx, cy, key):
    x0, y0 = cx * CELL_W, cy * CELL_H
    iw, ih = CELL_W - 1, CELL_H - 1          # interior; last col/row is the border
    if key.kind == "none":
        return
    if key.kind == "trans":
        bm.set(x0 + iw // 2, y0 + ih // 2)
        return
    txt = key.text
    scale = sy = 2 if key.kind == "key" and (len(txt) == 1 or key.big) else 1
    gap = scale
    if key.big and len(txt) > 1:   # 2-digit F-keys: full height, normal width
        scale, gap = 1, 1
    tw, th = text_width(txt, scale, gap), 5 * sy
    tx, ty = x0 + (iw - tw) // 2, y0 + (ih - th) // 2
    if key.kind == "layer":                   # inverted button
        bm.rect(x0 + 1, y0 + 2, x0 + iw - 2, y0 + ih - 3, fill=True)
        draw_text(bm, tx, ty, txt, 1, v=0)
        return
    if key.kind == "sticky":                  # boxed
        bm.rect(x0 + 1, y0 + 2, x0 + iw - 2, y0 + ih - 3)
        draw_text(bm, tx, ty, txt, 1)
        return
    draw_text(bm, tx, ty, txt, scale, gap=gap, sy=sy)
    if key.hold and MARK_HOLD:
        uy = ty + th + 1
        for x in range(tx, tx + tw):
            bm.set(x, uy)

_HEADER=[0x00, 0x00, 0x00, 0xff, 0xff, 0xff, 0xff, 0xff]

def render_half(keys, main, thumbs, with_thumbs):
    rows = MAIN_ROWS + (1 if with_thumbs else 0)
    bm = Bitmap(GRID_COLS * CELL_W, rows * CELL_H)

    for k in range(1, GRID_COLS):             # dotted grid
        for y in range(0, bm.h, 2):
            bm.set(k * CELL_W - 1, y)
    for k in range(1, rows):
        for x in range(0, bm.w, 2):
            bm.set(x, k * CELL_H - 1)
    for r, row in enumerate(main):
        for c, idx in enumerate(row):
            draw_key(bm, c, r, keys[idx])
    if with_thumbs:
        first = 2 if main is LEFT_MAIN else 0   # thumbs sit under the inner columns
        for c, idx in enumerate(thumbs):
            draw_key(bm, first + c, MAIN_ROWS, keys[idx])
    return bm


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def c_array(name, data, stride):
    lines = []
    for i in range(0, len(data), stride):
        lines.append("    " + ", ".join(f"0x{b:02x}" for b in data[i:i + stride]) + ",")
    return f"static const uint8_t {name}[] = {{\n" + "\n".join(lines) + "\n};\n"

LVGL_PALETTE_PREFIX = bytes([
    0xff, 0xff, 0xff, 0xff,  # Color 0 (0 bits = background)
    0x00, 0x00, 0x00, 0xff,  # Color 1 (1 bits = ink)
])

def lvgl_img_c_block(name: str, packed: bytes, w: int, h: int, stride: int) -> str:
    data = LVGL_PALETTE_PREFIX + packed
    palette_str = ", ".join(f"0x{b:02x}" for b in LVGL_PALETTE_PREFIX) + ","
    lines = [
        f"static const uint8_t {name}_data[] = {{",
        "    /* 8-byte LVGL 1-bit palette */",
        f"    {palette_str}",
    ]
    for r in range(h):
        row = packed[r * stride : (r + 1) * stride]
        lines.append("    " + ", ".join(f"0x{b:02x}" for b in row) + ",")
    lines.append("};")
    lines.append(f"""static const lv_image_dsc_t {name} = {{
    .header.magic = LV_IMAGE_HEADER_MAGIC,
    .header.cf = LV_COLOR_FORMAT_I1,
    .header.flags = 0,
    .header.w = {w},
    .header.h = {h},
    .header.stride = {stride},
    .data_size = {len(data)},
    .data = {name}_data,
}};\n""")
    return "\n".join(lines)

def emit_header(layers, left, right):
    w, h = left[0].w, left[0].h
    stride = (((w + 7) // 8) + 3) & ~3
    n = len(layers)
    o = [
        "/* Generated by gen_layer_maps.py - do not edit. */",
        "#pragma once",
        "#include <stdint.h>",
        "#include <lvgl.h>",
        "",
        f"#define LAYER_MAP_COUNT {n}",
        f"#define LAYER_MAP_W {w}",
        f"#define LAYER_MAP_H {h}",
        f"#define LAYER_MAP_STRIDE {stride}   /* bytes per row (4-byte aligned); MSB first, 1 = ink */",
        "",
    ]
    for i, L in enumerate(layers):
        o.append(f"/* {i}: {L['label']} */")
        o.append(lvgl_img_c_block(f"layer_map_l_{i}", left[i].pack(), w, h, stride))
        o.append(lvgl_img_c_block(f"layer_map_r_{i}", right[i].pack(), w, h, stride))

    o.append("static const lv_image_dsc_t *const layer_imgs[LAYER_MAP_COUNT][2] = {")
    o += [f"    {{ &layer_map_l_{i}, &layer_map_r_{i} }}," for i in range(n)] + ["};", ""]

    o.append("static const char *const layer_abbrev[LAYER_MAP_COUNT] = {")
    o += [f'    "{L["abbr3"]}",' for L in layers] + ["};", ""]

    o.append("static const char *const layer_name_full[LAYER_MAP_COUNT] = {")
    o += [f'    "{L["full"]}",' for L in layers] + ["};", ""]
    return "\n".join(o)

# def emit_header(layers, left, right):
#     w, h = left[0].w, left[0].h
#     stride = (w + 7) // 8
#     n = len(layers)
#     o = ["/* Generated by gen_layer_maps.py - do not edit. */",
#          "#pragma once", "#include <stdint.h>", "",
#          f"#define LAYER_MAP_COUNT {n}",
#          f"#define LAYER_MAP_W {w}", f"#define LAYER_MAP_H {h}",
#          f"#define LAYER_MAP_STRIDE {stride}   /* bytes per row; MSB first, 1 = ink */", ""]
#     for i, L in enumerate(layers):
#         o.append(f"/* {i}: {L['label']} */")
#         o.append(c_array(f"layer_map_l_{i}", left[i].pack(), stride))
#         o.append(c_array(f"layer_map_r_{i}", right[i].pack(), stride))
#     o.append("static const uint8_t *const layer_map_left[LAYER_MAP_COUNT] = {")
#     o += [f"    layer_map_l_{i}," for i in range(n)] + ["};", ""]
#     o.append("static const uint8_t *const layer_map_right[LAYER_MAP_COUNT] = {")
#     o += [f"    layer_map_r_{i}," for i in range(n)] + ["};", ""]
#     o.append("static const char *const layer_abbrev[LAYER_MAP_COUNT] = {")
#     o += [f'    "{L["abbr3"]}",' for L in layers] + ["};", ""]
#     o.append("static const char *const layer_name_full[LAYER_MAP_COUNT] = {")
#     o += [f'    "{L["full"]}",' for L in layers] + ["};", ""]
#     return "\n".join(o)


def make_preview(layers, left, right, path, zoom=3, cols=3):
    from PIL import Image, ImageDraw

    def to_img(bm):
        im = Image.new("L", (bm.w, bm.h), 255)
        im.putdata([0 if v else 255 for row in bm.px for v in row])
        return im.resize((bm.w * zoom, bm.h * zoom), Image.NEAREST)

    w, h = left[0].w * zoom, left[0].h * zoom
    pad, title = 10, 16
    tw, th = 2 * w + 3 * pad, h + title + pad
    rows = (len(layers) + cols - 1) // cols
    sheet = Image.new("L", (cols * tw, rows * th), 235)
    d = ImageDraw.Draw(sheet)
    for i, L in enumerate(layers):
        ox, oy = (i % cols) * tw, (i // cols) * th
        d.text((ox + pad, oy + 2), f"{i}: {L['label']} ({L['abbr3']})", fill=0)
        sheet.paste(to_img(left[i]), (ox + pad, oy + title))
        sheet.paste(to_img(right[i]), (ox + 2 * pad + w, oy + title))
    sheet.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("keymap")
    ap.add_argument("-o", "--out", default="layer_maps.h")
    ap.add_argument("--preview", help="write a PNG contact sheet of every layer")
    ap.add_argument("--thumbs", action="store_true", help="add a row for the thumb keys")
    a = ap.parse_args()

    defines, raw = parse_keymap(Path(a.keymap).read_text(encoding="utf-8"))
    for i, L in enumerate(raw):
        L["abbr3"], L["abbr2"], L["full"] = layer_names(L["label"])
    by_define = dict(defines)
    by_node = {L["node"]: i for i, L in enumerate(raw)}

    def resolve_layer(p):
        idx = by_define.get(p, int(p) if p.isdigit() else None)
        if idx is None or idx >= len(raw):
            return None, "??"
        return idx, raw[idx]["abbr2"]

    left, right = [], []
    for i, L in enumerate(raw):
        n = len(L["bindings"])
        if n != KEYS_PER_LAYER:
            sys.exit(f"error: layer {i} ({L['label']}) has {n} bindings, expected "
                     f"{KEYS_PER_LAYER}; adjust KEYS_PER_LAYER and the index tables")
        keys = [convert(b[0], b[1:], resolve_layer) for b in L["bindings"]]
        left.append(render_half(keys, LEFT_MAIN, LEFT_THUMBS, a.thumbs))
        right.append(render_half(keys, RIGHT_MAIN, RIGHT_THUMBS, a.thumbs))
        print(f"{i}: {L['label']:<8} {L['abbr3']}  ({n} bindings)")

    Path(a.out).write_text(emit_header(raw, left, right), encoding="utf-8")
    print(f"wrote {a.out}: {len(raw)} layers, {left[0].w}x{left[0].h} px per half")
    if a.preview:
        make_preview(raw, left, right, a.preview)
        print(f"wrote {a.preview}")


if __name__ == "__main__":
    main()
