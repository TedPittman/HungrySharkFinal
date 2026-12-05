"""
Static objects

StaticObject is the base class. It defines an object with a fixed position and collision detection,
as well as functions to be overridden that do something on collision
"""

import math
import random

import arcade
from arcade.particles import EmitBurst, Emitter, FadeParticle

from constants import (EXPLOSION_SOUND_FILE, IMAGES, MINE_DAMAGE, MINE_IMAGE,
                       MINE_WIDTH)

EXPLOSION_PARTICLE = arcade.make_soft_circle_texture(24, arcade.color.ORANGE_RED)  # big orangeish circle
EXPLOSION_SOUND = arcade.load_sound(str(EXPLOSION_SOUND_FILE))


def mine_explosion(x, y):
    """Create a short burst of sparks at the mine's position."""
    def explosion_effect(_emitter):
        angle = random.uniform(0, 2 * math.pi)  # angle anywhere randomly in 360 degrees, but it takes radians so 2pi
        speed = random.uniform(200, 400) / 60
        return FadeParticle(EXPLOSION_PARTICLE, (math.cos(angle) * speed, math.sin(angle) * speed),
                            random.uniform(0.25, .5), scale=random.uniform(0.5, 1.5))

    return Emitter((x, y), EmitBurst(30), explosion_effect)


class StaticObject(arcade.Sprite):
    """Base class: an object that doesn't move and collides with the shark"""
    def __init__(self, image, x, y, width):
        picture = arcade.texture.default_texture_cache.load_or_get_texture(IMAGES / image)
        super().__init__(picture, center_x=x, center_y=y)
        self.scale = width / picture.width    # length is how wide it appears on screen in pixels
        self.touching = False                  # True while the shark overlaps it

    def on_enter(self, shark):
        """Called once when the shark first touches this object."""

    def on_contact(self, shark, delta_time):
        """Called every frame the shark touches this object."""

    def handle_contact(self, shark, delta_time):
        """called by check_contacts, handles calling on_enter vs on_contact"""
        if not self.touching:
            self.touching = True
            self.on_enter(shark)
        self.on_contact(shark, delta_time)


def check_contacts(shark, static_objects, delta_time):
    """Run the contact behavior for every object the shark is touching this frame"""
    hitted_the_shark = arcade.check_for_collision_with_list(shark, static_objects)

    for obj in hitted_the_shark:
        obj.handle_contact(shark, delta_time)

    # anything not hit this frame is no longer touching, so on_enter can fire again next time
    for obj in static_objects:
        if obj not in hitted_the_shark:
            obj.touching = False


class Mine(StaticObject):
    """Hurts the shark once on touch, then disappears"""

    def __init__(self, x, y, *, explosions, width=MINE_WIDTH, damage=MINE_DAMAGE):
        super().__init__(MINE_IMAGE, x, y, width)
        self.damage = damage
        self.explosions = explosions

    def on_enter(self, shark):
        shark.update_health(-self.damage)
        self.explode()

    def explode(self):
        self.explosions.append(mine_explosion(self.center_x, self.center_y))
        arcade.play_sound(EXPLOSION_SOUND)
        self.remove_from_sprite_lists()
