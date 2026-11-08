"""
Seagulls flying over the water: a snack for a shark that jumps high enough

The seagulls are placed in the Tiled map: seagull pictures on its "seagulls" layer.
Each one glides back and forth around the spot it was placed, and comes back to
that spot a while after it's eaten. Custom properties on each seagull in Tiled:

    speed      flying speed in pixels per second
    distance   how far it flies to either side of where it was placed
"""

import math
import random
import arcade
from constants import SEAGULL_RESPAWN_TIME

BOB_HEIGHT = 12     # how far a seagull drifts up and down while flying, in pixels
TILT = 4            # how far it rocks back and forth as it glides, in degrees
ROCK_CHECK_STEP = 8 # how finely its flight path is checked for rock when the game starts in pixels


class Seagull(arcade.Sprite):
    """One seagull from the map gliding back and forth around where it was placed"""
    def __init__(self, placed, level):
        # placed: the sprite arcade made from the seagull picture in the map
        super().__init__(placed.texture, center_x=placed.center_x, center_y=placed.center_y)
        self.scale = placed.scale           # the size it was drawn at in Tiled
        self.home = placed.position         # where it was placed, and returns to after being eaten
        self.speed = float(placed.properties.get("speed", 90))
        distance = float(placed.properties.get("distance", 500))

        # the picture faces right so keep a mirrored copy for flying left
        self.pictures = (placed.texture, placed.texture.flip_left_right())
        self.direction = 1                  # 1 = flying right, -1 = flying left
        self.age = random.uniform(0, 10)    # seconds flying, random so they don't all bob together
        self.eaten_time = 0.0               # seconds since it was eaten (see Flock)

        # where it turns around: distance to either side of home or sooner if rock/object is in
        # the way. Worked out once here so flying doesn't have to look for rock every frame
        self.left_end = self._clear_flight(level, -1, distance)
        self.right_end = self._clear_flight(level, 1, distance)

    def _clear_flight(self, level, direction, distance):
        """
        How far the seagull can fly from home in one direction (-1 left, 1 right)
        before its wing hits rock
        """
        home_x, home_y = self.home
        wing = self.width / 2
        for step in range(0, int(distance), ROCK_CHECK_STEP):
            x = home_x + direction * (step + wing)
            if any(level.is_rock(x, home_y + rise) for rise in (-BOB_HEIGHT, 0, BOB_HEIGHT)):
                return home_x + direction * step
        return home_x + direction * distance

    # same arguments as arcade.Sprite.update, which pylint flags
    # pylint: disable-next=keyword-arg-before-vararg
    def update(self, delta_time=1 / 60, *args, **kwargs):
        """Glide along for one frame, turning around at either end of its flight"""
        self.age += delta_time
        self.center_x += self.direction * self.speed * delta_time

        # past one end of its flight: back to that end and turn around
        if not self.left_end <= self.center_x <= self.right_end:
            self.center_x = max(self.left_end, min(self.right_end, self.center_x))
            self.direction = -self.direction
            self.texture = self.pictures[self.direction < 0]   # False / True work as 0 / 1
            self.sync_hit_box_to_texture()                     # the hit box flips with the picture

        # drift gently up and down and rock a little while gliding along
        self.center_y = self.home[1] + math.sin(self.age * 1.3) * BOB_HEIGHT
        self.angle = math.sin(self.age * 0.9) * TILT


class Flock:
    """All the seagulls from the map: flies them and brings eaten ones back home after a while"""
    def __init__(self, level):
        self.all_birds = [Seagull(placed, level) for placed in level.seagulls]
        # the ones flying right now
        # the shark takes eaten ones out of this list
        self.birds = arcade.SpriteList()
        self.birds.extend(self.all_birds)

    def update(self, delta_time, view):
        """Fly the seagulls and put eaten ones back at home zone when home is off screen"""
        self.birds.update(delta_time)

        left, right, bottom, top = view
        for bird in self.all_birds:
            if bird.sprite_lists:
                continue   # still flying
            bird.eaten_time += delta_time
            home_x, home_y = bird.home
            on_screen = (left - bird.width < home_x < right + bird.width
                         and bottom - bird.height < home_y < top + bird.height)
            if bird.eaten_time >= SEAGULL_RESPAWN_TIME and not on_screen:
                bird.eaten_time = 0.0
                bird.position = bird.home
                self.birds.append(bird)

    def draw(self):
        """Draw the seagulls that are flying"""
        self.birds.draw()
