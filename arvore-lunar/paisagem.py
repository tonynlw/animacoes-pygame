"""Paisagem azul em pixel art com textura densa de pontos ASCII."""

import math
import random
import sys

import pygame


WIDTH, HEIGHT = 720, 960
GRID = 4
ART_WIDTH, ART_HEIGHT = WIDTH // GRID, HEIGHT // GRID
FPS = 60
GROUND_Y = 211
TREE_X = 88

NIGHT_TOP = (2, 6, 18)
NIGHT_HORIZON = (8, 24, 48)
PLANET_BLUE = (68, 153, 235)
PLANET_LIGHT = (164, 218, 255)
TREE_WHITE = (218, 236, 255)
LEAF_BLUE = ((26, 79, 146), (33, 116, 190), (53, 158, 219), (108, 198, 245))
PETAL_BLUE = ((136, 190, 239), (190, 223, 251), (238, 248, 255))
WATER_BLUE = ((18, 83, 133), (26, 121, 177), (61, 166, 216), (156, 218, 246))
MOSS_GREEN = ((9, 48, 47), (15, 77, 65), (35, 112, 78), (83, 148, 88))


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def ease(value):
    value = clamp(value)
    return value * value * (3 - 2 * value)


def mix(first, second, amount):
    return tuple(round(a + (b - a) * amount) for a, b in zip(first, second))


class Particle:
    def __init__(self, rng, x, y, kind):
        self.x = x
        self.y = y
        self.kind = kind
        self.age = 0.0
        self.phase = rng.uniform(0, math.tau)

        if kind == "leaf":
            self.vx = rng.uniform(-1.5, 3.2)
            self.vy = rng.uniform(2.4, 4.4)
            self.sway = rng.uniform(2.3, 4.5)
            self.life = rng.uniform(8.0, 13.0)
            self.color = rng.choice(LEAF_BLUE[1:])
            self.size = rng.choice((1, 1, 2))
        elif kind == "petal":
            self.vx = rng.uniform(-1.0, 2.0)
            self.vy = rng.uniform(2.6, 4.2)
            self.sway = rng.uniform(3.0, 5.5)
            self.life = rng.uniform(9.0, 13.0)
            self.color = rng.choice(PETAL_BLUE)
            self.rotation = rng.uniform(0, math.tau)
        elif kind == "wind":
            self.vx = rng.uniform(17, 27)
            self.vy = rng.uniform(-0.2, 0.2)
            self.sway = rng.uniform(0.7, 1.8)
            self.life = rng.uniform(5.2, 7.5)
            self.color = rng.choice(((44, 99, 155), (62, 132, 190), (89, 163, 214)))
            self.size = 1
        else:
            self.vx = rng.uniform(5, 14)
            self.vy = rng.uniform(-8, -2)
            self.sway = 1.0
            self.life = rng.uniform(1.0, 2.0)
            self.color = rng.choice(PETAL_BLUE)
            self.size = 1

    def update(self, dt):
        self.age += dt
        wave = math.sin(self.age * 1.4 + self.phase)
        if self.kind in ("leaf", "petal"):
            self.x += (self.vx + wave * self.sway) * dt
            self.y += (self.vy + abs(wave) * 0.45) * dt
            self.vy = min(7.0, self.vy + 0.12 * dt)
        elif self.kind == "wind":
            self.x += self.vx * dt
            self.y += (self.vy + wave * self.sway) * dt
        else:
            self.x += (self.vx + wave * 2) * dt
            self.y += self.vy * dt
        return self.age < self.life and self.x < ART_WIDTH + 8 and self.y < ART_HEIGHT + 8


