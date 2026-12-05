"""
Spawns schools of fish inside the rectangles on the map's "fish_schools" layer

The game starts with one school in every box. Whenever the shark has eaten enough
that fewer than RESPAWN_BELOW fish are left, a new school appears in a random box
"""

import math
import random

import arcade

from fish import Fish

SCHOOL_SIZE = 5             # fish in each school
RESPAWN_BELOW = 46          # spawn a new school when fewer fish than this are left
SHARK_SAFE_DISTANCE = 750   # new schools only spawn in boxes at least this far from the shark


def school_in_box(box):
    """SCHOOL_SIZE fish at random points inside the """
    return [Fish(random.uniform(box.left, box.right), random.uniform(box.bottom, box.top))
            for _ in range(SCHOOL_SIZE)]


def spawn_school(level, shark):
    """
    A school of fish in a random fish_schools box away from the shark
    (any box if the shark is near all of them)
    """
    far_boxes = [box for box in level.school_boxes
                 if math.dist(box.center, shark.position) > SHARK_SAFE_DISTANCE]
    boxes = far_boxes or level.school_boxes
    if not boxes:
        return []
    return school_in_box(random.choice(boxes))


def spawn_fish(level, _shark=None):
    """A SpriteList with one school of fish in every fish_schools box"""
    fish_list = arcade.SpriteList()
    for box in level.school_boxes:
        fish_list.extend(school_in_box(box))
    return fish_list
