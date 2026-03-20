#!/usr/bin/env python3
"""Generate a 32x32 terrain sprite atlas (10x2 grid, 20 tiles) for the tactical view.

Uses procedural pixel art techniques with the Stardew palette for a 16-bit RPG look.
Output: assets/tilesets/sprites/terrain_atlas.png (320x64 px)
"""

import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path
import sys, random, math

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
from stardew_palette import STARDEW_PALETTE, PALETTE_ARRAY, quantize_to_palette

TILE = 32
COLS, ROWS = 10, 2
OUT = Path(__file__).resolve().parent.parent.parent / "assets" / "tilesets" / "sprites" / "terrain_atlas.png"

random.seed(42)
np.random.seed(42)

P = STARDEW_PALETTE  # shorthand

def base(color):
    return np.full((TILE, TILE, 3), color, dtype=np.uint8)

def noise_scatter(tile, color, density=0.15):
    mask = np.random.rand(TILE, TILE) < density
    tile[mask] = color
    return tile

def perlin_like(scale=8.0):
    """Simple value noise for texture variation."""
    grid = np.random.rand(TILE // 4 + 2, TILE // 4 + 2)
    out = np.zeros((TILE, TILE))
    for y in range(TILE):
        for x in range(TILE):
            gx, gy = x / scale, y / scale
            ix, iy = int(gx), int(gy)
            fx, fy = gx - ix, gy - iy
            fx, fy = fx*fx*(3-2*fx), fy*fy*(3-2*fy)  # smoothstep
            ix, iy = ix % grid.shape[1], iy % grid.shape[0]
            ix1 = (ix+1) % grid.shape[1]
            iy1 = (iy+1) % grid.shape[0]
            top = grid[iy, ix] * (1-fx) + grid[iy, ix1] * fx
            bot = grid[iy1, ix] * (1-fx) + grid[iy1, ix1] * fx
            out[y, x] = top * (1-fy) + bot * fy
    return out

def blend(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))

# ---- Tile generators ----

def deep_water():
    t = base(P[0])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.55:
                t[y, x] = P[1]
            elif noise[y, x] > 0.45:
                t[y, x] = blend(P[0], P[1], 0.3)
    # Wave highlights
    for row in [6, 14, 22, 28]:
        for x in range(TILE):
            wave_y = row + int(1.5 * math.sin(x * 0.6))
            if 0 <= wave_y < TILE:
                t[wave_y, x] = P[2]
    return t

