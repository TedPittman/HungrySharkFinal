"""
The ocean map designed in Tiled map editor (maps/ocean.tmj)

To change the map, open maps/ocean.tmj in Tiled, edit, and save
Game reads these layers by name:

    rock    polygon outlines that become solid rock the shark can't swim through
    custom property:
                material   "sand" or "wood" to color it like sand or wood instead of rock

    sand    rectangles that get filled with sand tiles: the sea floor
            Snap them to the 128 pixel grid. A gap between two is a hole in the sea floor
    props   pictures from the props tileset (seaweed, coral, rocks): decoration only
    vents   rectangles that act as volcanic vents. Each one blows bubbles out of
            its bottom edge and pushes the shark upward while it's inside.

                push                pixels per second the shark is pushed up
                damage              health lost per second inside the vent
                bubbles_per_second  how thick the bubble column is
    spawns  spawn points, one named "shark_start"
    fish_schools  rectangles where schools of fish appear (see fish_spawning.py)
    anglerfish    rectangles in the deep trench where anglerfish appear (see fish_spawning.py)
    mines   points where mines sit. A mine blows up when a shark touches it (see static_objects.py)
    patrol  polygons: each is a loop the enemy shark swims around, and its corners are where
            the enemy shark can spawn (see enemies.py)
    shark_keep_out  polygons that are invisible walls only the enemy shark bumps into and
            can't see through, drawn across the entrances of places it stays out of
    sky     one rectangle named "sky": its bottom edge is the water's surface (where the
            waves roll) and its top is the top of the world (see size_from_map below)
    clouds  cloud pictures from the "sky" tileset. They drift right and come back around.
            Custom property:

                speed   drifting speed in pixels per second

    seagulls  seagull pictures from the "sky" tileset (flown by seagulls.py). Custom properties:

                speed      flying speed in pixels per second
                distance   how far it flies to either side of where it's placed

"guides" layer only helps while editing
"""

import json
import math
import random

import arcade
from arcade.geometry import is_point_in_polygon
from arcade.shape_list import (ShapeElementList, create_line_loop, create_line_strip,
                               create_rectangle_filled_with_colors,
                               create_triangles_filled_with_colors,
                               create_triangles_strip_filled_with_colors)
# earcut splits any outline into triangles
# It comes with pyglet the library arcade is built on
# pyglet uses it to fill its own polygons
# arcade has a similar earclip function, but it fills some concave shapes wrong
from pyglet.extlibs.earcut import earcut
from static_objects import Mine
from constants import (BACKGROUND_COLOR, BUBBLE_MIN_RISE, DEEP_WATER_COLOR, DEEP_WATER_HEIGHT,
                       FOAM_COLOR, IMAGES, MAP_FILE, MATERIAL_COLORS, MINE_DAMAGE, SCREEN_WIDTH,
                       SHALLOW_WATER_COLOR, SKY_HORIZON, SKY_TOP, SUNLIGHT_COLOR, SUNLIGHT_LEAN,
                       SUNLIGHT_LENGTH, SUNLIGHT_PARALLAX, SUNLIGHT_SPACING, SUNLIGHT_WIDTH,
                       TILE_SIZE, VENT_GLOW_COLOR, WAVE_LENGTH, WAVE_SPEED)


def size_from_map():
    """
    width of the world, the water line and the top of the world, read from the map:
        width        the map's width in Tiled (Map > Resize Map changes it)
        water line   the bottom edge of the "sky" rectangle on the "sky" layer
        top          the top edge of that rectangle
    so dragging that rectangle's bottom edge in Tiled moves the water line everywhere in the game
    (read straight from the map file, because the shark, fish and bubbles need these numbers
    as soon as the game starts, before a Level loads the map)
    """
    tiled = json.loads(MAP_FILE.read_text(encoding="utf-8"))   # Tiled saves maps as UTF-8
    map_width = tiled["width"] * tiled["tilewidth"]
    map_height = tiled["height"] * tiled["tileheight"]
    for layer in tiled["layers"]:
        if layer["name"] == "sky":
            for shape in layer.get("objects", []):
                if shape["name"] == "sky":
                    # Tiled measures y down from the top of the map, the game measures it up from
                    # the bottom
                    return (map_width, map_height - (shape["y"] + shape["height"]),
                            map_height - shape["y"])
    raise ValueError(f'{MAP_FILE.name} needs a rectangle named "sky" on a layer named "sky" '
                     '(it sets the water line)')


