#!/usr/bin/env python3
"""Generate a 512x640 terrain sprite sheet atlas (16 cols x 20 rows, 32x32 tiles).

Layout per row (one per TileType, enum order):
  Cols 0-3:   Base variants (4 different looks)
  Cols 4-7:   Cardinal edge overlays (N, E, S, W)
  Cols 8-11:  Outer corner overlays (NW, NE, SE, SW)
  Cols 12-15: Inner corner overlays (NW, NE, SE, SW)
"""

import math
import random
from PIL import Image, ImageDraw

random.seed(42)

TILE = 32
COLS = 16
ROWS = 20
WIDTH = COLS * TILE   # 512
HEIGHT = ROWS * TILE  # 640
OUTPUT = "/home/jetson/team-teamwork-dnd/assets/tilesets/sprites/terrain_atlas.png"

# ============================================================
# Noise helpers
# ============================================================

def _noise_grid(size=64):
    return [[random.random() for _ in range(size)] for _ in range(size)]

def _lerp(a, b, t):
    return a + (b - a) * t

def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))

def value_noise(x, y, scale=8.0, grid=None):
    if grid is None:
        grid = _DEFAULT_GRID
    sx = (x / scale) % (len(grid) - 1)
    sy = (y / scale) % (len(grid[0]) - 1)
    ix, iy = int(sx), int(sy)
    fx, fy = sx - ix, sy - iy
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    top = _lerp(grid[ix][iy], grid[ix + 1][iy], fx)
    bot = _lerp(grid[ix][iy + 1], grid[ix + 1][iy + 1], fx)
    return _lerp(top, bot, fy)

def octave_noise(x, y, octaves=3, scale=8.0, grid=None):
    if grid is None:
        grid = _DEFAULT_GRID
    val = 0.0
    amp = 1.0
    freq = 1.0
    total_amp = 0.0
    for _ in range(octaves):
        val += value_noise(x * freq, y * freq, scale, grid) * amp
        total_amp += amp
        amp *= 0.5
        freq *= 2.0
    return val / total_amp

_DEFAULT_GRID = _noise_grid()

def _fresh_grid():
    return _noise_grid(64)

# ============================================================
# Color helpers
# ============================================================

def _rgba(r, g, b, a=255):
    return (int(_clamp(r, 0, 255)), int(_clamp(g, 0, 255)),
            int(_clamp(b, 0, 255)), int(_clamp(a, 0, 255)))

def _mix(c1, c2, t):
    """Lerp two RGBA tuples."""
    return tuple(int(c1[i] + (c2[i] - c1[i]) * _clamp(t)) for i in range(4))

def _darken(c, amt=0.2):
    return _rgba(c[0] * (1 - amt), c[1] * (1 - amt), c[2] * (1 - amt), c[3])

def _lighten(c, amt=0.2):
    return _rgba(c[0] + (255 - c[0]) * amt, c[1] + (255 - c[1]) * amt,
                 c[2] + (255 - c[2]) * amt, c[3])

def _shift_hue(c, dr, dg, db):
    return _rgba(c[0] + dr, c[1] + dg, c[2] + db, c[3])

# ============================================================
# Terrain palettes — each has base + several accent colors
# ============================================================

TERRAIN_NAMES = [
    "Deep Water", "Water", "Swamp", "Ice", "Sand",
    "Mud", "Clay", "Dirt", "Farmland", "Gravel",
    "Grass", "Tall Grass", "Undergrowth", "Forest Floor", "Dense Forest",
    "Stone", "Rubble", "Mountain", "Snow", "Lava",
]

