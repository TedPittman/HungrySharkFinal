"""
The ocean map designed in Tiled map editor (maps/ocean.tmj)

To change the map, open maps/ocean.tmj in Tiled, edit, and save
Game reads these layers by name:

    rock    polygon outlines that become solid rock the shark can't swim through
    props   pictures from the Kenney tileset (seaweed, rocks): decoration only
    vents   rectangles that act as volcanic vents. Each one blows bubbles out of
            its bottom edge and pushes the shark upward while it's inside.

                push                pixels per second the shark is pushed up
                damage              health lost per second inside the vent
                bubbles_per_second  how thick the bubble column is
    spawns  spawn points, one named "shark_start"

"guides" layer only helps while editing
"""

import math

import arcade
from arcade.geometry import is_point_in_polygon
from arcade.shape_list import ShapeElementList, create_line_loop, create_triangles_filled_with_colors
# earcut splits any outline into triangles
# It comes with pyglet the library arcade is built on
# pyglet uses it to fill its own polygons
# arcade has a similar earclip function but it fills some concave shapes wrong
from pyglet.extlibs.earcut import earcut

from constants import (BUBBLE_OFF_KILL, MAP_FILE, ROCK_COLOR_DEEP, ROCK_COLOR_SHALLOW,
                       ROCK_EDGE_COLOR, SURFACE_Y, VENT_GLOW_COLOR)


def rock_color(y):
    # Rock gets darker the deeper it is: blend from the deep color at the sea floor
    # to the shallow color at the surface
    # lerp_3d blends red, green and blue together,
    # and clamp keeps the blend between 0 and 1 for rock that pokes above the water
    blend = arcade.math.clamp(y / SURFACE_Y, 0, 1)
    red, green, blue = arcade.math.lerp_3d(ROCK_COLOR_DEEP, ROCK_COLOR_SHALLOW, blend)
    return int(red), int(green), int(blue), 255


class Triangle:
    # One small triangle of a rock with its bounding box for quick collision checks
    def __init__(self, corners):
        self.corners = corners
        xs, ys = zip(*corners)
        self.bounds = arcade.LRBT(min(xs), max(xs), min(ys), max(ys))

    def contains(self, x, y):
        # True if the point (x, y) is inside this triangle
        # bounding box is checked first because it is cheaper than the
        # full point-in-triangle test and most points fail straight away
        return self.bounds.point_in_rect((x, y)) and is_point_in_polygon(x, y, self.corners)


class Rock:
    # One rock outline from the map
    def __init__(self, points):
        self.points = points
        # bounding box: the smallest rectangle around the rock, a cheap first test for collisions
        xs, ys = zip(*points)
        self.bounds = arcade.LRBT(min(xs), max(xs), min(ys), max(ys))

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
    # A volcanic vent: a rectangle on the map that blows bubbles and pushes the shark up
    def __init__(self, tiled_object):
        # the rectangle the vent covers, from its four corner points
        xs, ys = zip(*tiled_object.shape)
        self.area = arcade.LRBT(min(xs), max(xs), min(ys), max(ys))

        # custom properties set in Tiled, with defaults for any that are missing
        # Tiled may save them as whole numbers, so convert to floats
        properties = tiled_object.properties or {}
        self.push = float(properties.get("push", 300))
        self.damage = float(properties.get("damage", 0))
        self.bubble_rate = float(properties.get("bubbles_per_second", 15))

        # bubbles and the glow come out of the middle of the bottom edge
        self.mouth_x = self.area.center.x
        self.mouth_y = self.area.bottom
        self.bubble_timer = 0.0   # counts up in fractions of a bubble; a whole number means release that many