# width of the world, height of the water's surface (the shark can only get above it by
# jumping) and the top of the world (15360, 3880 and 4480 in ocean.tmj)
# Other files import these from here
WORLD_WIDTH, SURFACE_Y, WORLD_HEIGHT = size_from_map()

# the waves reach this far above the water line at most (two sine waves of 6 and 3 pixels,
# rising and falling WAVE_BOB more), and the sky's fade starts just above them
WAVE_BOB = 3
SKY_BOTTOM = SURFACE_Y + 6 + 3 + WAVE_BOB


def bounding_box(points):
    """
    The smallest rectangle around the points
    For a rectangle drawn in Tiled, the area it covers (from its four corner points)
    """
    xs, ys = zip(*points)
    return arcade.LRBT(min(xs), max(xs), min(ys), max(ys))


def rock_color(y, material):
    """
    Rock/sand/wood gets darker the deeper it is: blend from its deep color at the
    bottom of the world to its shallow color at the surface
    """
    deep, shallow, _ = MATERIAL_COLORS[material]
    # lerp_3d blends red, green and blue together,
    # and clamp keeps the blend between 0 and 1 for rock that pokes above the water
    blend = arcade.math.clamp(y / SURFACE_Y, 0, 1)
    red, green, blue = arcade.math.lerp_3d(deep, shallow, blend)
    return int(red), int(green), int(blue), 255


def crosses_outline(start, end, outline):
    """True if the line from start to end crosses any edge of the outline (a list of corners)"""
    def side(a, b, c):
        # which side of the line a->b the point c is on: positive left, negative right
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i, corner in enumerate(outline):
        next_corner = outline[(i + 1) % len(outline)]
        # the two lines cross when each one's ends are on opposite sides of the other
        if (side(start, end, corner) * side(start, end, next_corner) < 0
                and side(corner, next_corner, start) * side(corner, next_corner, end) < 0):
            return True
    return False


class Triangle:
    """One small triangle of a rock with its bounding box for quick collision checks"""
    def __init__(self, corners):
        self.corners = corners
        self.bounds = bounding_box(corners)

    def contains(self, x, y):
        """True if the point (x, y) is inside this triangle"""
        # bounding box is checked first because it is cheaper than the
        # full point-in-triangle test and most points fail straight away
        if not self.bounds.point_in_rect((x, y)):
            return False
        # inside means on the same side of all three edges
        # for each edge, the cross product of the edge with the line from the edge's start to
        # the point is positive when the point is on its left and negative on its right
        # this runs thousands of times a frame and is quicker than a general polygon test
        # like the old point_in_rect or is_point_in_polygon, which checks every edge of the polygon
        (x1, y1), (x2, y2), (x3, y3) = self.corners
        side1 = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        side2 = (x3 - x2) * (y - y2) - (y3 - y2) * (x - x2)
        side3 = (x1 - x3) * (y - y3) - (y1 - y3) * (x - x3)
        all_left = side1 >= 0 and side2 >= 0 and side3 >= 0
        all_right = side1 <= 0 and side2 <= 0 and side3 <= 0
        return all_left or all_right


class Rock:
    """One rock outline from the map"""
    def __init__(self, points, material="rock"):
        self.points = points
        # what it looks like: "rock", "sand" or "wood"
        self.material = material
        # bounding box: the smallest rectangle around the rock, a cheap first test for collisions
        self.bounds = bounding_box(points)

        # Split the outline into triangles once
        # graphics can only fill triangles,
        # and collision checks are faster for a few small triangles near shark
        # than against the whole outline
        # earcut takes the points as one flat list [x0, y0, x1, y1, ...] and returns
        # point numbers where every 3 in a row make one triangle
        flat = [coordinate for point in points for coordinate in point]
        corners = [points[i] for i in earcut(flat)]
        self.triangles = [Triangle(corners[i:i + 3]) for i in range(0, len(corners), 3)]


