"""
Spawns fish at random points inside the "fish_spawn" polygon on the map's spawns layer
"""

import math
import random

import arcade
from arcade.geometry import is_point_in_polygon

from fish import Fish

FISH_COUNT = 60    # how many fish start in the ocean (and are kept there)


def random_point_in_polygon(polygon):
    """A random (x, y) inside the polygon"""
    # pick random points in the entire map around the polygon until one lands inside it
    xs, ys = zip(*polygon)
    while True:
        x = random.uniform(min(xs), max(xs))
        y = random.uniform(min(ys), max(ys))
        if is_point_in_polygon(x, y, polygon):
            return x, y


def new_fish(level, shark):
    """
    One fish at a random point inside the fish_spawn area that isn't rock,
    more than 750 pixels from the shark
    """
    # the polygon's corners in game coordinates
    area = level.spawn_point("fish_spawn", None)

    # keep picking random points until one is in open water
    # and far enough from the shark
    random_point = random_point_in_polygon(area)
    while level.is_rock(*random_point) or math.dist(random_point, shark.position) <= 750:
        random_point = random_point_in_polygon(area)

    return Fish(*random_point)


def spawn_fish(level, shark, count=FISH_COUNT):
    """A SpriteList of count fish at random points inside fish_spawn area"""
    fish_list = arcade.SpriteList()
    for _ in range(count):
        fish_list.append(new_fish(level, shark))
    return fish_list