# Each palette: (base, dark, light, accent1, accent2)
PALETTES = {
    0:  ((12, 20, 90, 255), (6, 10, 60, 255), (20, 35, 120, 255), (15, 25, 100, 255), (8, 15, 75, 255)),      # Deep Water
    1:  ((38, 90, 178, 255), (25, 65, 140, 255), (55, 120, 200, 255), (70, 140, 210, 255), (30, 80, 160, 255)), # Water
    2:  ((50, 90, 64, 255), (35, 60, 40, 255), (65, 110, 75, 255), (80, 100, 50, 255), (40, 75, 55, 255)),      # Swamp
    3:  ((178, 216, 242, 255), (150, 195, 230, 255), (210, 235, 250, 255), (195, 225, 248, 255), (160, 200, 235, 255)), # Ice
    4:  ((217, 199, 115, 255), (190, 170, 90, 255), (235, 220, 145, 255), (200, 185, 100, 255), (225, 210, 130, 255)),  # Sand
    5:  ((102, 77, 38, 255), (75, 55, 25, 255), (125, 95, 55, 255), (90, 68, 32, 255), (115, 85, 45, 255)),     # Mud
    6:  ((184, 133, 89, 255), (155, 110, 70, 255), (205, 155, 110, 255), (195, 140, 95, 255), (170, 125, 80, 255)), # Clay
    7:  ((140, 102, 56, 255), (110, 80, 40, 255), (165, 125, 75, 255), (150, 110, 60, 255), (130, 95, 50, 255)),  # Dirt
    8:  ((115, 89, 38, 255), (90, 70, 25, 255), (140, 110, 55, 255), (50, 100, 30, 255), (105, 82, 35, 255)),    # Farmland
    9:  ((153, 148, 140, 255), (120, 115, 108, 255), (175, 170, 162, 255), (140, 135, 128, 255), (165, 160, 152, 255)), # Gravel
    10: ((77, 158, 56, 255), (55, 130, 40, 255), (95, 180, 70, 255), (65, 145, 48, 255), (85, 170, 60, 255)),   # Grass
    11: ((89, 140, 46, 255), (70, 115, 32, 255), (110, 165, 60, 255), (100, 150, 50, 255), (80, 130, 40, 255)), # Tall Grass
    12: ((56, 107, 38, 255), (40, 80, 25, 255), (72, 130, 50, 255), (48, 95, 32, 255), (65, 120, 42, 255)),     # Undergrowth
    13: ((46, 115, 51, 255), (32, 85, 35, 255), (60, 140, 65, 255), (90, 75, 45, 255), (55, 125, 55, 255)),     # Forest Floor
    14: ((20, 71, 26, 255), (12, 50, 15, 255), (30, 95, 38, 255), (25, 80, 30, 255), (15, 60, 20, 255)),        # Dense Forest
    15: ((128, 128, 128, 255), (95, 95, 95, 255), (160, 160, 160, 255), (140, 140, 140, 255), (110, 110, 110, 255)), # Stone
    16: ((140, 122, 107, 255), (110, 95, 82, 255), (168, 150, 132, 255), (125, 110, 95, 255), (155, 138, 120, 255)), # Rubble
    17: ((89, 84, 97, 255), (65, 60, 72, 255), (115, 110, 125, 255), (100, 95, 108, 255), (78, 73, 86, 255)),   # Mountain
    18: ((235, 240, 245, 255), (210, 218, 228, 255), (248, 250, 252, 255), (225, 232, 240, 255), (215, 222, 232, 255)), # Snow
    19: ((230, 64, 13, 255), (180, 40, 8, 255), (255, 140, 30, 255), (255, 200, 50, 255), (60, 30, 20, 255)),   # Lava
}

# ============================================================
# Per-terrain tile generators
# ============================================================

def _gen_water_base(img, ox, oy, palette, variant, deep=False):
    """Water with wave patterns and depth."""
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 37, y + variant * 53, 3, 6.0, grid)
            wave = math.sin((x + y * 0.7 + variant * 8) * 0.4) * 0.15 + 0.5
            t = _clamp(n * 0.6 + wave * 0.4)
            if deep:
                c = _mix(dark, base, t)
                # Occasional deep shimmer
                if n > 0.72:
                    c = _lighten(c, 0.08)
            else:
                c = _mix(base, light, t)
                # Foam/highlight on wave peaks
                if wave > 0.6 and n > 0.55:
                    c = _lighten(c, 0.15)
            # Top-left highlight
            if x < 4 and y < 4:
                c = _lighten(c, 0.05 * (4 - max(x, y)) / 4)
            img.putpixel((ox + x, oy + y), c)

