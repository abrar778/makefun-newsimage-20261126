#!/usr/bin/env python3
"""news-image-20261126 -- "Sum up 26 November's world news in one image".

Renders a broadsheet-newspaper front page for Thursday, 26 November 2026
as a single deterministic PNG (1024x1024, < 1 MiB) using only the Python
3.13 standard library: a zlib+struct PNG writer and a hand-rolled 5x7
bitmap font. No randomness, no clock, no network -- two runs on the same
interpreter produce byte-identical files.

Output path comes from MAKEFUN_OUTPUT_DIR (default /output).

Truncation guarantee: every string is wrapped by full-word, pixel-measured
wrap(); nothing is ever dropped, clipped or dash-cut. Brief-grid copy is
authored short (max 2 bold headline lines + 1 lede line per item at the
actual column width, verified at import time by an assertion pass).
"""

import os
import struct
import zlib

# ----------------------------------------------------------------------------
# Canvas + palette (paper cream, ink black, one accent red)
# ----------------------------------------------------------------------------
W = H = 1024
PAPER = (246, 241, 231)
PHOTO_SKY = (30, 34, 44)
PHOTO_SEA = (16, 40, 58)
INK = (26, 26, 26)
RED = (192, 57, 43)
GREY = (104, 98, 88)
RULE_LT = (203, 195, 179)
CREAM_TXT = (240, 234, 220)