class Vent:
    """A volcanic vent: a rectangle on the map that blows bubbles and pushes the shark up"""
    def __init__(self, tiled_object):
        # the rectangle the vent covers
        self.area = bounding_box(tiled_object.shape)

        # custom properties set in Tiled, with defaults for any that are missing
        # Tiled may save them as whole numbers, so convert to floats
        properties = tiled_object.properties or {}
        self.push = float(properties.get("push", 300))
        self.damage = float(properties.get("damage", 0))
        self.bubble_rate = float(properties.get("bubbles_per_second", 15))

        # bubbles and the glow come out of the middle of the bottom edge
        self.mouth_x = self.area.center.x
        self.mouth_y = self.area.bottom
        # and the bubbles pop at the top edge (never above the water)
        self.bubble_top = min(self.area.top, SURFACE_Y)
        # counts up in fractions of a bubble; a whole number means release that many
        self.bubble_timer = 0.0


class Level:
    """
    Everything from the Tiled map: rock, sand, props, vents, sky, clouds, waves and spawn points
    """
    def __init__(self):
        # arcade reads the Tiled file and converts every position to game
        # coordinates (y grows upward), so no conversion is needed here
        tile_map = arcade.load_tilemap(MAP_FILE)
        objects = tile_map.object_lists   # shapes and points, by layer name

        # each rock outline, with the material it's drawn as (rock unless Tiled says otherwise)
        self.rocks = [Rock(obj.shape, (obj.properties or {}).get("material", "rock"))
                      for obj in objects.get("rock", [])]
        self.vents = [Vent(obj) for obj in objects.get("vents", [])]
        # the sea floor: sand tiles filling the rectangles on the sand layer
        self.sand = self._build_sand(objects.get("sand", []))
        # pictures placed on the props layer come in as ready-made sprites
        self.props = tile_map.sprite_lists.get("props", arcade.SpriteList())

        # a mine at each point on the mines layer, and the bursts of sparks of ones that went off
        self.mines = arcade.SpriteList()
        for obj in objects.get("mines", []):
            self.mines.append(Mine(*obj.shape))
        self.explosions = []

        # named points from the spawns layer, e.g. {"shark_start": (4480, 1300)}
        self.spawns = {obj.name: obj.shape for obj in objects.get("spawns", [])}

        # enemy shark patrol routes: each polygon on the patrol layer is a loop one shark
        # swims around, and its corners are where that shark can spawn
        self.patrol_routes = [list(obj.shape) for obj in objects.get("patrol", [])]
        # invisible walls only enemy sharks bump into and can't see through, drawn across the
        # entrances of places they stay out of
        self.shark_barriers = [Rock(obj.shape) for obj in objects.get("shark_keep_out", [])]

        # rectangles a school of fish can spawn inside
        self.school_boxes = [bounding_box(obj.shape) for obj in objects.get("fish_schools", [])]
        # rectangles an anglerfish can spawn inside
        self.anglerfish_boxes = [bounding_box(obj.shape) for obj in objects.get("anglerfish", [])]

        # clouds and seagulls are pictures placed in the map, which also come in as sprites
        # (the seagull sprites are where each seagull starts, see seagulls.py)
        self.clouds = tile_map.sprite_lists.get("clouds", arcade.SpriteList())
        self.seagulls = tile_map.sprite_lists.get("seagulls", arcade.SpriteList())

        # the rock, sky and wave drawings never change shape, so build them once here
        # (the waves just slide along, see update)
        self.rock_shapes = self._build_rock_shapes()
        self.water = self._build_water()
        self.sunlight = self._build_sunlight()
        self.sky = self._build_sky()
        self.waves = self._build_waves()
        self.time = 0.0   # seconds since the level started, for rolling the waves

    def spawn_point(self, name, default):
        """
        Position of a named point in the spawns layer,
        or default if the map doesn't have one with that name
        """
        return self.spawns.get(name, default)

    # building the drawings

    def _build_rock_shapes(self):
        # fill every rock outline and give it an edge
        # A ShapeElementList keeps all of it together so it can be drawn in one call
        shapes = ShapeElementList()

        # Outlines go in first and fills second
        # so where rocks overlap (like a stalactite) the fill hides the outline inside
        # and only the outer edge of the combined rock shows
        for rock in self.rocks:
            edge_color = MATERIAL_COLORS[rock.material][2]
            shapes.append(create_line_loop(rock.points, edge_color, 6))

        for rock in self.rocks:
            points = [corner for triangle in rock.triangles for corner in triangle.corners]
            # each corner gets its own color and then blend between them
            colors = [rock_color(y, rock.material) for _, y in points]
            shapes.append(create_triangles_filled_with_colors(points, colors))
        return shapes

    @staticmethod
    def _build_sand(rectangles):
        """
        Fill each rectangle from the sand layer with sand tiles: ones with a wavy top edge
        along its top row and plain sand below them
        """
        # load each tile picture once
        # every sprite below shares these two textures
        top_tile = arcade.load_texture(IMAGES / "terrain_sand_top_a.png")
        fill_tile = arcade.load_texture(IMAGES / "terrain_sand_a.png")

        # SpriteList draws all of its sprites in one batch
        sand = arcade.SpriteList()
        for rectangle in rectangles:
            area = bounding_box(rectangle.shape)
            # step across the rectangle one tile at a time, then up it one tile at a time
            for left in range(round(area.left), round(area.right), TILE_SIZE):
                for bottom in range(round(area.bottom), round(area.top), TILE_SIZE):
                    # only the top row gets the wavy edge
                    on_top = bottom + TILE_SIZE >= area.top
                    # Sprites are positioned by their center so add half a tile
                    sand.append(arcade.Sprite(top_tile if on_top else fill_tile,
                                              center_x=left + TILE_SIZE / 2,
                                              center_y=bottom + TILE_SIZE / 2))
        return sand

    # both water and sunlight give each corner of a shape its own color and the colors
    # blend in between like the gradients example
    # https://api.arcade.academy/en/3.3.1/example_code/gradients.html
    @staticmethod
    def _build_water():
        # the water gets darker the deeper it is: one rectangle across the world from each of
        # these heights to the next fading between their colors
        # (up to SKY_BOTTOM so water fills the wave crests)
        stops = [(0, DEEP_WATER_COLOR), (DEEP_WATER_HEIGHT, BACKGROUND_COLOR),
                 (SKY_BOTTOM, SHALLOW_WATER_COLOR)]
        shapes = ShapeElementList()
        for (bottom, bottom_color), (top, top_color) in zip(stops, stops[1:]):
            # corners order: bottom-left, bottom-right, top-right, top-left
            corners = [(0, bottom), (WORLD_WIDTH, bottom), (WORLD_WIDTH, top), (0, top)]
            colors = [bottom_color + (255,)] * 2 + [top_color + (255,)] * 2
            shapes.append(create_rectangle_filled_with_colors(corners, colors))
        return shapes

    @staticmethod
    def _build_sunlight():
        # slanted beams of sunlight hanging down from the surface as one layer that
        # draw_water slides along
        # From a screen left of the world to its right edge the layer
        # slides slower than the camera
        shapes = ShapeElementList()
        lit, clear = SUNLIGHT_COLOR, SUNLIGHT_COLOR[:3] + (0,)
        top, bottom, lean = SURFACE_Y, SURFACE_Y - SUNLIGHT_LENGTH, SUNLIGHT_LEAN
        for x in range(-SCREEN_WIDTH, WORLD_WIDTH, SUNLIGHT_SPACING):
            half = random.uniform(*SUNLIGHT_WIDTH) / 2
            # a strip of triangles between the top and bottom edges left to right
            # Only the middle of the top is lit, so the beam fades out to its sides and bottom
            strip = [(x - half, top), (x - half + lean, bottom), (x, top), (x + lean, bottom),
                     (x + half, top), (x + half + lean, bottom)]
            colors = [clear, clear, lit, clear, clear, clear]
            shapes.append(create_triangles_strip_filled_with_colors(strip, colors))
        return shapes

    @staticmethod
    def _build_sky():
        # one rectangle from just above the waves to the top of the world
        # fading from pale to deeper blue:
        # each corner gets its own color and they blend
        # corners order: bottom-left, bottom-right, top-right, top-left
        shapes = ShapeElementList()
        corners = [(0, SKY_BOTTOM), (WORLD_WIDTH, SKY_BOTTOM),
                   (WORLD_WIDTH, WORLD_HEIGHT), (0, WORLD_HEIGHT)]
        colors = [SKY_HORIZON + (255,)] * 2 + [SKY_TOP + (255,)] * 2
        shapes.append(create_rectangle_filled_with_colors(corners, colors))
        return shapes

    # takes inspiration from https://jysandy.github.io/posts/gradient-water-rendering/
    @staticmethod
    def _build_waves():
        # waters surface: a wave line with white foam along it and sky color filled in above it
        # so the sky's straight bottom edge looks wavy, plus a fainter foam line a little lower
        # behind it
        # Returns [(shapes, speed)]: each slides sideways at its speed (update())
        def wave_line(phase, drop):
            # two sine waves, one twice as fast, make it less regular
            # It repeats every WAVE_LENGTH, so sliding it along by a whole WAVE_LENGTH
            # looks exactly the same
            # built one wave longer than the world at each end
            # so there's never a gap while it slides
            return [(x, SURFACE_Y - drop + 6 * math.sin(math.tau * x / WAVE_LENGTH + phase)
                     + 3 * math.sin(2 * math.tau * x / WAVE_LENGTH + 1 + phase))
                    for x in range(-WAVE_LENGTH, WORLD_WIDTH + WAVE_LENGTH + 1, 8)]

        back = ShapeElementList()
        back.append(create_line_strip(wave_line(phase=2.0, drop=9), FOAM_COLOR + (120,), 2))

        front = ShapeElementList()
        line = wave_line(phase=0.0, drop=0)
        # the sky color above the wave: a strip of triangles zig-zagging between each point on the
        # wave and the point above it (reaching WAVE_BOB past the sky so it still overlaps when it
        # bobs down)
        strip = [corner for x, y in line for corner in ((x, y), (x, SKY_BOTTOM + WAVE_BOB))]
        sky_colors = [SKY_HORIZON + (255,)] * len(strip)
        front.append(create_triangles_strip_filled_with_colors(strip, sky_colors))
        front.append(create_line_strip(line, FOAM_COLOR, 3))
        # the back line rolls left, the front one right
        return [(back, -WAVE_SPEED * 0.6), (front, WAVE_SPEED)]

    # collisions

    def _rock_near(self, area, shark_barriers=False):
        # The rock triangles and rock corners in or touching `area` (an LRBT rectangle)
        # Collision checks only look at these instead of every rock in the map
        # shark_barriers=True counts the shark_keep_out barriers as rock too
        triangles, corners = [], []
        rocks = self.rocks + self.shark_barriers if shark_barriers else self.rocks
        for rock in rocks:
            if rock.bounds.overlaps(area):
                triangles += [triangle for triangle in rock.triangles
                              if triangle.bounds.overlaps(area)]
                corners += [point for point in rock.points if area.point_in_rect(point)]
        return triangles, corners

    @staticmethod
    def _overlaps(outline, triangles, corners, shift_x=0.0, shift_y=0.0):
        # True if the outline, moved by (shift_x, shift_y), overlaps any of these rock pieces
        # 1. a point of the outline is inside rock like the nose pushed into a wall
        for x, y in outline:
            if any(triangle.contains(x + shift_x, y + shift_y) for triangle in triangles):
                return True
        # 2. a rock corner is inside the outline like a stalactite tip poking into the shark's back
        #    Moving the corner the opposite way is the same as moving the outline and cheaper
        return any(is_point_in_polygon(x - shift_x, y - shift_y, outline) for x, y in corners)

    def is_rock(self, x, y):
        """True if the point (x, y) is inside rock"""
        return any(triangle.contains(x, y)
                   for rock in self.rocks if rock.bounds.point_in_rect((x, y))
                   for triangle in rock.triangles)

    def clear_line(self, start, end, step, shark_barriers=False):
        """
        True if no rock lies on the straight line from start to end (both (x, y))
        Checks a point every `step` pixels along it, so rock thinner than that can slip through
        shark_barriers=True also counts the shark_keep_out barriers, which are checked
        edge by edge since they're usually thinner than `step`
        """
        if shark_barriers and any(crosses_outline(start, end, barrier.points)
                                  for barrier in self.shark_barriers):
            return False
        steps = max(1, int(math.dist(start, end) / step))
        (x1, y1), (x2, y2) = start, end
        return not any(self.is_rock(x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
                       for i in range(1, steps))

    def clear_path(self, start, end, half_width, step, shark_barriers=False):
        """
        True if something half_width either side of center could go straight from start to
        end without touching rock: the center line and the two lines along its edges are clear
        """
        if not self.clear_line(start, end, step, shark_barriers):
            return False   # the center line is the cheapest test and fails most often
        length = math.dist(start, end) or 1.0
        # a sideways step of half_width, at right angles to the line
        side_x = -(end[1] - start[1]) / length * half_width
        side_y = (end[0] - start[0]) / length * half_width
        return all(self.clear_line((start[0] + sign * side_x, start[1] + sign * side_y),
                                   (end[0] + sign * side_x, end[1] + sign * side_y),
                                   step, shark_barriers)
                   for sign in (1, -1))

    def keep_out_of_rock(self, sprite, shark_barriers=False):
        """
        Undo whatever part of this frame's turn or move would put the sprite
        into rock

        uses the sprite's hit box an outline traced around its picture
        so no part of it can go inside rock
            1. If this frame's turn would swing the sprite into rock the turn is undone
            2. The move is tried in full, then only its sideways part, then only its
               up/down part, and the first one that's clear of rock is kept
               keeping just one direction lets it slide along edges instead
               of stopping
               If none are clear the sprite stays where it was

        The sprite needs: previous (x, y, heading, facing_left) saved at the start of its
        update, heading, facing_left and face_heading()
        Returns True if rock got in the way of any of the turn or move
        (the shark uses that to notice when it's stuck, fish use it to pick a new path)
        shark_barriers=True treats the shark_keep_out barriers as rock too (enemy sharks)
        """
        old_x, old_y, old_heading, old_facing_left = sprite.previous
        new_x, new_y = sprite.center_x, sprite.center_y
        new_heading, new_facing_left = sprite.heading, sprite.facing_left
        move_x, move_y = new_x - old_x, new_y - old_y

        # go back to where the sprite was keeping this frame's turn and test from there
        sprite.center_x, sprite.center_y = old_x, old_y
        outline = sprite.hit_box.get_adjusted_points()

        # Gather the rock near everything the sprite could touch this frame once, instead of
        # searching the whole map on every check below: a circle around the sprite big enough
        # for any turn (out to its furthest outline point) stretched to cover the move
        radius = max(math.dist(point, (old_x, old_y)) for point in outline)
        reach = arcade.LRBT(old_x - radius + min(move_x, 0), old_x + radius + max(move_x, 0),
                            old_y - radius + min(move_y, 0), old_y + radius + max(move_y, 0))
        near = self._rock_near(reach, shark_barriers)

        # 1. if this frame's turn swung the sprite into rock undo the turn
        turn_blocked = self._overlaps(outline, *near)
        if turn_blocked:
            sprite.heading, sprite.facing_left = old_heading, old_facing_left
            sprite.face_heading()   # turn the picture, and its hit box, back to last frame's
            outline = sprite.hit_box.get_adjusted_points()
            if self._overlaps(outline, *near):
                # It was already inside rock last frame (e.g. shark_start was
                # set inside a rock in Tiled, or a fish spawned in one)
                # Don't block anything so it can swim back out
                sprite.heading, sprite.facing_left = new_heading, new_facing_left
                sprite.face_heading()
                sprite.center_x, sprite.center_y = new_x, new_y
                return False

        # 2. try the full move, then only the sideways part, then only the up/down part
        for dx, dy in ((move_x, move_y), (move_x, 0), (0, move_y)):
            if not self._overlaps(outline, *near, dx, dy):
                sprite.center_x, sprite.center_y = old_x + dx, old_y + dy
                # only the full move counts as not blocked (and only if the turn wasn't undone)
                return turn_blocked or (dx, dy) != (move_x, move_y)
        # nothing was clear: the sprite stays where it was last frame (it was put back there above)
        return True

    # moving parts

    def update(self, delta_time, shark, bubbles):
        """
        Set off any mine the shark touched, roll the waves, drift the clouds, blow bubbles out
        of the vents and push the shark if it's inside one
        """
        # every mine the shark touches goes off and hurts it
        for mine in arcade.check_for_collision_with_list(shark, self.mines):
            shark.update_health(-MINE_DAMAGE)
            self.explosions.append(mine.explode())
        for explosion in self.explosions:
            explosion.update(delta_time)
        self.explosions = [explosion for explosion in self.explosions
                           if not explosion.can_reap()]
        self.time += delta_time
        self._roll_waves()
        self._drift_clouds(delta_time)
        self._run_vents(delta_time, shark, bubbles)

    def fill_vents(self, bubbles):
        """Fill each vent's column of bubbles at the start, so it doesn't have to rise first"""
        for vent in self.vents:
            # about as many as are out at once later (a few more, since most rise faster than the
            # slowest): the vent's bubbles per second times the seconds the slowest take to rise
            count = int(vent.bubble_rate * (vent.bubble_top - vent.mouth_y) / BUBBLE_MIN_RISE)
            for _ in range(count):
                bubbles.emit(vent.mouth_x, random.uniform(vent.mouth_y, vent.bubble_top), 1,
                             vent.area.width / 3, vent.bubble_top)

    def hit_mine(self, sprite):
        """
        True if the sprite (the enemy shark) swam into a mine. That mine goes off and is gone
        from the map; the game decides what happens to the enemy
        """
        touching = arcade.check_for_collision_with_list(sprite, self.mines)
        if touching:
            self.explosions.append(touching[0].explode())
        return bool(touching)

    def _roll_waves(self):
        # every wave slides along by its speed and the whole surface rises and falls a little
        # sliding by a whole WAVE_LENGTH looks the same as not sliding, so % WAVE_LENGTH keeps it in
        # place
        bob = math.sin(self.time * 1.1) * WAVE_BOB
        for shapes, speed in self.waves:
            shapes.position = ((self.time * speed) % WAVE_LENGTH, bob)

    def _drift_clouds(self, delta_time):
        # clouds drift right at the speed set on each in Tiled, and come back around from the left
        for cloud in self.clouds:
            cloud.center_x += cloud.properties.get("speed", 12) * delta_time
            if cloud.left > WORLD_WIDTH:
                cloud.right = 0

    def _run_vents(self, delta_time, shark, bubbles):
        for vent in self.vents:
            # add this frame's share of bubbles, then release the whole ones
            # Every vent always blows them, even off screen, so its column of bubbles is always
            # all there up to the top of the vent
            vent.bubble_timer += vent.bubble_rate * delta_time
            count = int(vent.bubble_timer)
            vent.bubble_timer -= count
            bubbles.emit(vent.mouth_x, vent.mouth_y + 12, count, vent.area.width / 3,
                         vent.bubble_top)

            # the hot water pushes the shark up and burns it a little
            if vent.area.point_in_rect(shark.position):
                shark.center_y += vent.push * delta_time
                # no burn damage in debug mode
                if vent.damage and not arcade.get_window().debugging:
                    shark.update_health(-vent.damage * delta_time)

    # drawing

    def draw_water(self, camera_x):
        """water and the sunlight in it: behind everything, camera_x is screen's middle"""
        self.water.draw()
        # Layers that move slower look further away, like the parallax example
        # https://api.arcade.academy/en/stable/example_code/background_parallax.html
        # Sliding the sunlight along with part of the camera's move makes it cross the screen at
        # SUNLIGHT_PARALLAX times the speed of the water
        self.sunlight.position = (camera_x * (1 - SUNLIGHT_PARALLAX), 0)
        self.sunlight.draw()

    def draw_sky(self):
        """The sky and its clouds, above the water"""
        self.sky.draw()
        self.clouds.draw()

    def draw_waves(self):
        """The waves along the water line, in front of the sky's bottom edge"""
        for shapes, _ in self.waves:
            shapes.draw()

    def draw_rock(self):
        """The caves and rocks"""
        self.rock_shapes.draw()

    def draw_sand(self):
        """The sand tiles of the sea floor, covering the bottom edges of the rock"""
        self.sand.draw()

    def draw_props(self):
        """The seaweed and rocks placed on the props layer"""
        self.props.draw()

    def draw_mines(self):
        """The mines and any mine explosions still going"""
        self.mines.draw()
        for explosion in self.explosions:
            explosion.draw()

    def draw_vents(self):
        """An orange oval at each vent mouth, as wide as the vent and half as tall"""
        for vent in self.vents:
            arcade.draw_ellipse_filled(vent.mouth_x, vent.mouth_y, vent.area.width,
                                       vent.area.width / 2, VENT_GLOW_COLOR)
