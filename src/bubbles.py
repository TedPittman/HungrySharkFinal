"""
Bubbles that drift upward through the water
They don't move with the camera, to give a sense of speed to the player
"""

import math
import random
import arcade
from PIL import Image, ImageDraw
from constants import (AMBIENT_BUBBLE_SIZE, BUBBLE_OFF_KILL, BUBBLE_FADE_IN, BUBBLE_MAX,
                       BUBBLE_MAX_RISE, BUBBLE_MAX_SIZE, BUBBLE_MIN_RISE, BUBBLE_MIN_SIZE,
                       BUBBLE_SPAWN_RATE, BUBBLE_SWAY, FLOOR_Y, SHARK_BUBBLE_LIFE,
                       SHARK_BUBBLE_SIZE)
from level import SURFACE_Y   # the water line, from the map


def make_bubble_texture(size=64):
    """see through bubble picture, pale circle with a bright rim and a shine"""
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((2, 2, size - 3, size - 3), fill=(200, 235, 255, 50),
                 outline=(235, 248, 255, 230), width=3)
    draw.ellipse((size * 0.25, size * 0.20, size * 0.40, size * 0.32), fill=(255, 255, 255, 200))
    return arcade.Texture(image)


class Bubble(arcade.Sprite):
    """One bubble rising and swaying fading in when it appears"""
    def __init__(self, texture, x, y, diameter, top=SURFACE_Y):
        super().__init__(texture, center_x=x, center_y=y)
        self.scale = diameter / texture.width
        self.top_y = top   # pops when it rises this high: the surface or the top of its vent
        self.pop_age = math.inf   # or when it's this many seconds old (BubbleField.trail)

        # Bigger bubbles rise faster
        size_fraction = (diameter - BUBBLE_MIN_SIZE) / (BUBBLE_MAX_SIZE - BUBBLE_MIN_SIZE)
        self.rise_speed = BUBBLE_MIN_RISE + size_fraction * (BUBBLE_MAX_RISE - BUBBLE_MIN_RISE)

        self.base_x = x  # base x before sway
        self.sway = random.uniform(0.4, 1.0) * BUBBLE_SWAY
        self.sway_speed = random.uniform(1.5, 3.0)
        self.phase = random.uniform(0, 3)  # offset bubble sway so they dont move at the same time
        self.peak_alpha = random.randint(120, 220)
        self.age = 0.0
        self.alpha = 0

    # same arguments as arcade.Sprite.update, which pylint flags
    # pylint: disable-next=keyword-arg-before-vararg
    def update(self, delta_time=1 / 60, *args, **kwargs):
        """Rise, sway and fade in for one frame"""
        self.age += delta_time
        self.center_y += self.rise_speed * delta_time
        # The bubbles will sway in a sin wave
        self.center_x = self.base_x + math.sin(self.age * self.sway_speed + self.phase) * self.sway
        # fade in so bubbles don't spawn too abruptly
        self.alpha = int(self.peak_alpha * min(1.0, self.age / BUBBLE_FADE_IN))


class BubbleField:
    """Spawns, moves, and removes bubbles"""
    def __init__(self):
        self.texture = make_bubble_texture()
        self.bubbles = arcade.SpriteList()
        # the vents' bubbles are kept even off screen
        self.vent_bubbles = arcade.SpriteList()
        self.spawn_timer = 0.0   # builds up until it's time for the next bubble
        self.trail_timer = 0.0   # builds up to the next bubble off the shark's tail (see trail)

    def _spawn(self, x, y, diameter):
        self.bubbles.append(Bubble(self.texture, x, y, diameter))

    def fill(self, view):
        """create bubbles in the starting view so the water isn't empty at the start"""
        for _ in range(int(BUBBLE_MAX * 0.05)):
            self._spawn_in_view(view, age_skip=True)

    def _spawn_in_view(self, view, age_skip=False):
        left, right, bottom, top = view
        # bubbles should only spawn in water
        low = max(bottom, FLOOR_Y)
        high = min(top, SURFACE_Y)
        if low >= high:
            return
        diameter = random.uniform(*AMBIENT_BUBBLE_SIZE)
        self._spawn(random.uniform(left, right), random.uniform(low, high), diameter)
        if age_skip:
            self.bubbles[-1].age = BUBBLE_FADE_IN   # already fully faded in

    def emit(self, x, y, count, area, top=None):
        """
        Release count bubbles around x, y (up to area away in each direction)
        top: for a vent's bubbles, the height they pop at (go in vent_bubbles)
        """
        for _ in range(count):
            diameter = random.uniform(BUBBLE_MIN_SIZE, BUBBLE_MIN_SIZE * 1.8)
            bubble_x = x + random.uniform(-area, area)
            bubble_y = y + random.uniform(-area, area)
            if top is None:
                self._spawn(bubble_x, bubble_y, diameter)
            else:
                self.vent_bubbles.append(Bubble(self.texture, bubble_x, bubble_y, diameter, top))

    def trail(self, x, y, rate, delta_time):
        """release bubbles at x, y, rate of them a second: trail off the shark tail"""
        # add this frame's share of a bubble then release the whole ones (like vents)
        self.trail_timer += rate * delta_time
        while self.trail_timer >= 1:
            self.trail_timer -= 1
            self._spawn(x + random.uniform(-6, 6), y + random.uniform(-6, 6),
                        random.uniform(*SHARK_BUBBLE_SIZE))
            bubble = self.bubbles[-1]
            bubble.age = BUBBLE_FADE_IN   # no fading in, come straight off the tail
            bubble.pop_age = bubble.age + SHARK_BUBBLE_LIFE   # pop SHARK_BUBBLE_LIFE from now

    def update(self, delta_time, view):
        """Release new bubbles, move them all, and pop ones at the surface or far off screen"""
        left, right, bottom, top = view

        # spawn bubbles at a steady rate
        self.spawn_timer += delta_time
        interval = 1 / BUBBLE_SPAWN_RATE
        if self.spawn_timer >= interval:
            self.spawn_timer = 0
            if len(self.bubbles) < BUBBLE_MAX:
                self._spawn_in_view(view)

        # pop bubbles out of view, at the surface, or old enough (shark's trail)
        # the list is copied because items are removed during the loop
        for bubble in list(self.bubbles):
            bubble.update(delta_time)
            radius = bubble.width / 2
            at_surface = bubble.center_y + radius >= SURFACE_Y
            off_screen = (bubble.center_y > top + BUBBLE_OFF_KILL
                          or bubble.center_y < bottom - BUBBLE_OFF_KILL
                          or bubble.center_x < left - BUBBLE_OFF_KILL
                          or bubble.center_x > right + BUBBLE_OFF_KILL)
            too_old = bubble.age >= bubble.pop_age
            if at_surface or off_screen or too_old:
                bubble.remove_from_sprite_lists()

        # a vent's bubbles pop at the defined top of the vent
        for bubble in list(self.vent_bubbles):
            bubble.update(delta_time)
            if bubble.center_y >= bubble.top_y:
                bubble.remove_from_sprite_lists()

    def draw(self):
        """Draw every bubble"""
        self.bubbles.draw()
        self.vent_bubbles.draw()