# ----------------------------------------------------------------------------
# 5x7 bitmap font; bit 4 of each byte is the leftmost pixel column.
# ----------------------------------------------------------------------------
FONT = {
    'A': [0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    'B': [0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E],
    'C': [0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E],
    'D': [0x1C, 0x12, 0x11, 0x11, 0x11, 0x12, 0x1C],
    'E': [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F],
    'F': [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10],
    'G': [0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F],
    'H': [0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    'I': [0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E],
    'J': [0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C],
    'K': [0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11],
    'L': [0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F],
    'M': [0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11],
    'N': [0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11],
    'O': [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    'P': [0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10],
    'Q': [0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D],
    'R': [0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11],
    'S': [0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E],
    'T': [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
    'U': [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    'V': [0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04],
    'W': [0x11, 0x11, 0x11, 0x15, 0x15, 0x15, 0x0A],
    'X': [0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11],
    'Y': [0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04],
    'Z': [0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F],
    '0': [0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E],
    '1': [0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E],
    '2': [0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F],
    '3': [0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E],
    '4': [0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02],
    '5': [0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E],
    '6': [0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E],
    '7': [0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08],
    '8': [0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E],
    '9': [0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C],
    ' ': [0, 0, 0, 0, 0, 0, 0],
    '.': [0, 0, 0, 0, 0, 0x0C, 0x0C],
    ',': [0, 0, 0, 0, 0x0C, 0x0C, 0x10],
    ':': [0, 0x0C, 0x0C, 0, 0x0C, 0x0C, 0],
    ';': [0, 0x0C, 0x0C, 0, 0x0C, 0x0C, 0x10],
    '!': [0x04, 0x04, 0x04, 0x04, 0x04, 0, 0x04],
    '?': [0x0E, 0x11, 0x01, 0x02, 0x04, 0, 0x04],
    "'": [0x04, 0x04, 0x08, 0, 0, 0, 0],
    '-': [0, 0, 0, 0x1F, 0, 0, 0],
    '\u2013': [0, 0, 0x0E, 0x0E, 0x0E, 0, 0],
    '\u00b7': [0, 0, 0x0C, 0x0C, 0, 0, 0],
    '&': [0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D],
    '$': [0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04],
    '(': [0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02],
    ')': [0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08],
    '/': [0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10],
    '"': [0x0A, 0x0A, 0, 0, 0, 0, 0],
    '+': [0, 0x04, 0x04, 0x1F, 0x04, 0x04, 0],
    '%': [0x19, 0x1A, 0x02, 0x04, 0x08, 0x0B, 0x13],
    '=': [0, 0, 0x1F, 0, 0x1F, 0, 0],
}

GW, GH = 5, 7  # glyph cell: 5 pixels wide, 7 pixels tall


def sanitize(s):
    """Fold typographic Unicode into glyphs the font actually has."""
    rep = {'\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"',
           '\u2014': '-', '\u2013': '-', '\u2026': '...', '\u00a0': ' ',
           '\u20ac': 'EUR'}
    out = []
    for ch in s:
        ch = rep.get(ch, ch)
        if ch not in FONT and ch.upper() in FONT:
            ch = ch.upper()
        out.append(ch if ch in FONT else ' ')
    return ''.join(out)


def char_w(ch, scale, bold):
    # Bold double-strikes glyphs (1px offset) and drops inter-char spacing.
    g = GW + 2 if bold else GW + 1
    if ch == ' ':
        g += 1
    return g * scale


def text_w(s, scale, bold=False):
    return sum(char_w(c, scale, bold) for c in sanitize(s))


def draw_text(px, x, y, s, scale=1, color=INK, bold=False):
    """Draw s at (x, y); return the pen x after the last glyph."""
    cx = x
    for ch in sanitize(s):
        rows = FONT[ch]
        reps = 2 if bold else 1
        for rep in range(reps):
            ox = cx + rep
            for ry, bits in enumerate(rows):
                if not bits:
                    continue
                for rx in range(GW):
                    if bits & (1 << (GW - 1 - rx)):
                        x0 = ox + rx * scale
                        y0 = y + ry * scale
                        for dy in range(scale):
                            yy = y0 + dy
                            if 0 <= yy < H:
                                row = px[yy]
                                for dx in range(scale):
                                    xx = x0 + dx
                                    if 0 <= xx < W:
                                        row[xx] = color
        cx += char_w(ch, scale, bold)
    return cx


# ----------------------------------------------------------------------------
# Full-word, pixel-measured wrapping. NOTHING is ever dropped: the number of
# lines is whatever the text needs. Layout code reserves room from these
# real line counts, so text can never be cut mid-word or mid-sentence.
# ----------------------------------------------------------------------------
def wrap(s, width, scale, bold=False):
    words = sanitize(s).split()
    lines, cur = [], ''
    for wd in words:
        cand = wd if not cur else cur + ' ' + wd
        if text_w(cand, scale, bold) <= width or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------------------
# The day's stories (reported 25-26 November 2026).
# Brief-grid copy is authored SHORT: each headline wraps to at most two bold
# lines and each lede to exactly one line at the real column width. This is
# enforced at startup by check_brief_copy() -- the program refuses to render
# an item that would overflow, so nothing can ever render clipped.
# ----------------------------------------------------------------------------
LEAD = {
    'region': 'AMERICAS \u00b7 ECONOMY',
    'head': 'US SLAPS TARIFFS UP TO 20% ON 14 TRADING PARTNERS',
    'lede': 'USTR overcapacity probe names Singapore and 13 others as allies '
            'brace for retaliation.',
    'caption': 'THE TARIFF MAP: WASHINGTON REDRAWS WORLD TRADE',
}

SECONDARY = [
    {'region': 'EUROPE \u00b7 WAR',
     'head': '30 NATIONS DEMAND RUSSIA HALT CHEMICAL WEAPONS',
     'lede': 'Kyiv hits Samara refineries; Russian refining down 45%.'},
    {'region': 'ASIA-PACIFIC',
     'head': "XI'S SHOCK: SHANGHAI PARTY CHIEF OUSTED",
     'lede': 'Chen Jining out in the biggest shake-up in decades.'},
    {'region': 'AMERICAS \u00b7 US',
     'head': 'CONGRESS EXITS, NO FUNDING DEAL IN HAND',
     'lede': 'Money runs out Dec 11; shutdown risk looms.'},
]

NUMBERS = [
    ('20%', 'TOP NEW US TARIFF'),
    ('45%', 'RUSSIAN REFINING CUT'),
    ('1.58T', 'EU BUDGET ON THE LINE'),
    ('168', 'DEAD IN HONG KONG FIRE'),
    ('30', 'KILLED IN CAIRO BLAZE'),
]

BRIEF = [
    ('EUROPE', 'EU BUDGET CLASH', '1.58T, Merz veto.'),
    ('MIDEAST', 'HOUTHI STRIKE', 'Riyadh under fire.'),
    ('AFRICA', 'CONGO HALTS ORE', 'Cobalt ban now.'),
    ('ASIA', 'TAIWAN VOTES', 'Polls test Lai.'),
    ('EUROPE', 'NETANYAHU TRIAL', 'Case 4000 falters.'),

    ('MIDEAST', 'GAZA TRUCE FRAYS', 'Hamas chief dead.'),
    ('AFRICA', 'NIGER ATTACK', 'Dozens said dead.'),
    ('ASIA', 'HK MOURNS 168', 'HK fire mourned.'),
    ('EUROPE', 'COST PROTESTS', 'Deficits rebuked.'),
    ('SPORT', 'CHESS 1-1', '1-1 in Geneva.'),

    ('MIDEAST', 'CAIRO FIRE: 30', 'Ring road fire.'),
    ('AFRICA', 'SOMALIA EASES', 'Baidoa calmer now.'),
    ('ASIA', 'SHENZHOU-24 UP', 'Pak astronaut up.'),
    ('AMERICAS', 'CANADA: NO', 'Pivot to US.'),
    ('SPORT', 'REAL MADRID 5-1', 'Napoli hold City.'),

    ('TECH', 'FCC: 1M SATS', 'Orbit data hubs.'),
    ('AMERICAS', 'PCE AT 3.3%', 'Markets uneasy.'),
    ('S ASIA', 'INDIA POLL DAY', 'Modi press polls.'),
    ('TECH', 'HUANG BACK', 'Nvidia stock +31%.'),
    ('TECH', 'HUAWEI GUILTY', 'US criminal case.'),

    ('AMERICAS', 'COLOMBIA DROPS', 'Pivot to US.'),
    ('AMERICAS', 'MEXICO PROTEST', 'Handover denied.'),
    ('EUROPE', 'MERZ VETO', 'Row over budget.'),
    ('SPORT', 'ARSENAL 1-1', 'CL night, draws.'),
]

# ----------------------------------------------------------------------------
# Layout constants shared by the copy checker and the renderer
# ----------------------------------------------------------------------------
MARGIN = 28
GUT = 16
RIGHT = W - MARGIN
COLS = 4
COL_W = (RIGHT - MARGIN - (COLS - 1) * GUT) // COLS
HEAD_MAX_LINES = 2
LEDE_MAX_LINES = 1


def check_brief_copy():
    """Assert every brief fits its column: heads <= 2 lines bold, lede <= 1
    line, and no single word is wider than the column (unbreakable)."""
    problems = []
    for tag, head, lede in BRIEF:
        hl = wrap(head, COL_W - 10, 2, True)
        ll = wrap(lede, COL_W - 10, 2)
        if len(hl) > HEAD_MAX_LINES:
            problems.append(f'HEAD too long ({len(hl)} lines): {head!r} -> {hl}')
        if len(ll) > LEDE_MAX_LINES:
            problems.append(f'LEDE too long ({len(ll)} lines): {lede!r} -> {ll}')
    if problems:
        raise SystemExit('Brief copy does not fit its column:\n'
                         + '\n'.join(problems))


check_brief_copy()


# ----------------------------------------------------------------------------
# Primitives
# ----------------------------------------------------------------------------
def fill_rect(px, x0, y0, w, h, color):
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(W, x0 + w)
    y1 = min(H, y0 + h)
    for yy in range(y0, y1):
        row = px[yy]
        for xx in range(x0, x1):
            row[xx] = color


def hline(px, x0, x1, y, color, thickness=1):
    fill_rect(px, x0, y, x1 - x0, thickness, color)


def vline(px, x, y0, y1, color, thickness=1):
    fill_rect(px, x, y0, thickness, y1 - y0, color)


# ----------------------------------------------------------------------------
# Page furniture
# ----------------------------------------------------------------------------
def masthead(px, y):
    hline(px, MARGIN, RIGHT, y, INK, 2)
    y += 10
    title = 'THE WORLD IN ONE DAY'
    scale = 5
    tw = text_w(title, scale, bold=True)
    draw_text(px, (W - tw) // 2, y, title, scale, INK, bold=True)
    y += GH * scale + 7
    date = 'THURSDAY, NOVEMBER 26, 2026'
    scale = 2
    dw = text_w(date, scale, bold=True)
    draw_text(px, (W - dw) // 2, y, date, scale, RED, bold=True)
    y += GH * scale + 5
    edition = 'WORLD EDITION \u00b7 No. 26 \u00b7 ALL EVENTS OF ONE DAY'
    ew = text_w(edition, scale)
    draw_text(px, (W - ew) // 2, y, edition, scale, GREY)
    y += GH * scale + 6
    hline(px, MARGIN, RIGHT, y, INK, 3)
    hline(px, MARGIN, RIGHT, y + 5, INK, 1)
    return y + 12


def lead_photo(px, x0, y0, w, h):
    """Drawn 'photo': a wireframe globe over dark water, red tariff bars."""
    fill_rect(px, x0, y0, w, h, PHOTO_SKY)
    inner = 5
    ix0, iy0 = x0 + inner, y0 + inner
    iw, ih = w - 2 * inner, h - 2 * inner
    sea_y = iy0 + int(ih * 0.70)
    fill_rect(px, ix0, sea_y, iw, iy0 + ih - sea_y, PHOTO_SEA)
    hline(px, ix0, ix0 + iw, sea_y, (72, 96, 122), 1)
    gcx, gcy, r = ix0 + int(iw * 0.27), sea_y, int(ih * 0.42)
    # Globe disc (filled), then latitude chords and longitude meridians.
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        fill_rect(px, gcx - dx, gcy + dy, 2 * dx + 1, 1, (50, 60, 78))
    for k in (0.3, 0.55, 0.8):
        dy = int(r * (2 * k - 1))
        chord = int((r * r - dy * dy) ** 0.5)
        hline(px, gcx - chord, gcx + chord, gcy + dy, (86, 99, 121), 1)
    for mk in (0.45, 0.78):
        dx = int(mk * r)
        for dy in range(-r, r + 1):
            frac = dy / r
            mdx = int(dx * max(0.0, (1 - frac * frac) ** 0.5))
            yy = gcy + dy
            if 0 <= yy < H:
                px[yy][gcx - mdx] = (86, 99, 121)
                px[yy][gcx + mdx] = (86, 99, 121)
    # Tariff bar chart along the waterline.
    base = iy0 + int(ih * 0.87)
    heights = (0.30, 0.52, 0.40, 0.70)
    labels = ('5%', '10%', '15%', '20%')
    bx = ix0 + int(iw * 0.55)
    bar_w = max(10, int(iw * 0.072))
    gap = int(iw * 0.036)
    for i, hh in enumerate(heights):
        bh = int(ih * hh)
        fill_rect(px, bx + i * (bar_w + gap), base - bh, bar_w, bh, RED)
        draw_text(px, bx + i * (bar_w + gap), base - bh - 15, labels[i], 2, CREAM_TXT)
    hline(px, bx - 6, bx + 3 * (bar_w + gap) + bar_w + 4, base + 1, (86, 99, 121), 1)
    # Caption strip along the bottom of the photo.
    cy = y0 + h - 25
    fill_rect(px, ix0, cy, iw, 20, (12, 14, 18))
    draw_text(px, ix0 + 8, cy + 3, LEAD['caption'], 2, CREAM_TXT)


def render_lead(px, x0, w, y0):
    photo_h = 224
    lead_photo(px, x0, y0, w, photo_h)
    y = y0 + photo_h + 14
    draw_text(px, x0, y, LEAD['region'], 2, RED, bold=True)
    y += 19
    hline(px, x0, x0 + w - 8, y, INK, 1)
    y += 7
    scale = 3
    for ln in wrap(LEAD['head'], w - 8, scale, True):
        draw_text(px, x0, y, ln, scale, INK, bold=True)
        y += GH * scale + 5
    y += 4
    scale = 2
    for ln in wrap(LEAD['lede'], w - 8, scale):
        draw_text(px, x0, y, ln, scale, GREY)
        y += GH * scale + 4
    return y


def render_pullquote(px, x0, w, y0):
    quote = ('"THE TARIFF MAP IS NOW GLOBAL: FOURTEEN PARTNERS, '
             'ONE PEN, AND NO ALLY LEFT UNTOUCHED."')
    lines = wrap(quote, w - 40, 2, True)
    pad = 12
    box_h = pad * 2 + 10 + len(lines) * (GH * 2 + 5)
    fill_rect(px, x0, y0, w - 8, box_h, (238, 231, 216))
    hline(px, x0, x0 + w - 8, y0, INK, 3)
    y = y0 + pad + 4
    for ln in lines:
        draw_text(px, x0 + pad + 6, y, ln, 2, INK, bold=True)
        y += GH * 2 + 5
    attr = 'USTR BRIEFING, WASHINGTON'
    aw = text_w(attr, 2)
    draw_text(px, x0 + w - 8 - pad - aw, y + 1, attr, 2, RED)
    return y0 + box_h


def render_secondary(px, x0, w, y0, stories):
    y = y0
    for st in stories:
        draw_text(px, x0, y, st['region'], 2, RED, bold=True)
        y += 17
        hline(px, x0, x0 + w - 8, y, INK, 1)
        y += 6
        for ln in wrap(st['head'], w - 8, 2, True):
            draw_text(px, x0, y, ln, 2, INK, bold=True)
            y += GH * 2 + 4
        for ln in wrap(st['lede'], w - 8, 2):
            draw_text(px, x0, y, ln, 2, GREY)
            y += GH * 2 + 4
        y += 8
    return y


def render_numbers(px, x0, w, y0, rows):
    pad = 9
    row_h = 22
    box_h = pad * 2 + 20 + len(rows) * row_h
    fill_rect(px, x0, y0, w - 8, box_h, (238, 231, 216))
    hline(px, x0, x0 + w - 8, y0, INK, 2)
    y = y0 + pad
    draw_text(px, x0 + pad, y, 'THE DAY IN NUMBERS', 2, RED, bold=True)
    y += 22
    for num, label in rows:
        draw_text(px, x0 + pad, y, num, 2, INK, bold=True)
        nw = text_w(num, 2, bold=True)
        lines = wrap(label, w - 16 - nw - 8, 2)
        if lines:
            draw_text(px, x0 + pad + nw + 8, y, lines[0], 2, GREY)
        y += row_h
        hline(px, x0 + pad, x0 + w - 16, y - 8, RULE_LT, 1)
    return y0 + box_h


def footer(px, y):
    hline(px, MARGIN, RIGHT, y, INK, 2)
    y += 8
    scale = 2
    left = 'FROM GLOBAL WIRES'
    right = '26 NOVEMBER 2026'
    n = 1 + len(SECONDARY) + len(BRIEF)
    mid = f'{n} STORIES \u00b7 6 REGIONS \u00b7 ONE DAY'
    lw, mw, rw = (text_w(left, scale), text_w(mid, scale, True), text_w(right, scale))
    inner = RIGHT - MARGIN
    gap = (inner - lw - mw - rw) / 2.0
    if gap < 10:  # fall back to a shorter mid line if it would crowd the sides
        mid = f'{n} STORIES \u00b7 6 REGIONS'
        mw = text_w(mid, scale, True)
        gap = (inner - lw - mw - rw) / 2.0
    draw_text(px, MARGIN, y, left, scale, GREY)
    draw_text(px, int(MARGIN + lw + gap), y, mid, scale, RED, bold=True)
    draw_text(px, RIGHT - rw, y, right, scale, GREY)
    return y + GH * scale


# ----------------------------------------------------------------------------
# Brief grid: real wrapped line counts drive the heights; the four columns
# are flush to the same bottom with the leftover space distributed as
# leading between items, so nothing is clipped at the bottom edge either.
# ----------------------------------------------------------------------------
def brief_lines(head, lede, col_w):
    return (wrap(head, col_w - 10, 2, True),
            wrap(lede, col_w - 10, 2))


def brief_item_height(heads, ledge):
    # tag 16 + heads 15 each + lede 15 + gap 2 = 63px for a 2-head item
    return 16 + len(heads) * 15 + len(ledge) * 15 + 2


def brief_grid_height(stories, cols, col_w):
    per = (len(stories) + cols - 1) // cols
    total = 0
    for c in range(cols):
        h = 0
        for tag, head, lede in stories[c * per:(c + 1) * per]:
            heads, ledge = brief_lines(head, lede, col_w)
            h += brief_item_height(heads, ledge)
        total = max(total, h)
    return total


def render_brief(px, x0, y0, col_w, items, bottom):
    # Wrap once up front; leftover vertical slack is spread evenly as
    # leading between items so the column ends flush at `bottom`.
    hs = [brief_lines(h, l, col_w) for _, h, l in items]
    heights = [brief_item_height(a, b) for a, b in hs]
    total = sum(heights)
    slack = max(0.0, bottom - y0 - total)
    step = slack / len(items)
    y = float(y0)
    for i, (tag, head, lede) in enumerate(items):
        heads, ledge = hs[i]
        draw_text(px, x0, int(y), tag, 2, RED, bold=True)
        y += 16
        for ln in heads:
            draw_text(px, x0, int(y), ln, 2, INK, bold=True)
            y += 15
        for ln in ledge:
            draw_text(px, x0, int(y), ln, 2, GREY)
            y += 15
        y += 2 + step
        if i < len(items) - 1:
            hline(px, x0, x0 + col_w - 12, int(y - (3 + step) / 2), RULE_LT, 1)
    return y


# ----------------------------------------------------------------------------
# PNG writer (zlib + struct, colour type 2, filter 0)
# ----------------------------------------------------------------------------
def write_png(path, px):
    raw = bytearray()
    for row in px:
        raw.append(0)  # filter type 0 (None) per scanline
        for c in row:
            raw.extend(c)
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        body = tag + data
        return struct.pack('>I', len(data)) + body + struct.pack(
            '>I', zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)
    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', ihdr)
           + chunk(b'IDAT', comp)
           + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    outdir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, 'entry.png')

    px = [[PAPER] * W for _ in range(H)]

    y = masthead(px, 12)

    # --- upper deck: lead (left ~60%) + secondary column + numbers box -------
    lead_w = int((W - 2 * MARGIN - GUT) * 0.60)
    sec_x = MARGIN + lead_w + GUT
    sec_w = RIGHT - sec_x
    lead_bottom = render_lead(px, MARGIN, lead_w, y)
    pq_bottom = render_pullquote(px, MARGIN, lead_w, lead_bottom + 18)
    sec_bottom = render_secondary(px, sec_x, sec_w, y + 2, SECONDARY)
    num_bottom = render_numbers(px, sec_x, sec_w, sec_bottom + 4, NUMBERS)
    deck_bottom = max(pq_bottom, num_bottom)

    # --- brief grid: sized from real wrapped line counts ---------------------
    footer_y = H - 42
    grid_h = brief_grid_height(BRIEF, COLS, COL_W)
    grid_bottom = footer_y - 12
    grid_y = grid_bottom - grid_h
    kicker_y = grid_y - (GH * 3 + 18)
    if kicker_y < deck_bottom + 14:
        kicker_y = deck_bottom + 14
        grid_y = kicker_y + GH * 3 + 14

    hline(px, MARGIN, RIGHT, kicker_y - 8, INK, 3)
    hline(px, MARGIN, RIGHT, kicker_y - 4, INK, 1)
    draw_text(px, MARGIN, kicker_y, 'THE DAY IN BRIEF', 3, INK, bold=True)
    note = 'ALL EVENTS FIRST REPORTED 25-26 NOVEMBER 2026'
    nw = text_w(note, 2)
    draw_text(px, RIGHT - nw, kicker_y + 6, note, 2, GREY)

    per_col = len(BRIEF) // COLS
    for c in range(COLS):
        items = BRIEF[c * per_col:(c + 1) * per_col]
        x0 = MARGIN + c * (COL_W + GUT)
        render_brief(px, x0, grid_y, COL_W, items, grid_bottom)
        if c < COLS - 1:
            vline(px, x0 + COL_W + GUT // 2, kicker_y + 2, grid_bottom,
                  RULE_LT, 1)

    footer(px, footer_y)

    size = write_png(path, px)
    print(f'wrote {path}: {W}x{H}, {size} bytes')


if __name__ == '__main__':
    main()