def _gen_swamp_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 2)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 41, y + variant * 67, 3, 7.0, grid)
            c = _mix(dark, base, n)
            # Murky patches
            if n > 0.6:
                c = _mix(c, light, (n - 0.6) * 2)
            img.putpixel((ox + x, oy + y), c)
    # Algae/lily pad dots
    for _ in range(6 + variant):
        lx, ly = rng.randint(3, 28), rng.randint(3, 28)
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                if 0 <= lx + dx < TILE and 0 <= ly + dy < TILE:
                    img.putpixel((ox + lx + dx, oy + ly + dy), acc1)

def _gen_ice_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 3)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 29, y + variant * 43, 2, 10.0, grid)
            c = _mix(base, light, n * 0.6)
            if x + y < 8:
                c = _lighten(c, 0.08)
            img.putpixel((ox + x, oy + y), c)
    # Crack lines
    cx, cy = rng.randint(8, 24), rng.randint(8, 24)
    for _ in range(12 + variant * 3):
        if 0 <= cx < TILE and 0 <= cy < TILE:
            img.putpixel((ox + cx, oy + cy), _darken(dark, 0.1))
        cx += rng.choice([-1, 0, 1])
        cy += rng.choice([-1, 0, 1])
        cx, cy = cx % TILE, cy % TILE
    # Sparkle
    for _ in range(3):
        sx, sy = rng.randint(0, 31), rng.randint(0, 31)
        img.putpixel((ox + sx, oy + sy), (255, 255, 255, 255))

def _gen_sand_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 4)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 31, y + variant * 47, 3, 8.0, grid)
            # Dune ripples
            ripple = math.sin((x * 0.3 + y * 0.15 + variant * 5) * 1.2) * 0.12 + 0.5
            t = _clamp(n * 0.5 + ripple * 0.5)
            c = _mix(dark, light, t)
            if x + y < 6:
                c = _lighten(c, 0.04)
            img.putpixel((ox + x, oy + y), c)
    # Pebbles
    for _ in range(3 + variant):
        px, py = rng.randint(2, 29), rng.randint(2, 29)
        img.putpixel((ox + px, oy + py), _darken(acc1, 0.15))

def _gen_earth_base(img, ox, oy, palette, variant, rows=False, sprouts=False, moisture=0.0):
    """Shared generator for mud/clay/dirt/farmland."""
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 5)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 23, y + variant * 59, 3, 7.0, grid)
            t = _clamp(n)
            c = _mix(dark, light, t)
            # Moisture sheen
            if moisture > 0 and n > 0.6:
                c = _lighten(c, moisture * 0.15)
            # Farmland furrows
            if rows and (y % 4 < 2):
                c = _darken(c, 0.12)
            if x + y < 5:
                c = _lighten(c, 0.03)
            img.putpixel((ox + x, oy + y), c)
    # Small rocks/roots
    for _ in range(2 + variant):
        rx, ry = rng.randint(2, 29), rng.randint(2, 29)
        img.putpixel((ox + rx, oy + ry), _darken(base, 0.2))
    # Sprouts for farmland
    if sprouts:
        for _ in range(4 + variant * 2):
            sx, sy = rng.randint(3, 28), rng.randint(1, 30)
            if sy % 4 >= 2:
                img.putpixel((ox + sx, oy + sy), acc1)
                if sy > 0:
                    img.putpixel((ox + sx, oy + sy - 1), _lighten(acc1, 0.2))

def _gen_gravel_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 6)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 19, y + variant * 61, 2, 5.0, grid)
            c = _mix(dark, light, n)
            img.putpixel((ox + x, oy + y), c)
    # Individual stones
    for _ in range(15 + variant * 3):
        sx, sy = rng.randint(1, 30), rng.randint(1, 30)
        sc = _mix(acc1, acc2, rng.random())
        img.putpixel((ox + sx, oy + sy), sc)
        # 2px stones sometimes
        if rng.random() > 0.5 and sx < 31:
            img.putpixel((ox + sx + 1, oy + sy), _darken(sc, 0.1))

