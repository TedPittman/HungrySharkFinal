"""
Spawns schools of fish inside the rectangles on the map's "fish_schools" layer,
and anglerfish inside the rectangles on the "anglerfish" layer (down in the deep trench)

The game starts with one school in every box. Whenever the shark has eaten a whole school's
worth of fish, a new school appears in a random box, so there are always about as many as at
the start. There are always ANGLERFISH_COUNT anglerfish: an eaten one is replaced once
there's a box away from the shark to put the new one in
"""

import math
import random

import arcade

from anglerfish import Anglerfish
from constants import ANGLERFISH_COUNT
from fish import Fish

SCHOOL_SIZE = 5             # fish in each school
SHARK_SAFE_DISTANCE = 750   # new schools only spawn in boxes at least this far from the shark


def school_in_box(box):
    """SCHOOL_SIZE fish at random points inside the box (an arcade Rect)"""
    return [Fish(*random_point_in_box(box)) for _ in range(SCHOOL_SIZE)]


def random_point_in_box(box):
    """A random (x, y) inside the box (an arcade Rect)"""
    return random.uniform(box.left, box.right), random.uniform(box.bottom, box.top)


def boxes_away_from(boxes, shark):
    """The boxes whose middle is more than SHARK_SAFE_DISTANCE from the shark"""
    return [box for box in boxes if math.dist(box.center, shark.position) > SHARK_SAFE_DISTANCE]


def spawn_school(level, shark):
    """
    A school of fish in a random fish_schools box away from the shark
    (any box if the shark is near all of them)
    """
    boxes = boxes_away_from(level.school_boxes, shark) or level.school_boxes
    if not boxes:
        return []
    return school_in_box(random.choice(boxes))


def count_anglerfish(fish_list):
    """How many of the fish are anglerfish"""
    return sum(isinstance(fish, Anglerfish) for fish in fish_list)


def spawn_fish(level):
    """
    A SpriteList with one school of fish in every fish_schools box,
    and ANGLERFISH_COUNT anglerfish in random anglerfish boxes
    """
    fish_list = arcade.SpriteList()
    for box in level.school_boxes:
        fish_list.extend(school_in_box(box))
    if level.anglerfish_boxes:
        for _ in range(ANGLERFISH_COUNT):
            box = random.choice(level.anglerfish_boxes)
            fish_list.append(Anglerfish(*random_point_in_box(box)))
    return fish_list


def replace_eaten_fish(fish_list, level, shark):
    """
    Called every frame: a new school once a whole school's worth of fish has been eaten,
    and a new anglerfish once one is eaten (only in a box away from the shark, so one
    never pops up right in front of it, it waits until the shark swims off)
    """
    anglerfish = count_anglerfish(fish_list)
    school_fish_at_start = len(level.school_boxes) * SCHOOL_SIZE
    if len(fish_list) - anglerfish <= school_fish_at_start - SCHOOL_SIZE:
        fish_list.extend(spawn_school(level, shark))

    if anglerfish < ANGLERFISH_COUNT:
        boxes = boxes_away_from(level.anglerfish_boxes, shark)
        if boxes:
            fish_list.append(Anglerfish(*random_point_in_box(random.choice(boxes))))
