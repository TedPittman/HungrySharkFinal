"""
Anglerfish: slow prey that lives in the deep trench, worth more than a normal fish
It swims, flees and gets eaten the same way as Fish, and draws a glow on its lure
"""
import math

import arcade

from constants import (ANGLERFISH_ESCAPE_RADIUS, ANGLERFISH_FLEE_SPEED, ANGLERFISH_GLOW_RADIUS,
                       ANGLERFISH_HEALTH, ANGLERFISH_IDLE_SPEED, ANGLERFISH_IMAGE,
                       ANGLERFISH_IMAGE_FACES_LEFT, ANGLERFISH_LENGTH, ANGLERFISH_LURE,
                       ANGLERFISH_LURE_COLOR, ANGLERFISH_PATH, ANGLERFISH_SCORE, IMAGES)
from fish import Fish


class Anglerfish(Fish):
    """Anglerfish (Fish with different settings)"""
    IMAGE = ANGLERFISH_IMAGE
    IMAGE_FACES_LEFT = ANGLERFISH_IMAGE_FACES_LEFT
    LENGTH = ANGLERFISH_LENGTH
    IDLE_SPEED = ANGLERFISH_IDLE_SPEED
    FLEE_SPEED = ANGLERFISH_FLEE_SPEED
    PATH = ANGLERFISH_PATH
    ESCAPE_RADIUS = ANGLERFISH_ESCAPE_RADIUS
    TAIL_START = 0.65      
    TAIL_TURN = 50
    TAIL_BEATS_IDLE = 1.2   
    SCORE = ANGLERFISH_SCORE
    HEALTH = ANGLERFISH_HEALTH

    def __init__(self, x, y):
        super().__init__(x, y)
        # where the lure is from the middle of the picture, in picture pixels:
        # forward along the body and up from the middle line, for the fish facing right.
        # The picture faces left, so its x is mirrored. (The swim frames add the same
        # see through room above and below, so the middle doesn't move.)
        picture = arcade.texture.default_texture_cache.load_or_get_texture(IMAGES / self.IMAGE)
        lure_x, lure_y = ANGLERFISH_LURE
        self.lure_offset = (picture.width / 2 - lure_x, picture.height / 2 - lure_y)

    def lure_position(self):
        """Where the lure's tip is in the world, following the fish as it turns and flips"""
        along, up = (offset * self.scale_x for offset in self.lure_offset)
        # swimming left the picture is flipped top to bottom, so the lure is below the middle
        # line before the picture gets rotated to point left
        if self.facing_left:
            up = -up
        cos, sin = math.cos(self.heading), math.sin(self.heading)
        return (self.center_x + along * cos - up * sin,
                self.center_y + along * sin + up * cos)

    def draw_lure(self):
        """Glow around the lure so the anglerfish can be spotted in the dark"""
        x, y = self.lure_position()
        red, green, blue = ANGLERFISH_LURE_COLOR
        for size, alpha in ((1.0, 40), (0.6, 70), (0.3, 140), (0.12, 255)):
            arcade.draw_circle_filled(x, y, ANGLERFISH_GLOW_RADIUS * size,
                                      (red, green, blue, alpha))