def _gen_grass_base(img, ox, oy, palette, variant, tall=False):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 10)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 17, y + variant * 53, 3, 6.0, grid)
            c = _mix(dark, light, n)
            img.putpixel((ox + x, oy + y), c)
    # Grass blade pixels
    blade_count = 30 if tall else 20
    for _ in range(blade_count + variant * 4):
        bx = rng.randint(0, 31)
        by = rng.randint(2, 31)
        blade_h = rng.randint(2, 5) if tall else rng.randint(1, 3)
        lean = rng.choice([-1, 0, 0, 1])
        blade_c = rng.choice([acc1, acc2, light, base])
        for i in range(blade_h):
            py = by - i
            px = bx + (lean if i > 1 else 0)
            if 0 <= px < TILE and 0 <= py < TILE:
                img.putpixel((ox + px, oy + py), blade_c)
        # Yellow tips on tall grass
        if tall and by - blade_h >= 0:
            tp = (by - blade_h)
            tx = bx + (lean if blade_h > 2 else 0)
            if 0 <= tx < TILE and 0 <= tp < TILE:
                img.putpixel((ox + tx, oy + tp), _shift_hue(blade_c, 20, 15, -15))
    # Occasional flowers in regular grass
    if not tall:
        for _ in range(variant):
            fx, fy = rng.randint(3, 28), rng.randint(3, 28)
            fc = rng.choice([(255, 80, 80, 255), (255, 255, 100, 255), (180, 100, 255, 255)])
            img.putpixel((ox + fx, oy + fy), fc)

def _gen_undergrowth_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 12)
    # Dark earth base
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 13, y + variant * 71, 3, 5.0, grid)
            c = _mix(dark, base, n)
            img.putpixel((ox + x, oy + y), c)
    # Scattered leaf shapes
    for _ in range(10 + variant * 2):
        lx, ly = rng.randint(2, 29), rng.randint(2, 29)
        lc = rng.choice([acc1, acc2, light])
        img.putpixel((ox + lx, oy + ly), lc)
        for dx, dy in [(1, 0), (0, 1), (-1, 0)]:
            nx, ny = lx + dx, ly + dy
            if 0 <= nx < TILE and 0 <= ny < TILE and rng.random() > 0.3:
                img.putpixel((ox + nx, oy + ny), _darken(lc, 0.1))
    # Berry dots
    for _ in range(2 + variant):
        bx, by = rng.randint(3, 28), rng.randint(3, 28)
        img.putpixel((ox + bx, oy + by), (180, 30, 50, 255))

def _gen_forest_floor_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 13)
    # Dirt base with greenish tint
    dirt_base = _mix(acc1, dark, 0.4)  # acc1 is brown for forest floor
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 11, y + variant * 73, 3, 7.0, grid)
            c = _mix(dirt_base, base, n * 0.7)
            # Dappled light
            dapple = octave_noise(x + variant * 97, y + variant * 31, 2, 12.0, grid)
            if dapple > 0.65:
                c = _lighten(c, 0.12)
            img.putpixel((ox + x, oy + y), c)
    # Root lines
    rx, ry = rng.randint(0, 15), rng.randint(0, 31)
    for _ in range(8 + variant * 3):
        if 0 <= rx < TILE and 0 <= ry < TILE:
            img.putpixel((ox + rx, oy + ry), _darken(dirt_base, 0.25))
        rx += rng.choice([1, 1, 0])
        ry += rng.choice([-1, 0, 1])
        rx, ry = rx % TILE, ry % TILE
    # Fallen leaves
    for _ in range(6 + variant * 2):
        lx, ly = rng.randint(1, 30), rng.randint(1, 30)
        lc = rng.choice([
            (140, 100, 40, 255), (160, 120, 50, 255), (120, 80, 30, 255),
            (100, 130, 50, 255),
        ])
        img.putpixel((ox + lx, oy + ly), lc)
        if lx < 31:
            img.putpixel((ox + lx + 1, oy + ly), _darken(lc, 0.15))
    # Moss patches
    for _ in range(2 + variant):
        mx, my = rng.randint(3, 28), rng.randint(3, 28)
        for dx in range(rng.randint(2, 4)):
            for dy in range(rng.randint(1, 3)):
                nx, ny = mx + dx, my + dy
                if 0 <= nx < TILE and 0 <= ny < TILE:
                    img.putpixel((ox + nx, oy + ny), (60, 120, 50, 255))

