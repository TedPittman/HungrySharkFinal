"""
Static objects

StaticObject is the base class. It defines an object with a fixed position and collision detection,
as well as functions to be overridden that do something on collision
"""

import arcade

from constants import IMAGES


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

    def _handle_contact(self, shark, delta_time):
        # called by check_contacts: runs the hooks in order
        if not self.touching:
            self.touching = True
            self.on_enter(shark)
        self.on_contact(shark, delta_time)


def check_contacts(shark, static_objects, delta_time):
    """Run the contact hooks for every object the shark is touching this frame"""
    hitted_the_shark = arcade.check_for_collision_with_list(shark, static_objects)

    for obj in hitted_the_shark:
        obj._handle_contact(shark, delta_time)

    # anything not hit this frame is no longer touching, so on_enter can fire again next time
    for obj in static_objects:
        if obj not in hitted_the_shark:
            obj.touching = False


class Mine(StaticObject):
    """Hurts the shark once on touch, then disappears"""
    DAMAGE = 200

    def on_enter(self, shark):
        shark.update_health(-self.DAMAGE)
        self.remove_from_sprite_lists()


# Hooking it into main.py (GameView):
#
#   from static_objects import Mine
#
#   __init__:
#       self.static_objects = arcade.SpriteList()
#       self.static_objects.append(SeaMine("mine.png", self.shark.center_x + 300, self.shark.center_y, 60))
#
#   on_update (after self.shark.eat(...)):
#       check_contacts(self.shark, self.static_objects, delta_time)
#
#   on_draw (before self.shark_list.draw()):
#       self.static_objects.draw()