def water():
    t = base(P[2])
    noise = perlin_like(5.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[3]
            elif noise[y, x] < 0.35:
                t[y, x] = P[1]
    for row in [8, 20]:
        for x in range(TILE):
            wave_y = row + int(math.sin(x * 0.5 + 1.0))
            if 0 <= wave_y < TILE:
                t[wave_y, x] = P[4]
    return t

def swamp_water():
    t = base(P[36])
    noise = perlin_like(7.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[37]
            elif noise[y, x] < 0.3:
                t[y, x] = P[13]
    # Lily pad dots
    for _ in range(6):
        cx, cy = random.randint(4, 27), random.randint(4, 27)
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if 0 <= cy+dy < TILE and 0 <= cx+dx < TILE:
                    t[cy+dy, cx+dx] = P[18]
    return t

def ice():
    t = base(P[30])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.65:
                t[y, x] = P[31]
            elif noise[y, x] < 0.3:
                t[y, x] = P[32]
    # Cracks
    img = Image.fromarray(t)
    draw = ImageDraw.Draw(img)
    draw.line([(5, 10), (15, 18), (28, 12)], fill=P[33], width=1)
    draw.line([(12, 25), (20, 20), (25, 28)], fill=P[33], width=1)
    return np.array(img)

def sand():
    t = base(P[6])
    noise = perlin_like(5.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[7]
            elif noise[y, x] < 0.35:
                t[y, x] = P[38]
    # Grain scatter
    noise_scatter(t, P[7], 0.08)
    return t

def mud():
    t = base(P[10])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[13]
            elif noise[y, x] < 0.3:
                t[y, x] = P[9]
    # Dark puddle spots
    for _ in range(3):
        cx, cy = random.randint(5, 26), random.randint(5, 26)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dx*dx + dy*dy <= 4 and 0 <= cy+dy < TILE and 0 <= cx+dx < TILE:
                    t[cy+dy, cx+dx] = P[13]
    return t

def clay():
    t = base(P[11])
    noise = perlin_like(7.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[12]
            elif noise[y, x] < 0.35:
                t[y, x] = P[38]
    # Dry crack lines
    img = Image.fromarray(t)
    draw = ImageDraw.Draw(img)
    draw.line([(8, 4), (12, 16), (6, 28)], fill=P[9], width=1)
    draw.line([(20, 2), (24, 14), (18, 24)], fill=P[9], width=1)
    return np.array(img)

def dirt():
    t = base(P[8])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[9]
            elif noise[y, x] < 0.3:
                t[y, x] = P[12]
    # Pebbles
    for _ in range(5):
        px, py = random.randint(2, 29), random.randint(2, 29)
        t[py, px] = P[24]
        if px+1 < TILE:
            t[py, px+1] = P[25]
    return t

def farmland():
    t = base(P[9])
    # Crop rows
    for row_y in range(2, TILE, 4):
        for x in range(TILE):
            t[row_y, x] = P[13]
            if row_y + 1 < TILE:
                t[row_y+1, x] = P[13]
    # Sprouts
    for sx in range(3, TILE, 6):
        for row_y in range(4, TILE, 8):
            if row_y-1 >= 0 and sx < TILE:
                t[row_y-1, sx] = P[14]
                t[row_y-2, sx] = P[16]
    noise_scatter(t, P[8], 0.05)
    return t

def gravel():
    t = base(P[29])
    noise = perlin_like(4.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[24]
            elif noise[y, x] < 0.35:
                t[y, x] = P[25]
    # Individual pebbles
    for _ in range(15):
        px, py = random.randint(1, 30), random.randint(1, 30)
        c = random.choice([P[24], P[25], P[28]])
        t[py, px] = c
        if px+1 < TILE:
            t[py, px+1] = c
    return t

def grass():
    t = base(P[16])
    noise = perlin_like(5.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[15]
            elif noise[y, x] < 0.3:
                t[y, x] = P[18]
    # Blade tips
    for _ in range(40):
        bx, by = random.randint(0, 31), random.randint(2, 31)
        t[by, bx] = P[14]
        t[by-1, bx] = P[15]
        if by-2 >= 0:
            t[by-2, bx] = P[17]
    return t

def tall_grass():
    t = base(P[17])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.55:
                t[y, x] = P[15]
            elif noise[y, x] < 0.3:
                t[y, x] = P[22]
    # Tall blade clusters
    for _ in range(50):
        bx, by = random.randint(0, 31), random.randint(4, 31)
        h = random.randint(3, 5)
        for i in range(h):
            if by-i >= 0:
                t[by-i, bx] = P[14] if i < 2 else P[15]
    # Seed heads
    for _ in range(8):
        sx, sy = random.randint(1, 30), random.randint(1, 6)
        t[sy, sx] = P[22]
    return t

def undergrowth():
    t = base(P[21])
    noise = perlin_like(5.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.55:
                t[y, x] = P[18]
            elif noise[y, x] < 0.35:
                t[y, x] = P[19]
    # Fern fronds
    for _ in range(6):
        cx, cy = random.randint(4, 27), random.randint(4, 27)
        for d in range(4):
            for dx, dy in [(1,0), (-1,0), (0,1), (0,-1)]:
                nx, ny = cx + dx*d, cy + dy*d
                if 0 <= nx < TILE and 0 <= ny < TILE:
                    t[ny, nx] = P[16]
    # Mushroom dots
    for _ in range(3):
        mx, my = random.randint(2, 29), random.randint(2, 29)
        t[my, mx] = P[38]
        t[my-1, mx] = P[38]
    return t

def forest_floor():
    t = base(P[18])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[19]
            elif noise[y, x] < 0.3:
                t[y, x] = P[16]
    # Tree trunk circles (top-down)
    for _ in range(2):
        cx, cy = random.randint(6, 25), random.randint(6, 25)
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                if dx*dx + dy*dy <= 6:
                    nx, ny = cx+dx, cy+dy
                    if 0 <= nx < TILE and 0 <= ny < TILE:
                        t[ny, nx] = P[9]
                if dx*dx + dy*dy <= 3:
                    nx, ny = cx+dx, cy+dy
                    if 0 <= nx < TILE and 0 <= ny < TILE:
                        t[ny, nx] = P[13]
    # Fallen leaves
    noise_scatter(t, P[22], 0.04)
    return t

def dense_forest():
    t = base(P[20])
    noise = perlin_like(4.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.55:
                t[y, x] = P[19]
            elif noise[y, x] < 0.25:
                t[y, x] = P[39]
    # Canopy blobs
    for _ in range(5):
        cx, cy = random.randint(4, 27), random.randint(4, 27)
        r = random.randint(3, 5)
        for dy in range(-r, r+1):
            for dx in range(-r, r+1):
                if dx*dx + dy*dy <= r*r:
                    nx, ny = cx+dx, cy+dy
                    if 0 <= nx < TILE and 0 <= ny < TILE:
                        if dy < 0:
                            t[ny, nx] = P[18]
                        else:
                            t[ny, nx] = P[19]
    return t

def stone():
    t = base(P[25])
    noise = perlin_like(5.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[24]
            elif noise[y, x] < 0.3:
                t[y, x] = P[26]
    # Cracks
    img = Image.fromarray(t)
    draw = ImageDraw.Draw(img)
    draw.line([(3, 8), (14, 12), (20, 6)], fill=P[27], width=1)
    draw.line([(10, 22), (18, 26), (28, 20)], fill=P[27], width=1)
    # Lichen spots
    for _ in range(4):
        lx, ly = random.randint(2, 29), random.randint(2, 29)
        draw.point((lx, ly), fill=P[21])
    return np.array(img)

def rubble():
    t = base(P[28])
    noise = perlin_like(4.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[24]
            elif noise[y, x] < 0.3:
                t[y, x] = P[25]
    # Rubble blocks
    img = Image.fromarray(t)
    draw = ImageDraw.Draw(img)
    for _ in range(4):
        bx, by = random.randint(3, 24), random.randint(3, 24)
        bw, bh = random.randint(3, 6), random.randint(3, 5)
        draw.rectangle([bx, by, bx+bw, by+bh], fill=P[25], outline=P[27])
    return np.array(img)

def mountain():
    t = base(P[27])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[26]
            elif noise[y, x] < 0.3:
                t[y, x] = P[39]
    img = Image.fromarray(t)
    draw = ImageDraw.Draw(img)
    # Mountain peak
    draw.polygon([(6, 28), (16, 4), (26, 28)], fill=P[26])
    draw.polygon([(8, 28), (16, 8), (24, 28)], fill=P[25])
    # Snow cap
    draw.polygon([(13, 10), (16, 4), (19, 10)], fill=P[30])
    draw.polygon([(14, 9), (16, 5), (18, 9)], fill=P[31])
    # Ridge shadow
    draw.line([(16, 4), (26, 28)], fill=P[27], width=1)
    return np.array(img)

def snow():
    t = base(P[30])
    noise = perlin_like(6.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[31]
            elif noise[y, x] < 0.25:
                t[y, x] = P[32]
    # Wind streaks
    for _ in range(3):
        sy = random.randint(4, 27)
        for x in range(random.randint(4, 10), random.randint(20, 30)):
            if 0 <= x < TILE:
                t[sy, x] = P[31]
    return t

def lava():
    t = base(P[35])
    noise = perlin_like(5.0)
    for y in range(TILE):
        for x in range(TILE):
            if noise[y, x] > 0.6:
                t[y, x] = P[39]
            elif noise[y, x] < 0.3:
                t[y, x] = P[34]
    # Bright lava veins
    img = Image.fromarray(t)
    draw = ImageDraw.Draw(img)
    for _ in range(5):
        pts = [(random.randint(0, 31), random.randint(0, 31)) for _ in range(3)]
        draw.line(pts, fill=P[34], width=2)
    # Hot spots
    for _ in range(4):
        hx, hy = random.randint(4, 27), random.randint(4, 27)
        draw.ellipse([hx-2, hy-2, hx+2, hy+2], fill=P[34])
        draw.point((hx, hy), fill=(255, 200, 50))
    return np.array(img)


# ---- Assemble atlas ----
GENERATORS = [
    # Row 0: Water & low elevation
    deep_water, water, swamp_water, ice, sand, mud, clay, dirt, farmland, gravel,
    # Row 1: Mid/high elevation & vegetation
    grass, tall_grass, undergrowth, forest_floor, dense_forest, stone, rubble, mountain, snow, lava,
]

atlas = np.zeros((TILE * ROWS, TILE * COLS, 3), dtype=np.uint8)

for i, gen in enumerate(GENERATORS):
    tile = gen()
    tile = quantize_to_palette(tile)
    r, c = i // COLS, i % COLS
    atlas[r*TILE:(r+1)*TILE, c*TILE:(c+1)*TILE] = tile

OUT.parent.mkdir(parents=True, exist_ok=True)
Image.fromarray(atlas).save(OUT)
print(f"Terrain atlas saved to: {OUT}")
print(f"Size: {COLS*TILE}x{ROWS*TILE} ({COLS}x{ROWS} grid of {TILE}x{TILE} tiles)")