def _gen_dense_forest_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 14)
    # Dark canopy base
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 7, y + variant * 83, 2, 6.0, grid)
            c = _mix(dark, base, n * 0.5)
            img.putpixel((ox + x, oy + y), c)
    # Leaf cluster circles (canopy from above)
    for _ in range(5 + variant):
        cx, cy = rng.randint(4, 27), rng.randint(4, 27)
        r = rng.randint(3, 6)
        cluster_c = rng.choice([base, light, acc1, acc2])
        shadow_c = _darken(cluster_c, 0.3)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < TILE and 0 <= ny < TILE:
                        # Shadow underneath (bottom-right)
                        if dx + dy > r * 0.5:
                            img.putpixel((ox + nx, oy + ny), shadow_c)
                        else:
                            img.putpixel((ox + nx, oy + ny), cluster_c)

def _gen_stone_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 15)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 37, y + variant * 89, 3, 8.0, grid)
            c = _mix(dark, light, n)
            # Top-left light
            if x + y < 10:
                c = _lighten(c, 0.06 * (10 - x - y) / 10)
            img.putpixel((ox + x, oy + y), c)
    # Crack lines
    for _ in range(2 + variant):
        cx, cy = rng.randint(4, 27), rng.randint(4, 27)
        crack_len = rng.randint(6, 14)
        for _ in range(crack_len):
            if 0 <= cx < TILE and 0 <= cy < TILE:
                img.putpixel((ox + cx, oy + cy), _darken(dark, 0.15))
            cx += rng.choice([-1, 0, 1, 1])
            cy += rng.choice([-1, 0, 1, 1])
            cx, cy = _clamp(cx, 0, 31), _clamp(cy, 0, 31)
            cx, cy = int(cx), int(cy)
    # Lichen spots
    for _ in range(1 + variant):
        lx, ly = rng.randint(3, 28), rng.randint(3, 28)
        img.putpixel((ox + lx, oy + ly), (120, 140, 90, 255))

def _gen_rubble_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 16)
    # Dirt/dust base
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 43, y + variant * 91, 2, 6.0, grid)
            c = _mix(dark, base, n)
            img.putpixel((ox + x, oy + y), c)
    # Broken stone chunks
    for _ in range(6 + variant * 2):
        sx, sy = rng.randint(2, 28), rng.randint(2, 28)
        sw, sh = rng.randint(2, 5), rng.randint(2, 4)
        chunk_c = rng.choice([acc1, acc2, light])
        for dx in range(sw):
            for dy in range(sh):
                nx, ny = sx + dx, sy + dy
                if 0 <= nx < TILE and 0 <= ny < TILE:
                    # Highlight top-left edge of chunk
                    if dx == 0 or dy == 0:
                        img.putpixel((ox + nx, oy + ny), _lighten(chunk_c, 0.12))
                    else:
                        img.putpixel((ox + nx, oy + ny), chunk_c)
        # Shadow bottom-right
        for dx in range(sw):
            ny = sy + sh
            nx = sx + dx
            if 0 <= nx < TILE and 0 <= ny < TILE:
                img.putpixel((ox + nx, oy + ny), _darken(dark, 0.15))

def _gen_mountain_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 17)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 47, y + variant * 97, 3, 7.0, grid)
            # Lighter at top, darker at base
            height_grad = 1.0 - (y / 31.0) * 0.4
            t = _clamp(n * height_grad)
            c = _mix(dark, light, t)
            img.putpixel((ox + x, oy + y), c)
    # Peak snow hint
    for x in range(TILE):
        for y in range(4 + variant):
            if y < TILE:
                n = octave_noise(x + variant * 50, y, 1, 4.0, grid)
                if n > 0.45:
                    existing = img.getpixel((ox + x, oy + y))
                    img.putpixel((ox + x, oy + y), _mix(existing, (230, 235, 240, 255), 0.4))
    # Rock face cracks
    for _ in range(2 + variant):
        cx = rng.randint(5, 26)
        cy = rng.randint(6, 28)
        for _ in range(5):
            if 0 <= cx < TILE and 0 <= cy < TILE:
                img.putpixel((ox + cx, oy + cy), _darken(dark, 0.2))
            cx += rng.choice([-1, 0, 1])
            cy += rng.choice([0, 1, 1])
            cx, cy = max(0, min(31, cx)), max(0, min(31, cy))

