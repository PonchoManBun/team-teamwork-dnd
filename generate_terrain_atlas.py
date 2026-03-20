#!/usr/bin/env python3
"""Generate a 320x64 terrain sprite sheet atlas (10 cols x 2 rows, 32x32 tiles)."""

import math
import random
from PIL import Image

random.seed(42)

TILE = 32
COLS = 10
ROWS = 2
WIDTH = COLS * TILE
HEIGHT = ROWS * TILE
OUTPUT = "/home/jetson/team-teamwork-dnd/assets/tilesets/sprites/terrain_atlas.png"


# --- Noise helpers ---

def _noise_grid(size=64):
    """Create a random value grid for noise generation."""
    return [[random.random() for _ in range(size)] for _ in range(size)]

_GRID = _noise_grid()

def _lerp(a, b, t):
    return a + (b - a) * t

def value_noise(x, y, scale=8.0, grid=None):
    """Simple value noise with bilinear interpolation, returns 0..1."""
    if grid is None:
        grid = _GRID
    sx = (x / scale) % (len(grid) - 1)
    sy = (y / scale) % (len(grid[0]) - 1)
    ix, iy = int(sx), int(sy)
    fx, fy = sx - ix, sy - iy
    # smooth
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    top = _lerp(grid[ix][iy], grid[ix + 1][iy], fx)
    bot = _lerp(grid[ix][iy + 1], grid[ix + 1][iy + 1], fx)
    return _lerp(top, bot, fy)

def octave_noise(x, y, octaves=3, scale=8.0):
    """Multi-octave value noise for more detail."""
    val = 0.0
    amp = 1.0
    freq = 1.0
    total_amp = 0.0
    for _ in range(octaves):
        val += value_noise(x * freq, y * freq, scale) * amp
        total_amp += amp
        amp *= 0.5
        freq *= 2.0
    return val / total_amp

def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(v)))


# --- Color helpers ---