class Level:
    def __init__(self):
        # arcade reads the Tiled file and converts every position to game
        # coordinates (y grows upward), so no conversion is needed here
        tile_map = arcade.load_tilemap(MAP_FILE)
        objects = tile_map.object_lists   # shapes and points, by layer name

        self.rocks = [Rock(obj.shape) for obj in objects.get("rock", [])]
        self.vents = [Vent(obj) for obj in objects.get("vents", [])]
        # pictures placed on the props layer come in as ready-made sprites
        self.props = tile_map.sprite_lists.get("props", arcade.SpriteList())

        # named points from the spawns layer, e.g. {"shark_start": (4480, 1300)}
        self.spawns = {obj.name: obj.shape for obj in objects.get("spawns", [])}

        # the rock drawing never changes, so build it once here
        self.rock_shapes = self._build_rock_shapes()

    def spawn_point(self, name, default):
        # position of a named point in the spawns layer,
        # or default if the map doesn't have one with that name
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
            shapes.append(create_line_loop(rock.points, ROCK_EDGE_COLOR, 6))

        for rock in self.rocks:
            points = [corner for triangle in rock.triangles for corner in triangle.corners]
            # each corner gets its own color and then blend between them
            colors = [rock_color(y) for _, y in points]
            shapes.append(create_triangles_filled_with_colors(points, colors))
        return shapes

    # collisions

    def _rock_near(self, area):
        # The rock triangles and rock corners in or touching `area` (an LRBT rectangle)
        # Collision checks only look at these instead of every rock in the map
        triangles, corners = [], []
        for rock in self.rocks:
            if rock.bounds.overlaps(area):
                triangles += [triangle for triangle in rock.triangles if triangle.bounds.overlaps(area)]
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

    def keep_out_of_rock(self, sprite):
        """
        Undo whatever part of this frame's turn or move would put the sprite (shark or fish) into rock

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
        Returns True if rock blocked any part of the turn or move
        """
        old_x, old_y, old_heading, old_facing_left = sprite.previous
        new_x, new_y = sprite.center_x, sprite.center_y
        new_heading, new_facing_left = sprite.heading, sprite.facing_left
        move_x, move_y = new_x - old_x, new_y - old_y
        blocked = False

        # go back to where the sprite was keeping this frame's turn and test from there
        sprite.center_x, sprite.center_y = old_x, old_y
        outline = sprite.hit_box.get_adjusted_points()

        # Gather the rock near everything the sprite could touch this frame once, instead of
        # searching the whole map on every check below: a circle around the sprite big enough
        # for any turn (out to its furthest outline point) stretched to cover the move
        radius = max(math.dist(point, (old_x, old_y)) for point in outline)
        reach = arcade.LRBT(old_x - radius + min(move_x, 0), old_x + radius + max(move_x, 0),
                            old_y - radius + min(move_y, 0), old_y + radius + max(move_y, 0))
        near = self._rock_near(reach)

        # 1. if this frame's turn swung the sprite into rock undo the turn
        if self._overlaps(outline, *near):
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
            blocked = True

        # 2. try the full move, then only the sideways part, then only the up/down part
        for dx, dy in ((move_x, move_y), (move_x, 0), (0, move_y)):
            if not self._overlaps(outline, *near, dx, dy):
                sprite.center_x, sprite.center_y = old_x + dx, old_y + dy
                # only the full move counts as not blocked
                return blocked or (dx, dy) != (move_x, move_y)
        # nothing was clear: the sprite stays where it was last frame (it was put back there above)
        return True

    # vents

    def update(self, delta_time, shark, bubbles, view):
        # blow bubbles out of the vents and push the shark if it's inside one

        # BubbleField deletes bubbles more than BUBBLE_OFF_KILL pixels off screen, so only
        # release them from vents whose mouth is inside the screen grown by that much
        left, right, bottom, top = view
        near_screen = arcade.LRBT(left - BUBBLE_OFF_KILL, right + BUBBLE_OFF_KILL,
                                  bottom - BUBBLE_OFF_KILL, top + BUBBLE_OFF_KILL)

        for vent in self.vents:
            # add this frame's share of bubbles, then release the whole ones
            vent.bubble_timer += vent.bubble_rate * delta_time
            count = int(vent.bubble_timer)
            vent.bubble_timer -= count
            if count and near_screen.point_in_rect((vent.mouth_x, vent.mouth_y)):
                bubbles.emit(vent.mouth_x, vent.mouth_y + 12, count, vent.area.width / 3)

            # the hot water pushes the shark up and burns it a little
            if vent.area.point_in_rect(shark.position):
                shark.center_y += vent.push * delta_time
                # no burn damage in debug mode
                if vent.damage and not arcade.get_window().debugging:
                    shark.update_health(-vent.damage * delta_time)

    # drawing

    def draw_rock(self):
        self.rock_shapes.draw()

    def draw_props(self):
        self.props.draw()

    def draw_vents(self):
        # orange oval at each vent mouth
        # as wide as the vent and half as tall
        for vent in self.vents:
            arcade.draw_ellipse_filled(vent.mouth_x, vent.mouth_y, vent.area.width, vent.area.width / 2,
                                       VENT_GLOW_COLOR)