def _gen_snow_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 18)
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 51, y + variant * 101, 2, 10.0, grid)
            c = _mix(dark, light, n * 0.4 + 0.5)
            # Shadow dithering
            if (x + y) % 3 == 0 and n < 0.4:
                c = _darken(c, 0.04)
            img.putpixel((ox + x, oy + y), c)
    # Surface texture - subtle wind lines
    for _ in range(3 + variant):
        wx = rng.randint(0, 5)
        wy = rng.randint(3, 28)
        for _ in range(rng.randint(8, 20)):
            if 0 <= wx < TILE and 0 <= wy < TILE:
                img.putpixel((ox + wx, oy + wy), _darken(acc1, 0.03))
            wx += rng.choice([1, 1, 1, 0])
            wy += rng.choice([-1, 0, 0, 1])
            wx, wy = wx % TILE, max(0, min(31, wy))
    # Sparkle
    for _ in range(2 + variant):
        sx, sy = rng.randint(0, 31), rng.randint(0, 31)
        img.putpixel((ox + sx, oy + sy), (255, 255, 255, 255))

def _gen_lava_base(img, ox, oy, palette, variant):
    grid = _fresh_grid()
    base, dark, light, acc1, acc2 = palette
    rng = random.Random(variant * 100 + 19)
    # Dark basalt crust
    for y in range(TILE):
        for x in range(TILE):
            n = octave_noise(x + variant * 53, y + variant * 103, 3, 5.0, grid)
            c = _mix(acc2, _darken(acc2, 0.3), n)  # acc2 is dark basalt
            img.putpixel((ox + x, oy + y), c)
    # Glowing crack veins
    for _ in range(3 + variant):
        vx, vy = rng.randint(3, 28), rng.randint(3, 28)
        vein_len = rng.randint(8, 18)
        for _ in range(vein_len):
            if 0 <= vx < TILE and 0 <= vy < TILE:
                vein_c = rng.choice([base, light, acc1])
                img.putpixel((ox + vx, oy + vy), vein_c)
                # Glow around vein
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nx, ny = vx + dx, vy + dy
                    if 0 <= nx < TILE and 0 <= ny < TILE:
                        existing = img.getpixel((ox + nx, oy + ny))
                        img.putpixel((ox + nx, oy + ny), _mix(existing, _darken(base, 0.2), 0.3))
            vx += rng.choice([-1, 0, 1, 1])
            vy += rng.choice([-1, 0, 1, 1])
            vx, vy = max(0, min(31, vx)), max(0, min(31, vy))
    # Hot spots
    for _ in range(1 + variant):
        hx, hy = rng.randint(6, 25), rng.randint(6, 25)
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if dx * dx + dy * dy <= 5:
                    nx, ny = hx + dx, hy + dy
                    if 0 <= nx < TILE and 0 <= ny < TILE:
                        dist = math.sqrt(dx * dx + dy * dy)
                        t = 1.0 - dist / 2.5
                        existing = img.getpixel((ox + nx, oy + ny))
                        img.putpixel((ox + nx, oy + ny), _mix(existing, acc1, t * 0.7))


