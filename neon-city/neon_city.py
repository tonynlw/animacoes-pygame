"""
NEON CITY // GRID 07  -  cidade cyberpunk em pixel art + ASCII (pygame)

Teclas:
    ESC     sai
    ESPACO  pausa
    S       salva screenshot (neon_city_0001.png ...)
    R       liga/desliga gravacao de frames na pasta ./frames
            (depois: ffmpeg -framerate 30 -i frames/frame_%05d.png
                            -c:v libx264 -pix_fmt yuv420p neon_city.mp4)
"""
import math
import os
import random
from dataclasses import dataclass

import pygame

# ----------------------------------------------------------------------------
# Configuracao
# ----------------------------------------------------------------------------
WIDTH, HEIGHT, SCALE = 480, 270, 3
GROUND_Y = 176
ROAD_H = HEIGHT - GROUND_Y
FPS = 60
WORLD_W = WIDTH * 2          # largura do mundo que se repete (camera panoramica)
CAMERA_SPEED = 10.0          # pixels por segundo
FOG_H = 64
KEY = (255, 0, 255)          # cor transparente das camadas

# Ceu: degrade com dithering (do topo ate o horizonte)
SKY_STEPS = (
    (3, 5, 14), (7, 10, 24), (16, 20, 36), (34, 35, 48),
    (69, 49, 56), (116, 69, 63), (177, 96, 66), (238, 143, 89),
)
HAZE = (95, 76, 71)
ROAD = (6, 8, 22)
CITY_GLOW = (94, 190, 207)
CITY_HIGHLIGHT = (177, 237, 244)
MATRIX = (74, 168, 189)
CITY_ACCENTS = (CITY_GLOW, (83, 152, 188), CITY_HIGHLIGHT)
KINDS = ("plain", "plain", "hsign", "vsign", "matrix", "tower", "tower")

BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def shade(color, factor):
    return tuple(min(255, round(c * factor)) for c in color)


# ----------------------------------------------------------------------------
# Dados
# ----------------------------------------------------------------------------
@dataclass
class Building:
    x: int
    width: int
    height: int
    color: tuple
    kind: str


@dataclass
class RainDrop:
    x: float
    y: float
    speed: float
    wind: float
    length: int
    ground: float


@dataclass
class Ripple:
    x: float
    y: float
    age: float = 0.0


@dataclass
class SkyShip:
    x: float
    y: float
    speed: float
    direction: int
    color: tuple


@dataclass
class Car:
    x: float
    y: float
    speed: float
    direction: int
    color: tuple


class GlyphCache:
    """Renderiza texto/caracteres uma vez so e reaproveita."""

    def __init__(self, font):
        self.font = font
        self.cache = {}

    def get(self, text, color):
        key = (text, color)
        surf = self.cache.get(key)
        if surf is None:
            surf = self.font.render(text, False, color)
            self.cache[key] = surf
        return surf


# ----------------------------------------------------------------------------
# Geracao de cenario (feito uma vez)
# ----------------------------------------------------------------------------
def make_background():
    bg = pygame.Surface((WIDTH, HEIGHT)).convert()
    bg.fill(ROAD)
    steps = len(SKY_STEPS) - 1

    # degrade com dithering Bayer -> visual "pixel art de verdade"
    for y in range(GROUND_Y):
        t = (y / GROUND_Y) ** 1.3 * steps
        low = min(int(t), steps - 1)
        frac = t - low
        for x in range(WIDTH):
            threshold = (BAYER[y % 4][x % 4] + 0.5) / 16
            bg.set_at((x, y), SKY_STEPS[low + 1] if frac > threshold else SKY_STEPS[low])

    # estrelas
    gen = random.Random(24)
    for _ in range(90):
        x = gen.randrange(WIDTH)
        y = gen.randrange(6, GROUND_Y - 70)
        bg.set_at((x, y), gen.choice(((120, 150, 210), (150, 110, 210), (110, 210, 220))))

    # Sol synthwave maior, com halo quente e fendas pixeladas.
    cx, cy, radius = int(WIDTH * 0.70), 66, 51
    halo = 34
    for y in range(cy - radius - halo, cy + radius + halo):
        for x in range(cx - radius - halo, cx + radius + halo):
            if not (0 <= x < WIDTH and 0 <= y < GROUND_Y):
                continue
            d = math.hypot(x - cx, y - cy)
            if d <= radius:
                continue
            strength = 1 - (d - radius) / halo
            threshold = (BAYER[y % 4][x % 4] + 0.5) / 16
            if strength > 0 and strength * 0.82 > threshold:
                halo_color = mix((238, 113, 93), (255, 201, 127), strength * 0.5)
                bg.set_at((x, y), mix(bg.get_at((x, y))[:3], halo_color, 0.66))

    for dy in range(-radius, radius + 1):
        if dy > 6:
            k = dy - 6
            if (k % 9) < k // 8:
                continue  # fenda
        half = int(math.sqrt(radius * radius - dy * dy))
        color = mix((255, 232, 161), (255, 119, 89), (dy + radius) / (2 * radius))
        pygame.draw.line(bg, color, (cx - half, cy + dy), (cx + half, cy + dy))
    return bg


