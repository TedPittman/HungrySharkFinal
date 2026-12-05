"""
Static objects: things placed in the map that don't move

Mine is the only one so far. A mine sits where it was placed on the map's "mines" layer
and blows up the first time a shark (the player's or the enemy) touches it (see Level)
"""

import math
import random

import arcade
from arcade.particles import EmitBurst, Emitter, FadeParticle

from constants import EXPLOSION_SOUND_FILE, IMAGES, MINE_IMAGE, MINE_WIDTH

EXPLOSION_PARTICLE = arcade.make_soft_circle_texture(24, arcade.color.ORANGE_RED)  # orange circle
EXPLOSION_SOUND = arcade.load_sound(str(EXPLOSION_SOUND_FILE))


def mine_explosion(x, y):
    """Create a short burst of sparks at the mine's position."""
    def explosion_effect(_emitter):
        angle = random.uniform(0, math.tau)   # any direction (2 pi r)
        speed = random.uniform(200, 400) / 60
        return FadeParticle(EXPLOSION_PARTICLE, (math.cos(angle) * speed, math.sin(angle) * speed),
                            random.uniform(0.25, .5), scale=random.uniform(0.5, 1.5))

    return Emitter((x, y), EmitBurst(30), explosion_effect)


class Mine(arcade.Sprite):
    """A mine that blows up when a shark touches it"""
    def __init__(self, x, y):
        picture = arcade.texture.default_texture_cache.load_or_get_texture(IMAGES / MINE_IMAGE)
        super().__init__(picture, center_x=x, center_y=y)
        self.scale = MINE_WIDTH / picture.width    # MINE_WIDTH pixels wide on screen

    def explode(self):
        """Play the explosion and take the mine off the map; returns the burst of sparks"""
        arcade.play_sound(EXPLOSION_SOUND)
        self.remove_from_sprite_lists()
        return mine_explosion(self.center_x, self.center_y)