# Dispatch table: terrain_index -> generator function
def generate_base_tile(img, ox, oy, terrain_idx, variant):
    """Generate a single base tile at (ox, oy) on the image."""
    pal = PALETTES[terrain_idx]
    if terrain_idx == 0:
        _gen_water_base(img, ox, oy, pal, variant, deep=True)
    elif terrain_idx == 1:
        _gen_water_base(img, ox, oy, pal, variant, deep=False)
    elif terrain_idx == 2:
        _gen_swamp_base(img, ox, oy, pal, variant)
    elif terrain_idx == 3:
        _gen_ice_base(img, ox, oy, pal, variant)
    elif terrain_idx == 4:
        _gen_sand_base(img, ox, oy, pal, variant)
    elif terrain_idx == 5:
        _gen_earth_base(img, ox, oy, pal, variant, moisture=0.6)
    elif terrain_idx == 6:
        _gen_earth_base(img, ox, oy, pal, variant, moisture=0.1)
    elif terrain_idx == 7:
        _gen_earth_base(img, ox, oy, pal, variant)
    elif terrain_idx == 8:
        _gen_earth_base(img, ox, oy, pal, variant, rows=True, sprouts=True)
    elif terrain_idx == 9:
        _gen_gravel_base(img, ox, oy, pal, variant)
    elif terrain_idx == 10:
        _gen_grass_base(img, ox, oy, pal, variant, tall=False)
    elif terrain_idx == 11:
        _gen_grass_base(img, ox, oy, pal, variant, tall=True)
    elif terrain_idx == 12:
        _gen_undergrowth_base(img, ox, oy, pal, variant)
    elif terrain_idx == 13:
        _gen_forest_floor_base(img, ox, oy, pal, variant)
    elif terrain_idx == 14:
        _gen_dense_forest_base(img, ox, oy, pal, variant)
    elif terrain_idx == 15:
        _gen_stone_base(img, ox, oy, pal, variant)
    elif terrain_idx == 16:
        _gen_rubble_base(img, ox, oy, pal, variant)
    elif terrain_idx == 17:
        _gen_mountain_base(img, ox, oy, pal, variant)
    elif terrain_idx == 18:
        _gen_snow_base(img, ox, oy, pal, variant)
    elif terrain_idx == 19:
        _gen_lava_base(img, ox, oy, pal, variant)


# ============================================================
# Transition tile generation
# ============================================================

def _generate_transition_mask(direction, tile_size=32):
    """Generate an alpha mask for a transition tile.

    Returns a 2D list of alpha values (0.0 to 1.0).
    direction: 0-3 = cardinal N,E,S,W
               4-7 = outer corner NW,NE,SE,SW
               8-11 = inner corner NW,NE,SE,SW
    """
    mask = [[0.0] * tile_size for _ in range(tile_size)]
    half = tile_size // 2
    rng = random.Random(direction * 777)

    if direction == 0:  # N edge: terrain on top half
        for y in range(tile_size):
            for x in range(tile_size):
                if y < half - 3:
                    mask[y][x] = 1.0
                elif y < half + 3:
                    # Scattered falloff
                    t = (y - (half - 3)) / 6.0
                    mask[y][x] = 1.0 - t + rng.uniform(-0.2, 0.2)
                    mask[y][x] = _clamp(mask[y][x])
    elif direction == 1:  # E edge: terrain on right half
        for y in range(tile_size):
            for x in range(tile_size):
                if x > half + 2:
                    mask[y][x] = 1.0
                elif x > half - 4:
                    t = ((half + 2) - x) / 6.0
                    mask[y][x] = 1.0 - t + rng.uniform(-0.2, 0.2)
                    mask[y][x] = _clamp(mask[y][x])
    elif direction == 2:  # S edge: terrain on bottom half
        for y in range(tile_size):
            for x in range(tile_size):
                if y > half + 2:
                    mask[y][x] = 1.0
                elif y > half - 4:
                    t = ((half + 2) - y) / 6.0
                    mask[y][x] = 1.0 - t + rng.uniform(-0.2, 0.2)
                    mask[y][x] = _clamp(mask[y][x])
    elif direction == 3:  # W edge: terrain on left half
        for y in range(tile_size):
            for x in range(tile_size):
                if x < half - 3:
                    mask[y][x] = 1.0
                elif x < half + 3:
                    t = (x - (half - 3)) / 6.0
                    mask[y][x] = 1.0 - t + rng.uniform(-0.2, 0.2)
                    mask[y][x] = _clamp(mask[y][x])
    elif direction >= 4 and direction <= 7:
        # Outer corners: terrain in one quadrant
        # 4=NW, 5=NE, 6=SE, 7=SW
        corner_x = 0 if direction in (4, 7) else tile_size
        corner_y = 0 if direction in (4, 5) else tile_size
        radius = half + 2
        for y in range(tile_size):
            for x in range(tile_size):
                dist = math.sqrt((x - corner_x) ** 2 + (y - corner_y) ** 2)
                if dist < radius - 3:
                    mask[y][x] = 1.0
                elif dist < radius + 3:
                    t = (dist - (radius - 3)) / 6.0
                    mask[y][x] = _clamp(1.0 - t + rng.uniform(-0.15, 0.15))
    elif direction >= 8 and direction <= 11:
        # Inner corners: terrain in three quadrants (one corner cut out)
        # 8=NW, 9=NE, 10=SE, 11=SW — the named corner is the one that IS filled
        # So "inner NW" means the NW corner is the concave part — terrain everywhere except SE area
        # Actually: inner corner means terrain wraps around the corner
        # Let's define: inner corner X = opposite of outer corner X
        # Inner NW corner = terrain absent in the NW quadrant interior circle
        cut_x = 0 if direction in (8, 11) else tile_size
        cut_y = 0 if direction in (8, 9) else tile_size
        radius = half - 2
        for y in range(tile_size):
            for x in range(tile_size):
                dist = math.sqrt((x - cut_x) ** 2 + (y - cut_y) ** 2)
                if dist > radius + 3:
                    mask[y][x] = 1.0
                elif dist > radius - 3:
                    t = ((radius + 3) - dist) / 6.0
                    mask[y][x] = _clamp(1.0 - t + rng.uniform(-0.15, 0.15))

    # Add organic scatter along boundaries
    for y in range(tile_size):
        for x in range(tile_size):
            if 0.1 < mask[y][x] < 0.9:
                if rng.random() > 0.6:
                    mask[y][x] = 1.0 if rng.random() > 0.5 else 0.0

    return mask