def make_skyline(seed, base, min_h, max_h, min_w, max_w, window_chance, haze, palette):
    """Camada de predios distantes (parallax), pre-renderizada."""
    surf = pygame.Surface((WORLD_W, GROUND_Y)).convert()
    surf.fill(KEY)
    surf.set_colorkey(KEY)
    window_font = pygame.font.SysFont("consolas,couriernew,monospace", 6, bold=True)
    gen = random.Random(seed)
    body = mix(base, HAZE, haze)
    x = 0
    while x < WORLD_W:
        w = gen.randrange(min_w, max_w)
        h = gen.randrange(min_h, max_h)
        top = GROUND_Y - h
        accent = mix(gen.choice(palette), HAZE, haze * 0.7)
        pygame.draw.rect(surf, body, (x, top, w, h))
        pygame.draw.line(surf, mix(body, accent, 0.45), (x, top), (x + w - 1, top))
        if gen.random() < 0.4:
            step = gen.randrange(3, 7)
            pygame.draw.rect(surf, body, (x + step, top - 6, w - 2 * step, 6))
        if gen.random() < 0.35:
            ax = x + w // 2
            pygame.draw.line(surf, body, (ax, top), (ax, top - gen.randrange(8, 20)))
        for wy in range(top + 5, GROUND_Y - 4, 5):
            for wx in range(x + 3, x + w - 3, 4):
                if gen.random() < window_chance:
                    symbol = gen.choice((".", ":", "+"))
                    surf.blit(window_font.render(symbol, False, accent), (wx, wy))
        x += w + gen.randrange(0, 3)
    return surf


def make_near_city():
    gen = random.Random(82)
    buildings = []
    x = 0
    while x < WORLD_W:
        width = gen.randrange(28, 54)
        height = gen.randrange(66, 140)
        kind = gen.choice(KINDS)
        if len(buildings) in (3, 11):
            width, height, kind = 64, gen.randrange(88, 112), "billboard"
        if x + width > WORLD_W - 12:
            width = WORLD_W - x
        building_tint = shade(CITY_GLOW, gen.uniform(0.42, 0.78))
        buildings.append(Building(x, width, height, building_tint, kind))
        x += width + gen.randrange(0, 4)
    return buildings


def make_fog():
    surf = pygame.Surface((WIDTH, FOG_H), pygame.SRCALPHA)
    for y in range(FOG_H):
        surf.fill((139, 84, 68, int(72 * (y / FOG_H) ** 2)), (0, y, WIDTH, 1))
    return surf


def make_ground_fade():
    surf = pygame.Surface((WIDTH, ROAD_H), pygame.SRCALPHA)
    for y in range(ROAD_H):
        alpha = min(245, int(55 + 190 * (y / ROAD_H) ** 0.8))
        surf.fill((*ROAD, alpha), (0, y, WIDTH, 1))
    return surf


def make_overlay():
    """Vinheta + scanlines CRT, no tamanho final da janela."""
    size = (WIDTH * SCALE, HEIGHT * SCALE)
    small = pygame.Surface((48, 27), pygame.SRCALPHA)
    for y in range(27):
        for x in range(48):
            d = min(1.0, math.hypot((x - 23.5) / 24, (y - 13) / 13.5) / 1.25)
            small.set_at((x, y), (0, 0, 0, int(150 * d ** 3)))
    overlay = pygame.transform.smoothscale(small, size)
    lines = pygame.Surface(size, pygame.SRCALPHA)
    for y in range(0, size[1], SCALE):
        lines.fill((0, 0, 0, 36), (0, y + SCALE - 1, size[0], 1))
    overlay.blit(lines, (0, 0))
    return overlay