class PixelLandscape:
    def __init__(self):
        self.rng = random.Random(2026)
        self.elapsed = 0.0
        self.next_spark = 3.3
        self.next_leaf = 14.7
        self.next_petal = 16.0
        self.next_wind = 9.0
        self.particles = []
        self.fallen_leaves = set()
        self.art = pygame.Surface((ART_WIDTH, ART_HEIGHT))
        self.dot_mask = self.make_dot_mask()
        self.stars = [
            (self.rng.randrange(ART_WIDTH), self.rng.randrange(5, 145),
             self.rng.uniform(0, math.tau), self.rng.uniform(0.4, 1.0))
            for _ in range(72)
        ]
        self.branches = self.make_branches()
        self.leaves = self.make_leaves()
        self.waterfall_plants = self.make_waterfall_plants()

    def make_waterfall_plants(self):
        plants = []
        for _ in range(280):
            side = self.rng.choice((-1, 1))
            bank_x = self.rng.uniform(120, 132) if side < 0 else self.rng.uniform(174, 188)
            plants.append((
                bank_x,
                self.rng.uniform(72, GROUND_Y + 18),
                self.rng.choice(MOSS_GREEN),
                self.rng.choice((1, 1, 2)),
            ))
        return plants

    def make_dot_mask(self):
        mask = pygame.Surface((WIDTH, HEIGHT))
        mask.fill((66, 75, 91))
        for y in range(GRID // 2, HEIGHT, GRID):
            for x in range(GRID // 2, WIDTH, GRID):
                pygame.draw.circle(mask, (244, 249, 255), (x, y), 1)
        return mask

    def make_branches(self):
        branches = []

        def grow(x, y, angle, length, depth, level):
            if depth <= 0 or length < 2:
                return
            end_x = x + math.cos(angle) * length
            end_y = y + math.sin(angle) * length
            branches.append((x, y, end_x, end_y, level, depth))

            spread = self.rng.uniform(0.27, 0.43)
            scale = self.rng.uniform(0.67, 0.79)
            grow(end_x, end_y, angle - spread, length * scale, depth - 1, level + 1)
            grow(end_x, end_y, angle + spread, length * scale, depth - 1, level + 1)
            if depth >= 5 and self.rng.random() < 0.7:
                side = self.rng.choice((-1, 1))
                grow(end_x, end_y, angle + spread * 0.3 * side,
                     length * scale * 0.72, depth - 2, level + 1)

        grow(TREE_X, GROUND_Y, -math.pi / 2, 45, 8, 0)
        return branches

    def make_leaves(self):
        leaves = []
        for x1, y1, x2, y2, level, depth in self.branches:
            if depth != 1:
                continue
            for _ in range(self.rng.randint(3, 5)):
                leaves.append((
                    x2 + self.rng.uniform(-3.2, 3.2),
                    y2 + self.rng.uniform(-2.8, 2.8),
                    level,
                    self.rng.choice(LEAF_BLUE),
                ))
        return leaves

    def draw_sky(self):
        for y in range(ART_HEIGHT):
            color = mix(NIGHT_TOP, NIGHT_HORIZON, (y / ART_HEIGHT) ** 1.7)
            pygame.draw.line(self.art, color, (0, y), (ART_WIDTH - 1, y))

        for x, y, phase, strength in self.stars:
            twinkle = 0.6 + 0.4 * math.sin(self.elapsed * 1.4 + phase)
            blue = int(95 + 135 * twinkle * strength)
            self.art.set_at((x, y), (blue // 2, int(blue * 0.78), blue))

    def draw_ring_arc(self, progress, upper):
        if progress <= 0:
            return
        center_x, center_y = self.planet_center()
        start = math.pi if upper else 0
        steps = max(2, int(36 * progress))
        points = []
        rotation = self.elapsed * 0.16
        cos_rotation = math.cos(rotation)
        sin_rotation = math.sin(rotation)
        for index in range(steps + 1):
            angle = start + math.pi * progress * index / steps
            local_x = math.cos(angle) * 36
            local_y = math.sin(angle) * 11 + math.cos(angle) * 2
            x = center_x + local_x * cos_rotation - local_y * sin_rotation
            y = center_y + local_x * sin_rotation + local_y * cos_rotation
            points.append((round(x), round(y)))
        pygame.draw.lines(self.art, (47, 123, 194), False, points, 2)
        highlight = [(x, y - 1) for x, y in points]
        pygame.draw.lines(self.art, (104, 183, 238), False, highlight, 1)

        if progress >= 0.95:
            marker_angle = self.elapsed * 0.55
            marker_local_x = math.cos(marker_angle) * 36
            marker_local_y = math.sin(marker_angle) * 11 + math.cos(marker_angle) * 2
            marker_x = center_x + marker_local_x * cos_rotation - marker_local_y * sin_rotation
            marker_y = center_y + marker_local_x * sin_rotation + marker_local_y * cos_rotation
            pygame.draw.circle(self.art, (177, 224, 255),
                               (round(marker_x), round(marker_y)), 1)

    def planet_center(self):
        x = 48 + math.sin(self.elapsed * 0.12) * 1.5
        y = 65 + math.sin(self.elapsed * 0.17) * 1.0
        return round(x), round(y)

    def draw_planet(self):
        formation = ease((self.elapsed - 0.8) / 5.4)
        ring_progress = ease((self.elapsed - 2.6) / 4.7)
        if formation <= 0 and ring_progress <= 0:
            return

        center = self.planet_center()
        rotation = self.elapsed * 0.32
        cos_rotation = math.cos(rotation)
        sin_rotation = math.sin(rotation)
        self.draw_ring_arc(ring_progress, upper=True)

        glow = pygame.Surface((ART_WIDTH, ART_HEIGHT), pygame.SRCALPHA)
        for radius, alpha in ((39, 12), (31, 18), (25, 28)):
            pygame.draw.circle(
                glow, (38, 118, 220, int(alpha * formation)), center, radius
            )
        self.art.blit(glow, (0, 0))

        radius = 22
        for y in range(center[1] - radius, center[1] + radius + 1):
            for x in range(center[0] - radius, center[0] + radius + 1):
                nx = (x - center[0]) / radius
                ny = (y - center[1]) / radius
                distance = math.sqrt(nx * nx + ny * ny)
                if distance > 1:
                    continue
                rotated_x = nx * cos_rotation - ny * sin_rotation
                rotated_y = nx * sin_rotation + ny * cos_rotation
                longitude = math.atan2(rotated_y, rotated_x)
                latitude = math.asin(clamp(ny, -1, 1))
                texture = (
                    (int((longitude + math.pi) * 83)
                     + int((latitude + math.pi / 2) * 107) * 13) % 23
                ) / 23 * 0.16
                if formation < distance + texture:
                    continue
                lighting = clamp(0.78 - nx * 0.3 - ny * 0.28)
                color = mix((15, 48, 102), PLANET_BLUE, lighting)
                bands = math.sin(latitude * 17 + math.sin(longitude * 3) * 0.8)
                continents = math.sin(longitude * 5 + math.sin(latitude * 6)) * math.cos(latitude * 8)
                if bands > 0.35:
                    color = mix(color, PLANET_LIGHT, 0.2)
                if continents > 0.55:
                    color = mix(color, (46, 148, 212), 0.38)
                self.art.set_at((x, y), color)

        if formation > 0.72:
            for dx, dy, crater_radius in ((-8, -5, 3), (5, -11, 4), (8, 8, 2), (-5, 13, 2)):
                x = round(center[0] + dx * cos_rotation - dy * sin_rotation)
                y = round(center[1] + dx * sin_rotation + dy * cos_rotation)
                if math.hypot(x - center[0], y - center[1]) < radius - 2:
                    pygame.draw.circle(self.art, (24, 75, 135),
                                       (x, y), crater_radius)
                    pygame.draw.circle(self.art, (112, 184, 237),
                                       (x - 1, y - 1), crater_radius, 1)

        self.draw_ring_arc(ring_progress, upper=False)

    def draw_hills(self):
        pygame.draw.polygon(
            self.art, (6, 25, 43),
            ((0, 165), (25, 145), (48, 160), (73, 142), (100, 162),
             (124, 149), (ART_WIDTH, 169), (ART_WIDTH, GROUND_Y), (0, GROUND_Y)),
        )
        pygame.draw.polygon(
            self.art, (8, 36, 57),
            ((0, 184), (35, 169), (62, 182), (94, 165), (122, 184),
             (153, 168), (ART_WIDTH, 188), (ART_WIDTH, GROUND_Y), (0, GROUND_Y)),
        )

    def draw_waterfall(self):
        formation = ease((self.elapsed - 6.0) / 7.0)
        if formation <= 0:
            return

        center_x = 153
        top = 72
        bottom = GROUND_Y
        visible_bottom = top + max(1, int((bottom - top) * formation))
        bank_left = [(108, 70), (119, 63), (135, 66), (143, 73),
                     (140, 80), (135, 91), (132, 119), (127, 154),
                     (119, 184), (109, 200)]
        bank_right = [(164, 73), (171, 66), (185, 63), (194, 70),
                      (190, 82), (184, 96), (181, 131), (184, 166),
                      (190, 195), (179, 202)]
        pygame.draw.polygon(self.art, (12, 49, 53), bank_left)
        pygame.draw.polygon(self.art, (11, 43, 53), bank_right)
        pygame.draw.line(self.art, (55, 128, 103), (111, 70), (136, 66), 2)
        pygame.draw.line(self.art, (55, 128, 103), (171, 66), (191, 70), 2)
        pygame.draw.line(self.art, (42, 111, 151),
                         (135, top - 1), (171, top - 1), 3)
        for ripple in range(5):
            x = 138 + ripple * 7
            pygame.draw.line(self.art, (82, 171, 207),
                             (x, top - 3 + ripple % 2), (x + 4, top - 3 + ripple % 2))

        edge_left = []
        edge_right = []
        for y in range(top, visible_bottom + 1):
            progress = (y - top) / max(1, bottom - top)
            center_sway = math.sin(self.elapsed * 0.8 + y * 0.055) * 1.7
            half_width = 10 + progress * 15
            left = center_x - half_width + center_sway + math.sin(y * 0.08) * 2.7
            right = center_x + half_width + center_sway + math.sin(y * 0.11 + 1) * 3.0
            edge_left.append((round(left), y))
            edge_right.append((round(right), y))

        curtain = edge_left + list(reversed(edge_right))
        pygame.draw.polygon(self.art, (21, 94, 143), curtain)
        pygame.draw.polygon(self.art, (38, 135, 184), curtain, 1)

        for stream in range(13):
            stream_x = center_x - 22 + stream * 3.6
            for y in range(top, visible_bottom, 2):
                flow = math.sin(self.elapsed * 5.2 - y * 0.19 + stream * 1.7)
                x = round(stream_x + flow * 2.0 + math.sin(y * 0.1 + stream) * 1.2)
                if (y + stream * 11 + int(self.elapsed * 15)) % 27 < 5:
                    continue
                color_index = 2 if flow > 0.25 else 1
                if stream in (1, 5, 9, 12) and flow > -0.35:
                    color_index = 3
                pygame.draw.line(self.art, WATER_BLUE[color_index],
                                 (x, y), (x, min(visible_bottom, y + 1)))

        for side in (-1, 1):
            for y in range(top, visible_bottom, 4):
                foam = (int(self.elapsed * 7 + y * 0.7) + (0 if side < 0 else 4)) % 9
                if foam < 3:
                    x = round(center_x + side * (10 + (y - top) / max(1, bottom - top) * 15))
                    pygame.draw.circle(self.art, (173, 225, 248), (x, y), 1)

        for x, y, color, size in self.waterfall_plants:
            if y <= visible_bottom and (x < 140 or x > 166):
                pygame.draw.circle(self.art, color, (round(x), round(y)), size)

        pygame.draw.line(self.art, (137, 211, 240),
                         (139, top + 1), (167, top + 1), 2)
        if formation > 0.82:
            pool_top = bottom - 2
            pygame.draw.ellipse(self.art, (7, 46, 70),
                                (116, pool_top - 2, 75, 27))
            pygame.draw.ellipse(self.art, (13, 89, 126),
                                (123, pool_top + 1, 61, 19))
            pygame.draw.arc(self.art, (131, 215, 241),
                            (132, pool_top - 1, 42, 12),
                            math.pi, math.tau, 2)
            for ripple in range(6):
                width = 10 + ripple * 7
                y = pool_top + 5 + ripple
                color = WATER_BLUE[(ripple + int(self.elapsed * 2)) % len(WATER_BLUE)]
                pygame.draw.arc(self.art, color,
                                (center_x - width, y, width * 2, 10),
                                math.pi, math.tau, 1)

            splash = int(self.elapsed * 11)
            for index in range(24):
                spread = ((index * 13 + splash) % 37) - 18
                height = (index * 7 + splash) % 9
                color = WATER_BLUE[(index + splash) % len(WATER_BLUE)]
                pygame.draw.circle(self.art, color,
                                   (center_x + spread, bottom + 2 + height), 1)

    def draw_ground(self):
        pygame.draw.rect(self.art, (5, 19, 29),
                         (0, GROUND_Y, ART_WIDTH, ART_HEIGHT - GROUND_Y))
        for x in range(ART_WIDTH):
            wave = 0.5 + 0.5 * math.sin(self.elapsed * 1.3 + x * 0.18)
            color = (8, int(31 + wave * 32), int(50 + wave * 48))
            pygame.draw.line(self.art, color, (x, GROUND_Y), (x, ART_HEIGHT - 1))

        for index in range(66):
            x = (index * 37 + 13) % ART_WIDTH
            y = GROUND_Y + 4 + (index * 17) % (ART_HEIGHT - GROUND_Y - 5)
            height = 2 + index % 5
            color = (13, 49 + index % 25, 69 + index % 40)
            pygame.draw.line(self.art, color, (x, y), (x - 1, y - height))

    def draw_falling_light(self):
        progress = clamp(self.elapsed / 3.3)
        if progress >= 1:
            return
        x = TREE_X + math.sin(progress * math.pi) * 7
        y = 11 + (GROUND_Y - 5 - 11) * ease(progress)
        glow = pygame.Surface((ART_WIDTH, ART_HEIGHT), pygame.SRCALPHA)
        strength = int(90 * (1 - progress * 0.3))
        pygame.draw.circle(glow, (85, 173, 255, strength // 4),
                           (round(x), round(y)), 12)
        pygame.draw.circle(glow, (183, 226, 255, strength // 2),
                           (round(x), round(y)), 5)
        self.art.blit(glow, (0, 0))
        pygame.draw.circle(self.art, (236, 248, 255), (round(x), round(y)), 2)

    def draw_branches(self):
        for x1, y1, x2, y2, level, depth in self.branches:
            branch_start = 4.0 + level * 0.48
            reveal = ease((self.elapsed - branch_start) / 1.25)
            if reveal <= 0:
                continue

            end_x = x1 + (x2 - x1) * reveal
            end_y = y1 + (y2 - y1) * reveal
            sway = math.sin(self.elapsed * 0.85 + level * 0.8) * (level / 8) * 0.8
            start = (round(x1), round(y1))
            end = (round(end_x + sway), round(end_y))
            color = mix((177, 197, 219), TREE_WHITE, clamp(0.55 + depth * 0.06))
            width = 2 if depth >= 7 else 1
            pygame.draw.line(self.art, color, start, end, width)

            if depth >= 3 and level % 2 == 0:
                mid_x = round((x1 + end_x) * 0.5 + sway * 0.5)
                mid_y = round((y1 + end_y) * 0.5)
                pygame.draw.circle(self.art, (231, 244, 255), (mid_x, mid_y), 1)

    def draw_leaves(self):
        for index, (x, y, level, color) in enumerate(self.leaves):
            if index in self.fallen_leaves:
                continue
            ready = 4.0 + level * 0.48 + 1.2
            if self.elapsed < ready:
                continue
            sway = math.sin(self.elapsed * 1.15 + index) * 0.55
            brightness = 0.66 + 0.22 * math.sin(self.elapsed + index)
            leaf_color = tuple(int(channel * brightness) for channel in color)
            pygame.draw.circle(self.art, leaf_color,
                               (round(x + sway), round(y)), 1)

    def draw_particles(self, dt):
        remaining = []
        for particle in self.particles:
            if not particle.update(dt):
                continue
            fade = clamp(min(particle.age / 0.5, (particle.life - particle.age) / 1.0))
            color = mix((4, 12, 24), particle.color, fade)
            x, y = round(particle.x), round(particle.y)
            if particle.kind == "wind":
                points = [
                    (round(x - 6 + step * 1.5),
                     round(y + math.sin(particle.age * 3 + step * 0.75) * 0.8))
                    for step in range(5)
                ]
                pygame.draw.lines(self.art, color, False, points, 1)
            elif particle.kind == "spark":
                pygame.draw.circle(self.art, color, (x, y), 1)
            elif particle.kind == "petal":
                angle = particle.rotation + particle.age * 1.1
                axis_x = math.cos(angle) * 4.2
                axis_y = math.sin(angle) * 4.2
                side_x = -math.sin(angle) * 1.9
                side_y = math.cos(angle) * 1.9
                points = (
                    (round(x - axis_x), round(y - axis_y)),
                    (round(x - axis_x * 0.25 + side_x), round(y - axis_y * 0.25 + side_y)),
                    (round(x + axis_x * 0.5 + side_x), round(y + axis_y * 0.5 + side_y)),
                    (round(x + axis_x), round(y + axis_y)),
                    (round(x + axis_x * 0.5 - side_x), round(y + axis_y * 0.5 - side_y)),
                    (round(x - axis_x * 0.25 - side_x), round(y - axis_y * 0.25 - side_y)),
                )
                pygame.draw.polygon(self.art, color, points)
                highlight = mix(color, (255, 255, 255), 0.45)
                pygame.draw.line(self.art, highlight,
                                 (round(x - axis_x * 0.45), round(y - axis_y * 0.45)),
                                 (round(x + axis_x * 0.45), round(y + axis_y * 0.45)))
            else:
                pygame.draw.circle(self.art, color, (x, y), particle.size)
            remaining.append(particle)
        self.particles = remaining

    def emit_sparks(self):
        while self.elapsed >= self.next_spark:
            for _ in range(self.rng.randint(2, 4)):
                self.particles.append(Particle(
                    self.rng,
                    self.rng.uniform(TREE_X - 4, TREE_X + 5),
                    GROUND_Y - 2,
                    "spark",
                ))
            self.next_spark += self.rng.uniform(0.08, 0.18)

    def emit_wind(self):
        while self.elapsed >= self.next_wind:
            self.particles.append(Particle(
                self.rng, self.rng.uniform(-8, -2),
                self.rng.uniform(80, 175), "wind",
            ))
            self.next_wind += self.rng.uniform(0.24, 0.5)

    def emit_leaves(self):
        while self.elapsed >= self.next_leaf:
            available = [
                i for i, leaf in enumerate(self.leaves)
                if i not in self.fallen_leaves
                and self.elapsed >= 4.0 + leaf[2] * 0.48 + 1.5
            ]
            if available:
                for index in self.rng.sample(available, min(len(available), self.rng.randint(1, 2))):
                    x, y, *_ = self.leaves[index]
                    self.particles.append(Particle(self.rng, x, y, "leaf"))
                    self.fallen_leaves.add(index)
            self.next_leaf += self.rng.uniform(0.2, 0.42)

    def emit_petals(self):
        while self.elapsed >= self.next_petal:
            grown = [
                leaf for leaf in self.leaves
                if self.elapsed >= 4.0 + leaf[2] * 0.48 + 1.5
            ]
            if grown:
                x, y, *_ = self.rng.choice(grown)
                self.particles.append(Particle(self.rng, x, y, "petal"))
            self.next_petal += self.rng.uniform(0.38, 0.78)

    def update(self, dt):
        self.elapsed += dt
        self.emit_sparks()
        self.emit_wind()
        self.emit_leaves()
        self.emit_petals()

    def draw(self, output, dt):
        self.draw_sky()
        self.draw_planet()
        self.draw_hills()
        self.draw_ground()
        self.draw_waterfall()
        self.draw_falling_light()
        self.draw_branches()
        self.draw_leaves()
        self.draw_particles(dt)
        pygame.transform.scale(self.art, output.get_size(), output)
        output.blit(self.dot_mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Paisagem ASCII - lua, arvore e cachoeira")
    clock = pygame.time.Clock()
    scene = PixelLandscape()
    paused = False
    running = True

    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_r:
                    scene = PixelLandscape()
                elif event.key == pygame.K_s:
                    pygame.image.save(screen, "arvore_petalas_ascii.png")

        if not paused:
            scene.update(dt)
        scene.draw(screen, 0 if paused else dt)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    sys.exit(main() or 0)