def generate_transition_tile(img, ox, oy, terrain_idx, direction):
    """Generate a transition overlay tile with alpha transparency."""
    # First generate a full base tile in a temporary image
    tmp = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
    generate_base_tile(tmp, 0, 0, terrain_idx, direction % 4)

    # Apply transition mask
    mask = _generate_transition_mask(direction, TILE)

    for y in range(TILE):
        for x in range(TILE):
            r, g, b, a = tmp.getpixel((x, y))
            alpha = int(mask[y][x] * 255)
            img.putpixel((ox + x, oy + y), (r, g, b, alpha))


# ============================================================
# Main generation
# ============================================================

def main():
    print(f"Generating terrain atlas: {WIDTH}x{HEIGHT} ({COLS}x{ROWS} tiles)")
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))

    for terrain_idx in range(20):
        row = terrain_idx
        print(f"  Row {row:2d}: {TERRAIN_NAMES[terrain_idx]}")

        # Cols 0-3: Base variants
        for variant in range(4):
            col = variant
            ox = col * TILE
            oy = row * TILE
            generate_base_tile(img, ox, oy, terrain_idx, variant)

        # Cols 4-7: Cardinal edges (N=0, E=1, S=2, W=3)
        for d in range(4):
            col = 4 + d
            ox = col * TILE
            oy = row * TILE
            generate_transition_tile(img, ox, oy, terrain_idx, d)

        # Cols 8-11: Outer corners (NW=4, NE=5, SE=6, SW=7)
        for d in range(4):
            col = 8 + d
            ox = col * TILE
            oy = row * TILE
            generate_transition_tile(img, ox, oy, terrain_idx, 4 + d)

        # Cols 12-15: Inner corners (NW=8, NE=9, SE=10, SW=11)
        for d in range(4):
            col = 12 + d
            ox = col * TILE
            oy = row * TILE
            generate_transition_tile(img, ox, oy, terrain_idx, 8 + d)

    img.save(OUTPUT)
    print(f"Saved: {OUTPUT}")
    print(f"Size: {img.size[0]}x{img.size[1]} RGBA")


if __name__ == "__main__":
    main()