def apply_bloom(canvas):
    """Brilho neon: borra a imagem em baixa resolucao e soma por cima."""
    small = pygame.transform.smoothscale(canvas, (WIDTH // 3, HEIGHT // 3))
    tiny = pygame.transform.smoothscale(small, (WIDTH // 8, HEIGHT // 8))
    wide = pygame.transform.smoothscale(small, (WIDTH, HEIGHT))
    wide.fill((70, 70, 70), special_flags=pygame.BLEND_RGB_MULT)
    glow = pygame.transform.smoothscale(tiny, (WIDTH, HEIGHT))
    glow.blit(glow.copy(), (0, 0), special_flags=pygame.BLEND_RGB_MULT)  # realca so o forte
    canvas.blit(wide, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    canvas.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    canvas.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


def blit_wrapped(screen, layer, offset):
    offset = int(offset) % WORLD_W
    screen.blit(layer, (-offset, 0))
    screen.blit(layer, (WORLD_W - offset, 0))


def window_hash(index, row, col, tick):
    h = (index * 73856093) ^ (row * 19349663) ^ (col * 83492791)
    if (index + row + col) % 6 == 0:
        h ^= tick * 2654435761      # algumas janelas piscam
    h &= 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 2246822519) & 0xFFFFFFFF
    h ^= h >> 13
    return h


# ----------------------------------------------------------------------------
# Cena
# ----------------------------------------------------------------------------
class Scene:
    def __init__(self):
        mono = "consolas,couriernew,menlo,dejavusansmono,monospace"
        self.glyphs = GlyphCache(pygame.font.SysFont(mono, 7, bold=True))
        self.titles = GlyphCache(pygame.font.SysFont(mono, 8, bold=True))
        self.gen = random.Random(901)

        self.background = make_background()
        city_palette = (CITY_GLOW, CITY_HIGHLIGHT, (75, 139, 166))
        self.far = make_skyline(
            11, (18, 25, 50), 70, 118, 14, 34, 0.10, 0.22, city_palette
        )
        self.mid = make_skyline(
            12, (10, 17, 38), 58, 106, 20, 40, 0.18, 0.10, city_palette
        )
        self.near = make_near_city()
        self.fog = make_fog()
        self.ground_fade = make_ground_fade()
        self.sun_glow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

        g = random.Random(143)
        self.ships = [
            SkyShip(
                g.uniform(0, WIDTH),
                g.uniform(20, 108),
                g.uniform(65, 110),
                g.choice((-1, 1)),
                g.choice(CITY_ACCENTS[:2]),
            )
            for _ in range(7)
        ]
        self.cars = [
            Car(g.uniform(0, WIDTH), g.choice((40, 58, 76, 96, 118, 138)) + g.randrange(-3, 4),
                g.uniform(45, 120), g.choice((-1, 1)), g.choice(CITY_ACCENTS))
            for _ in range(30)
        ]
        self.drops = [self.new_drop(first=True) for _ in range(170)]
        self.ripples = []
        self.twinkle = [(g.randrange(WIDTH), g.randrange(8, GROUND_Y - 80), g.uniform(0, 6.28))
                        for _ in range(16)]

    # --------------------------- atualizacao ---------------------------
    def new_drop(self, first=False):
        g = self.gen
        ground = GROUND_Y + g.uniform(8, ROAD_H - 6)
        return RainDrop(
            x=g.uniform(-40, WIDTH),
            y=g.uniform(0, ground) if first else g.uniform(-HEIGHT * 0.6, -4),
            speed=g.uniform(200, 330),
            wind=g.uniform(18, 34),
            length=g.choice((3, 4, 5, 7)),
            ground=ground,
        )

    def update(self, dt):
        for ship in self.ships:
            ship.x += ship.speed * ship.direction * dt
            if ship.direction > 0 and ship.x > WIDTH + 24:
                ship.x, ship.y = -8, self.gen.uniform(20, 108)
            elif ship.direction < 0 and ship.x < -24:
                ship.x, ship.y = WIDTH + 8, self.gen.uniform(20, 108)

        for car in self.cars:
            car.x += car.speed * car.direction * dt
            if car.x > WIDTH + 12:
                car.x = -12
            elif car.x < -12:
                car.x = WIDTH + 12

        for index, drop in enumerate(self.drops):
            drop.y += drop.speed * dt
            drop.x += drop.wind * dt
            if drop.y >= drop.ground:
                if len(self.ripples) < 80 and self.gen.random() < 0.5:
                    self.ripples.append(Ripple(drop.x, drop.ground))
                self.drops[index] = self.new_drop()

        for ripple in self.ripples:
            ripple.age += dt
        self.ripples = [r for r in self.ripples if r.age < 0.55]

    # ----------------------------- desenho -----------------------------
    def draw(self, canvas, elapsed):
        cam = elapsed * CAMERA_SPEED
        canvas.blit(self.background, (0, 0))
        self.draw_sun_glow(canvas, elapsed)
        self.draw_stars(canvas, elapsed)
        blit_wrapped(canvas, self.far, cam * 0.08)
        self.draw_ships(canvas, elapsed)
        blit_wrapped(canvas, self.mid, cam * 0.28)
        self.draw_cars(canvas)
        self.draw_near(canvas, elapsed, cam)
        canvas.blit(self.fog, (0, GROUND_Y - FOG_H))
        self.draw_ground(canvas, elapsed, cam)
        self.draw_rain(canvas)
        apply_bloom(canvas)
        self.draw_hud(canvas, elapsed)

    def draw_sun_glow(self, canvas, elapsed):
        self.sun_glow.fill((0, 0, 0, 0))
        pulse = (math.sin(elapsed * 1.7) + 1) / 2
        center = (int(WIDTH * 0.70), 66)
        layers = (
            (88 + round(pulse * 6), (238, 109, 77, 7)),
            (72 + round(pulse * 5), (255, 143, 84, 10)),
            (58 + round(pulse * 4), (255, 192, 119, 12)),
        )
        for radius, color in layers:
            pygame.draw.circle(self.sun_glow, color, center, radius)
        canvas.blit(self.sun_glow, (0, 0))

    def draw_stars(self, canvas, elapsed):
        for x, y, phase in self.twinkle:
            level = 0.55 + 0.45 * math.sin(elapsed * 2.5 + phase)
            canvas.set_at((x, y), shade((200, 225, 255), level))

    def draw_ships(self, canvas, elapsed):
        for ship in self.ships:
            x = round(ship.x)
            y = round(ship.y + math.sin(elapsed * 2 + ship.x * 0.02) * 0.6)
            direction = ship.direction

            for trail in range(1, 4):
                trail_x = x - direction * trail * 3
                if 0 <= trail_x < WIDTH and 0 <= y < GROUND_Y:
                    canvas.set_at(
                        (trail_x, y),
                        shade(ship.color, 0.72 - trail * 0.16),
                    )

            pygame.draw.line(
                canvas,
                ship.color,
                (x - direction * 2, y),
                (x + direction * 2, y),
            )
            cockpit_x = x + direction * 2
            if 0 <= cockpit_x < WIDTH and 0 <= y < GROUND_Y:
                canvas.set_at((cockpit_x, y), (226, 244, 238))

    def draw_cars(self, canvas):
        for car in self.cars:
            x, y, d = round(car.x), round(car.y), car.direction
            for i in range(1, 8):
                canvas.set_at((x - d * i, y), shade(car.color, 0.75 - i * 0.09))
            canvas.set_at((x, y), (235, 255, 255))

    def draw_near(self, canvas, elapsed, cam):
        offset = int(cam) % WORLD_W
        tick = int(elapsed * 1.5)
        for index, b in enumerate(self.near):
            for shift in (0, WORLD_W):
                sx = b.x - offset + shift
                if sx + b.width < 0 or sx > WIDTH:
                    continue
                self.draw_building(canvas, b, index, sx, elapsed, tick)

    def draw_building(self, canvas, b, index, sx, elapsed, tick):
        top = GROUND_Y - b.height
        dim = shade(b.color, 0.38)
        mid = shade(b.color, 0.60)

        pygame.draw.rect(canvas, (8, 11, 30), (sx, top, b.width, b.height))
        for fy in range(top + 6, GROUND_Y, 9):
            pygame.draw.line(canvas, (11, 16, 40), (sx + 1, fy), (sx + b.width - 2, fy))
        pygame.draw.line(canvas, dim, (sx, top), (sx, GROUND_Y))
        pygame.draw.line(canvas, (4, 6, 18), (sx + b.width - 1, top), (sx + b.width - 1, GROUND_Y))
        pygame.draw.line(canvas, b.color, (sx, top), (sx + b.width - 1, top))
        pygame.draw.line(canvas, dim, (sx, GROUND_Y - 1), (sx + b.width - 1, GROUND_Y - 1))

        # Janelas pequenas em blocos de luz, sem caracteres.
        if b.kind != "matrix":
            for row, wy in enumerate(range(top + 8, GROUND_Y - 10, 9)):
                for col, wx in enumerate(range(sx + 4, sx + b.width - 5, 7)):
                    h = window_hash(index, row, col, tick)
                    r = h % 100
                    if r >= 46:
                        continue
                    color = CITY_HIGHLIGHT if r < 6 else (b.color if r < 26 else mid)
                    symbol = (".", ":", "+", "=")[(h >> 8) % 4]
                    canvas.blit(self.glyphs.get(symbol, color), (wx, wy))

        if b.kind == "hsign":
            self.draw_hsign(canvas, b, index, sx, top, elapsed)
        elif b.kind == "vsign":
            self.draw_vsign(canvas, b, index, sx, top, elapsed)
        elif b.kind == "matrix":
            self.draw_matrix(canvas, b, index, sx, top, elapsed)
        elif b.kind == "tower":
            tx = sx + b.width // 2
            tower_top = max(22, top - 14 - index % 9)
            pygame.draw.line(canvas, dim, (tx, top), (tx, tower_top))
            blink = math.sin(elapsed * 3 + index) > 0.2
            pygame.draw.rect(
                canvas,
                CITY_HIGHLIGHT if blink else shade(b.color, 0.3),
                (tx - 1, tower_top - 2, 3, 2),
            )
        elif b.kind == "billboard":
            self.draw_billboard(canvas, b, sx, top, elapsed)

    def draw_hsign(self, canvas, b, index, sx, top, elapsed):
        on = (int(elapsed * 6) + index * 5) % 41 != 0
        y = top + 10 + (index * 5) % 30
        color = b.color if on else shade(b.color, 0.3)
        pygame.draw.rect(canvas, (7, 12, 29), (sx + 3, y, b.width - 6, 13))
        pygame.draw.rect(canvas, shade(color, 0.25), (sx + 3, y, b.width - 6, 13), 1)
        pygame.draw.line(canvas, color, (sx + 3, y), (sx + b.width - 4, y))
        pygame.draw.line(canvas, shade(color, 0.5), (sx + 3, y + 12), (sx + b.width - 4, y + 12))
        for block in range(3):
            block_x = sx + 7 + block * max(5, (b.width - 17) // 3)
            block_height = 3 + (index + block) % 2 * 2
            pygame.draw.rect(canvas, color, (block_x, y + 3, 3, block_height))

    def draw_vsign(self, canvas, b, index, sx, top, elapsed):
        on = (int(elapsed * 5) + index * 3) % 29 != 0
        color = mix(b.color, CITY_HIGHLIGHT, 0.45)
        color = color if on else shade(color, 0.3)
        x = sx + b.width - 11
        y = top + 8 + (index * 3) % 12
        panel_height = min(43, GROUND_Y - y - 6)
        pygame.draw.rect(canvas, (7, 10, 26), (x - 2, y - 2, 9, panel_height + 4))
        pygame.draw.rect(canvas, shade(color, 0.6), (x - 2, y - 2, 9, panel_height + 4), 1)
        for row, panel_y in enumerate(range(y + 3, y + panel_height - 2, 6)):
            width = 3 + (row + index) % 3
            pygame.draw.rect(canvas, color, (x, panel_y, width, 2))

    def draw_matrix(self, canvas, b, index, sx, top, elapsed):
        tick = int(elapsed * 6)
        pygame.draw.rect(canvas, (4, 14, 20), (sx + 1, top + 1, b.width - 2, b.height - 2))
        for c, cx in enumerate(range(sx + 4, sx + b.width - 5, 6)):
            speed = 18 + (c * 13 + index * 7) % 26
            head = top + (elapsed * speed + c * 29 + index * 11) % (b.height + 48) - 24
            for t in range(7):
                y = head - t * 8
                if y < top + 2 or y > GROUND_Y - 9:
                    continue
                color = CITY_HIGHLIGHT if t == 0 else shade(MATRIX, 1 - t * 0.14)
                block_width = 3 if (c + t + tick) % 3 else 2
                pygame.draw.rect(canvas, color, (cx, int(y), block_width, 4))

    def draw_billboard(self, canvas, b, sx, top, elapsed):
        by = max(20, top - 20)
        panel_width = b.width - 4
        panel_height = 16
        pygame.draw.line(canvas, (40, 44, 80), (sx + 8, top), (sx + 8, by + panel_height))
        pygame.draw.line(
            canvas,
            (40, 44, 80),
            (sx + b.width - 9, top),
            (sx + b.width - 9, by + panel_height),
        )
        pygame.draw.rect(canvas, (8, 10, 28), (sx + 2, by, panel_width, panel_height))
        pygame.draw.rect(canvas, CITY_GLOW, (sx + 2, by, panel_width, panel_height), 1)

        # Abstracao neon animada em blocos, no lugar do letreiro de texto.
        pulse = (math.sin(elapsed * 2.4) + 1) / 2
        horizon = by + 12
        pygame.draw.line(canvas, shade(CITY_GLOW, 0.65), (sx + 5, horizon), (sx + b.width - 7, horizon))
        sun_x = sx + b.width // 2
        pygame.draw.circle(canvas, mix((238, 119, 83), (255, 221, 157), pulse), (sun_x, by + 6), 3)
        for block in range(5):
            block_x = sx + 6 + block * 9
            block_h = 2 + (block * 7 + int(elapsed * 5)) % 5
            pygame.draw.rect(
                canvas,
                shade(CITY_GLOW, 0.65 + pulse * 0.35),
                (block_x, horizon - block_h, 3, block_h),
            )

    def draw_ground(self, canvas, elapsed, cam):
        strip = canvas.subsurface((0, GROUND_Y - ROAD_H, WIDTH, ROAD_H)).copy()
        mirror = pygame.transform.flip(strip, False, True)
        mirror.fill((210, 220, 255), special_flags=pygame.BLEND_RGB_MULT)
        pygame.draw.rect(canvas, ROAD, (0, GROUND_Y, WIDTH, ROAD_H))
        for i in range(ROAD_H):
            if i > 8 and (i * 7) % 6 == 0:
                continue  # linhas vazias = efeito de asfalto molhado
            wobble = round(math.sin(elapsed * 2.4 + i * 0.5) * (0.6 + i * 0.035))
            canvas.blit(mirror, (wobble, GROUND_Y + i), (0, i, WIDTH, 1))
        canvas.blit(self.ground_fade, (0, GROUND_Y))
        self.draw_neon_reflections(canvas, elapsed, cam)

        pygame.draw.line(canvas, (153, 104, 97), (0, GROUND_Y), (WIDTH, GROUND_Y))
        for index, x in enumerate(range(12, WIDTH, 37)):
            shimmer = 0.65 + 0.35 * math.sin(elapsed * 3 + index)
            accent = CITY_ACCENTS[index % len(CITY_ACCENTS)]
            y = GROUND_Y + 10 + (index * 13) % 70
            width = 8 + index % 12
            pygame.draw.line(canvas, shade(accent, 0.42 * shimmer), (x, y), (x + width, y))

    def draw_neon_reflections(self, canvas, elapsed, cam):
        offset = int(cam) % WORLD_W
        tick = int(elapsed * 2)

        for index, building in enumerate(self.near):
            for shift in (0, WORLD_W):
                sx = building.x - offset + shift
                if sx + building.width < 0 or sx > WIDTH:
                    continue
                if window_hash(index, 0, 0, tick) % 100 >= 70:
                    continue

                x = sx + building.width // 2
                color = mix(building.color, CITY_HIGHLIGHT, 0.2)
                for step in range(2, ROAD_H - 3, 4):
                    distance = step / ROAD_H
                    wobble = round(math.sin(elapsed * 1.8 + step * 0.17 + index) * (1 + distance * 3))
                    brightness = 0.34 * (1 - distance * 0.72)
                    reflected = mix(ROAD, color, brightness)
                    width = 1 + int(distance * 2)
                    y = GROUND_Y + step
                    pygame.draw.line(
                        canvas,
                        reflected,
                        (x + wobble - width, y),
                        (x + wobble + width, y),
                    )

        sun_x = int(WIDTH * 0.70)
        for step in range(2, ROAD_H - 2, 3):
            if (step + tick) % 11 > 7:
                continue
            distance = step / ROAD_H
            half_width = 2 + round(distance * 25)
            wobble = round(math.sin(elapsed * 2.1 + step * 0.22) * (1 + distance * 3))
            intensity = 0.34 * (1 - distance * 0.68)
            reflection = mix(ROAD, (255, 157, 101), intensity)
            y = GROUND_Y + step
            pygame.draw.line(
                canvas,
                reflection,
                (sun_x + wobble - half_width, y),
                (sun_x + wobble + half_width, y),
            )

    def draw_rain(self, canvas):
        for ripple in self.ripples:
            radius = 2 + ripple.age * 16
            color = mix((140, 210, 255), ROAD, ripple.age / 0.55)
            rect = pygame.Rect(0, 0, int(radius * 2), max(2, int(radius * 2 / 3)))
            rect.center = (round(ripple.x), round(ripple.y))
            pygame.draw.ellipse(canvas, color, rect, 1)
        for drop in self.drops:
            x, y = round(drop.x), round(drop.y)
            slant = round(drop.wind / drop.speed * drop.length)
            color = (120, 190, 235) if drop.speed > 270 else (70, 130, 180)
            pygame.draw.line(canvas, color, (x, y), (x - slant, y - drop.length))

    def draw_hud(self, canvas, elapsed):
        cyan = (90, 233, 255)
        canvas.blit(self.titles.get("NEON CITY // GRID 07", cyan), (10, 10))
        canvas.blit(self.titles.get("PIXEL SIGNAL : 98%", (70, 155, 255)), (10, 22))
        pygame.draw.line(canvas, (44, 126, 158), (10, 33), (110, 33))
        stamp = f"{int(elapsed // 60):02}:{int(elapsed % 60):02}:{int(elapsed * 100) % 100:02}"
        label = self.titles.get(stamp, (255, 183, 132))
        canvas.blit(label, (WIDTH - label.get_width() - 10, 10))
        if int(elapsed * 1.6) % 2 == 0:
            pygame.draw.rect(canvas, (255, 158, 101), (WIDTH - label.get_width() - 20, 12, 5, 5))
        canvas.blit(self.titles.get("RAIN:ON  WIND:12KM/H", (70, 120, 160)), (10, HEIGHT - 16))


# ----------------------------------------------------------------------------
# Programa principal
# ----------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH * SCALE, HEIGHT * SCALE))
    pygame.display.set_caption("Neon City - Pixel Hologram")
    canvas = pygame.Surface((WIDTH, HEIGHT)).convert()
    scene = Scene()
    overlay = make_overlay()
    clock = pygame.time.Clock()

    elapsed = 0.0
    paused = False
    recording = False
    frame_number = 0
    shot_number = 0
    running = True

    while running:
        if recording:
            dt = 1 / 30
            clock.tick(30)
        else:
            dt = min(clock.tick(FPS) / 1000, 0.05)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_s:
                    shot_number += 1
                    pygame.image.save(screen, f"neon_city_{shot_number:04d}.png")
                elif event.key == pygame.K_r:
                    recording = not recording
                    if recording:
                        os.makedirs("frames", exist_ok=True)
                        frame_number = 0

        if not paused:
            elapsed += dt
            scene.update(dt)

        scene.draw(canvas, elapsed)
        pygame.transform.scale(canvas, screen.get_size(), screen)
        screen.blit(overlay, (0, 0))
        pygame.display.flip()

        if recording:
            frame_number += 1
            pygame.image.save(screen, f"frames/frame_{frame_number:05d}.png")

    pygame.quit()


if __name__ == "__main__":
    main()