def mix(c1, c2, t):
    """Mix two RGB tuples."""
    return tuple(clamp(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


# --- Tile generators ---

def gen_deep_water(px, py):
    n = octave_noise(px + 100, py + 100, 3, 6.0)
    wave = math.sin(px * 0.4 + py * 0.3 + n * 4) * 0.5 + 0.5
    r = clamp(10 + wave * 20 + n * 15)
    g = clamp(30 + wave * 30 + n * 20)
    b = clamp(80 + wave * 40 + n * 30)
    if wave > 0.85 and n > 0.55:
        r, g, b = clamp(r + 40), clamp(g + 50), clamp(b + 60)
    return (r, g, b)

def gen_water(px, py):
    n = octave_noise(px + 200, py + 200, 3, 7.0)
    wave = math.sin(px * 0.5 + py * 0.2 + n * 3) * 0.5 + 0.5
    r = clamp(30 + wave * 25 + n * 20)
    g = clamp(70 + wave * 35 + n * 25)
    b = clamp(140 + wave * 40 + n * 20)
    if wave > 0.88:
        r, g, b = clamp(r + 50), clamp(g + 55), clamp(b + 40)
    return (r, g, b)

def gen_swamp_water(px, py):
    n = octave_noise(px + 300, py + 300, 3, 6.0)
    wave = math.sin(px * 0.3 + py * 0.4 + n * 2) * 0.5 + 0.5
    r = clamp(40 + wave * 20 + n * 25)
    g = clamp(60 + wave * 30 + n * 30)
    b = clamp(40 + wave * 15 + n * 15)
    # algae spots
    if n > 0.6 and wave > 0.5:
        g = clamp(g + 30)
    return (r, g, b)

def gen_ice(px, py):
    n = octave_noise(px + 400, py + 400, 2, 10.0)
    base = 200 + n * 40
    r = clamp(base - 10)
    g = clamp(base)
    b = clamp(base + 20)
    # crack lines
    crack = math.sin(px * 1.2 + n * 8) * math.cos(py * 0.9 + n * 6)
    if abs(crack) < 0.08:
        r, g, b = clamp(r - 40), clamp(g - 30), clamp(b - 10)
    # sparkle
    if random.random() < 0.03:
        r, g, b = 240, 245, 255
    return (r, g, b)

def gen_sand(px, py):
    n = octave_noise(px + 500, py + 500, 3, 5.0)
    grain = random.random() * 15
    dune = math.sin(px * 0.2 + py * 0.1 + n * 3) * 0.5 + 0.5
    r = clamp(194 + n * 30 + grain + dune * 15)
    g = clamp(168 + n * 25 + grain + dune * 10)
    b = clamp(110 + n * 15 + grain * 0.5)
    return (r, g, b)

def gen_mud(px, py):
    n = octave_noise(px + 600, py + 600, 3, 5.0)
    speckle = random.random() * 12
    r = clamp(90 + n * 30 + speckle)
    g = clamp(65 + n * 20 + speckle * 0.7)
    b = clamp(40 + n * 10 + speckle * 0.3)
    # moisture
    if n > 0.65:
        r, g, b = clamp(r - 15), clamp(g - 10), clamp(b + 5)
    return (r, g, b)

def gen_clay(px, py):
    n = octave_noise(px + 700, py + 700, 2, 6.0)
    speckle = random.random() * 10
    r = clamp(150 + n * 25 + speckle)
    g = clamp(95 + n * 15 + speckle * 0.5)
    b = clamp(60 + n * 10)
    return (r, g, b)

def gen_dirt(px, py):
    n = octave_noise(px + 800, py + 800, 3, 5.0)
    speckle = random.random() * 15
    r = clamp(115 + n * 30 + speckle)
    g = clamp(80 + n * 20 + speckle * 0.6)
    b = clamp(50 + n * 10 + speckle * 0.3)
    # small pebbles
    if random.random() < 0.04:
        offset = random.randint(-15, 15)
        r, g, b = clamp(r + offset), clamp(g + offset), clamp(b + offset)
    return (r, g, b)

def gen_farmland(px, py):
    n = octave_noise(px + 900, py + 900, 2, 6.0)
    # tilled rows every 4 pixels
    row = (py % 4)
    if row < 2:
        r = clamp(100 + n * 20)
        g = clamp(70 + n * 15)
        b = clamp(40 + n * 8)
    else:
        r = clamp(85 + n * 15)
        g = clamp(58 + n * 12)
        b = clamp(32 + n * 6)
    # occasional green sprout
    if row == 0 and px % 6 == 3 and random.random() < 0.5:
        r, g, b = 50, clamp(120 + n * 30), 35
    return (r, g, b)

def gen_gravel(px, py):
    n = octave_noise(px + 1000, py + 1000, 2, 4.0)
    base_r, base_g, base_b = 130 + n * 20, 120 + n * 18, 105 + n * 15
    # random stone shapes
    stone_hash = ((px * 7 + py * 13) % 17)
    if stone_hash < 5:
        shade = random.randint(-20, 20)
        base_r += shade
        base_g += shade
        base_b += shade
    return (clamp(base_r), clamp(base_g), clamp(base_b))

def gen_grass(px, py):
    n = octave_noise(px + 1100, py + 1100, 3, 6.0)
    r = clamp(40 + n * 25)
    g = clamp(120 + n * 45)
    b = clamp(30 + n * 15)
    # blade highlights
    if random.random() < 0.08:
        g = clamp(g + 30)
    return (r, g, b)

def gen_tall_grass(px, py):
    n = octave_noise(px + 1200, py + 1200, 3, 5.0)
    r = clamp(35 + n * 20)
    g = clamp(100 + n * 50)
    b = clamp(25 + n * 15)
    # tall blade tips (lighter at top of groups)
    blade = (py + int(n * 10)) % 5
    if blade == 0:
        g = clamp(g + 40)
        r = clamp(r + 10)
    elif blade == 4:
        g = clamp(g - 20)
        r = clamp(r - 5)
    return (r, g, b)

def gen_undergrowth(px, py):
    n = octave_noise(px + 1300, py + 1300, 3, 4.0)
    # dark earth base
    r = clamp(50 + n * 20)
    g = clamp(40 + n * 15)
    b = clamp(25 + n * 10)
    # leaf litter
    leaf = ((px * 11 + py * 7) % 13)
    if leaf < 3:
        r = clamp(r + 30 + random.randint(0, 20))
        g = clamp(g + 15 + random.randint(0, 10))
    elif leaf < 5:
        g = clamp(g + 25)
    # twigs
    if random.random() < 0.03:
        r, g, b = clamp(r + 40), clamp(g + 20), clamp(b + 10)
    return (r, g, b)

def gen_dense_forest(px, py):
    n = octave_noise(px + 1400, py + 1400, 3, 5.0)
    # dark canopy
    r = clamp(15 + n * 25)
    g = clamp(50 + n * 40)
    b = clamp(15 + n * 15)
    # leaf cluster patterns (circular blobs from above)
    cx, cy = (px % 12) - 6, (py % 10) - 5
    dist = math.sqrt(cx * cx + cy * cy)
    if dist < 4:
        g = clamp(g + 20 - dist * 4)
    elif dist < 5:
        g = clamp(g - 15)
        r = clamp(r - 5)
    return (r, g, b)

def gen_stone(px, py):
    n = octave_noise(px + 1500, py + 1500, 3, 6.0)
    base = 120 + n * 40
    r = clamp(base)
    g = clamp(base - 3)
    b = clamp(base - 5)
    # crack lines
    crack1 = math.sin(px * 0.8 + n * 6) * math.cos(py * 1.1 + n * 4)
    if abs(crack1) < 0.06:
        r, g, b = clamp(r - 30), clamp(g - 30), clamp(b - 25)
    return (r, g, b)

def gen_rubble(px, py):
    n = octave_noise(px + 1600, py + 1600, 2, 4.0)
    base = 105 + n * 35
    # chunky stone pieces
    chunk = ((px * 5 + py * 9) % 11)
    if chunk < 4:
        shade = random.randint(-25, 25)
        base += shade
    r = clamp(base + 5)
    g = clamp(base)
    b = clamp(base - 8)
    # shadow between stones
    if chunk == 4 or chunk == 8:
        r, g, b = clamp(r - 30), clamp(g - 30), clamp(b - 25)
    return (r, g, b)

def gen_mountain(px, py):
    n = octave_noise(px + 1700, py + 1700, 3, 7.0)
    # peaked terrain: lighter at top, darker at bottom
    height_factor = 1.0 - (py / TILE)
    base = 90 + n * 40 + height_factor * 60
    r = clamp(base + 5)
    g = clamp(base)
    b = clamp(base - 5)
    # rock texture cracks
    crack = math.sin(px * 0.6 + py * 0.4 + n * 5)
    if abs(crack) < 0.1:
        r, g, b = clamp(r - 20), clamp(g - 18), clamp(b - 15)
    # snow cap hint at very top
    if py < 6 and n > 0.4:
        snow = (6 - py) / 6.0 * n
        r = clamp(r + snow * 80)
        g = clamp(g + snow * 80)
        b = clamp(b + snow * 90)
    return (r, g, b)

def gen_snow(px, py):
    n = octave_noise(px + 1800, py + 1800, 2, 8.0)
    base = 230 + n * 20
    r = clamp(base)
    g = clamp(base + 2)
    b = clamp(base + 8)
    # subtle blue shadow dithering
    if (px + py) % 2 == 0 and n < 0.4:
        r = clamp(r - 12)
        g = clamp(g - 8)
        b = clamp(b + 5)
    # sparkle
    if random.random() < 0.02:
        r, g, b = 255, 255, 255
    return (r, g, b)

def gen_lava(px, py):
    n = octave_noise(px + 1900, py + 1900, 3, 5.0)
    # dark crust base
    r = clamp(40 + n * 20)
    g = clamp(15 + n * 10)
    b = clamp(10 + n * 5)
    # bright crack patterns
    crack1 = math.sin(px * 0.7 + n * 8) * math.cos(py * 0.5 + n * 6)
    crack2 = math.sin(px * 0.3 + py * 0.6 + n * 4)
    if abs(crack1) < 0.12 or abs(crack2) < 0.08:
        intensity = 1.0 - min(abs(crack1), abs(crack2)) * 5
        intensity = max(0, intensity)
        r = clamp(200 + intensity * 55)
        g = clamp(100 + intensity * 80 - n * 40)
        b = clamp(10 + intensity * 20)
    # hot glow spots
    if n > 0.7:
        r = clamp(r + 40)
        g = clamp(g + 25)
    return (r, g, b)


# --- Terrain list (order = position in atlas) ---
TERRAINS = [
    # Row 0 (top)
    gen_deep_water,   # 0
    gen_water,        # 1
    gen_swamp_water,  # 2
    gen_ice,          # 3
    gen_sand,         # 4
    gen_mud,          # 5
    gen_clay,         # 6
    gen_dirt,         # 7
    gen_farmland,     # 8
    gen_gravel,       # 9
    # Row 1 (bottom)
    gen_grass,        # 10
    gen_tall_grass,   # 11
    gen_undergrowth,  # 12
    gen_dense_forest, # 13
    gen_stone,        # 14
    gen_rubble,       # 15
    gen_mountain,     # 16
    gen_snow,         # 17
    gen_lava,         # 18
]

def main():
    img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
    pixels = img.load()

    for idx, gen_func in enumerate(TERRAINS):
        col = idx % COLS
        row = idx // COLS
        ox = col * TILE
        oy = row * TILE
        for y in range(TILE):
            for x in range(TILE):
                pixels[ox + x, oy + y] = gen_func(x, y)

    # Fill any remaining tile slot (slot 19) with a checkerboard "missing" pattern
    if len(TERRAINS) < COLS * ROWS:
        for idx in range(len(TERRAINS), COLS * ROWS):
            col = idx % COLS
            row = idx // COLS
            ox = col * TILE
            oy = row * TILE
            for y in range(TILE):
                for x in range(TILE):
                    if (x // 4 + y // 4) % 2 == 0:
                        pixels[ox + x, oy + y] = (255, 0, 255)
                    else:
                        pixels[ox + x, oy + y] = (0, 0, 0)

    img.save(OUTPUT)
    print(f"Saved {img.size[0]}x{img.size[1]} atlas to {OUTPUT}")

if __name__ == "__main__":
    main()
