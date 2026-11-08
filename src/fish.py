"""
generic fish class has random pathing
"""
import math
import random
import arcade
from constants import (IMAGES, FISH_1_IMAGE, FISH_1_IMAGE_FACES_LEFT, FISH_LENGTH, FISH_IDLE_SPEED, FISH_FLEE_SPEED,
                       FISH_ACCELERATION, FISH_DECELERATION, WORLD_WIDTH, FISH_TURN_RATE,
                       SURFACE_Y, FLOOR_Y, FISH_PATH, FISH_ESCAPE_RADIUS, FISH_FLEE_DISTANCE, FISH_FLEE_SPREAD)

def angle_difference(a, b):
    """
    Return the smallest signed angle in radians that turns angle a into angle b
    result is between -pi and pi: positive means turn counter-clockwise
    negative means turn clockwise
    i.e. going 350 degrees to 10 degrees gives +20
    """
    # shift by pi wrap into the range 0..2pi with modulo then shift back by pi
    return (b - a + math.pi) % math.tau - math.pi

class Fish(arcade.Sprite):
    def __init__(self, x, y):

        picture = arcade.texture.default_texture_cache.load_or_get_texture(
                    IMAGES / FISH_1_IMAGE)

        facing_right = picture.flip_left_right() if FISH_1_IMAGE_FACES_LEFT else picture
        super().__init__(facing_right, center_x=x, center_y=y)

        self.facing_textures = (facing_right, facing_right.flip_top_bottom())
        self.scale = FISH_LENGTH / facing_right.width

        self.heading = 0.0          # direction the shark points in radians: 0 = right, pi/2 = up
        self.speed = 0.0            # current speed in pixels per second
        self.facing_left = False    # picture direction

        self.origin_x = x           # FISH_PATH offsets are measured from the spawn point
        self.origin_y = y
        self.cur_path = -1          # no previous point yet
        self.target_angle = None
        self.fleeing = False        # True while swimming to a flee point picked by escape()
        self.pick_path(FISH_PATH, self.cur_path)

        self.trail = [(x, y)]       # saving this for the show_hit_boxes_and_path_lines()

        # position, heading and picture direction at the start of the latest update,
        # so the level can undo a move or turn that went into rock
        self.previous = (x, y, self.heading, self.facing_left)

    def pick_path(self, FISH_PATH, cur_path):
        """Pick a random point in FISH_PATH for fish to go to"""

        choices = [i for i in range(len(FISH_PATH)) if i != cur_path]  # pick point different from last point
        self.cur_path = random.choice(choices)

        self.path_x = self.origin_x + FISH_PATH[self.cur_path][0] # x coordinate of new path
        self.path_y = self.origin_y + FISH_PATH[self.cur_path][1] # y coordinate of new path

    def update(self, delta_time, shark):
        """Move the Fish one frame, delta_time is seconds since last frame"""
        # Remember where the fish was before this frame's move and turn
        # the level uses it to stop the fish at the edge of rock
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)

        # swim away if the shark is too close
        if self.check_distance(shark):
            self._escape(shark)

        self.target_angle = math.atan2(self.path_y - self.center_y, # calculate angle between fish and path coordinate
                                       self.path_x - self.center_x)

        # same code as shark.py without boosting mechanic 
        if self.target_angle is not None:
            max_turn = FISH_TURN_RATE * delta_time
            needed = angle_difference(self.heading, self.target_angle)
            self.heading += max(-max_turn, min(max_turn, needed))

            self.heading = angle_difference(0.0, self.heading)
            target_speed = FISH_IDLE_SPEED
        else:
            target_speed = 0 # if for some reason there is no desired path the fish wont move (this should never happen)  

        if self.speed < target_speed:
            # Speed up but stop exactly at the target instead of overshooting
            self.speed = min(target_speed, self.speed + FISH_ACCELERATION * delta_time)
        else:
            # Slow down but stop exactly at the target instead of undershooting
            self.speed = max(target_speed, self.speed - FISH_DECELERATION * delta_time)

        # 3. move along the heading
        # cos/sin split the speed into horizontal and vertical parts
        # scaling by delta_time keeps the shark's speed the same at any frame rate
        self.center_x += math.cos(self.heading) * self.speed * delta_time
        self.center_y += math.sin(self.heading) * self.speed * delta_time

        # 4. stay inside the world, below the surface and above the sand
        self._keep_in_bounds()

        # 5. point the picture the way the shark is heading
        self.face_heading()

        # 6. If fish is in bounds of fish path pick a new path
        arrived = math.hypot(self.path_x - self.center_x,
                             self.path_y - self.center_y) < 10
        if arrived:
            if self.fleeing:
                # escaped: settle here so the normal path doesn't lead back toward the shark
                self.fleeing = False
                self.speed = FISH_IDLE_SPEED
                self.origin_x, self.origin_y = self.center_x, self.center_y
            self.pick_path(FISH_PATH, self.cur_path)

    def check_distance(self, shark):
        """True if the shark is within FISH_ESCAPE_RADIUS pixels of the fish (center to center)"""
        return math.dist(self.position, shark.position) < FISH_ESCAPE_RADIUS

    def _escape(self, shark):
        """Fish will swim away from shark if he gets too close"""
        # already fleeing to a point keep going there instead of picking a new one every frame
        if self.fleeing:
            return

        # direction from the shark to the fish
        direction_away = math.atan2(self.center_y - shark.center_y, self.center_x - shark.center_x)
        self.speed = FISH_FLEE_SPEED

        # if the shark is pointed at the fish (within 90 degrees either way) flee the way the shark is
        # heading so the fish runs out ahead of it instead of turning back past it,
        # otherwise just swim straight away from the shark
        if abs(angle_difference(shark.heading, direction_away)) < math.pi / 2:
            flee_angle = shark.heading
        else:
            flee_angle = direction_away

        # random spread so every fish doesn't flee in exactly the same line
        flee_angle += random.uniform(-FISH_FLEE_SPREAD, FISH_FLEE_SPREAD)

        # new target FISH_FLEE_DISTANCE pixels away in that direction
        self.path_x = self.center_x + math.cos(flee_angle) * FISH_FLEE_DISTANCE
        self.path_y = self.center_y + math.sin(flee_angle) * FISH_FLEE_DISTANCE
        self.fleeing = True

    def _keep_in_bounds(self):
        """Push the fish back inside the world if it swam past an edge"""
        half = FISH_LENGTH / 2  # distance from the shark's center to its nose or tail

        # Left and right edges: keep the whole body on the map
        self.center_x = max(half, min(WORLD_WIDTH - half, self.center_x))

        # how far the body reaches above and below its center
        # pointing straight up or down the nose or tail sticks out a full half length
        reach = max(abs(math.sin(self.heading)) * half, FISH_LENGTH * 0.2)

        # Water surface: the shark can't leave the water so push it back
        # down if any part of it pokes up into the sky
        highest_point = self.center_y + reach
        if highest_point > SURFACE_Y:
            self.center_y -= highest_point - SURFACE_Y
            self.path_y -= 100

        # Sea floor: lift the shark straight up if any part of it dips into the sand
        # in both cases the heading is untouched so the shark skims
        # along the edge and steering away still works
        lowest_point = self.center_y - reach
        if lowest_point < FLOOR_Y:
            self.center_y += FLOOR_Y - lowest_point
            self.path_y += 100

    def hit_rock(self):
        """The level stopped the fish at rock: pick a new point to swim to instead of pushing into the wall"""
        if self.fleeing:
            self.fleeing = False   # stop fleeing here, the rock is in the way
            self.origin_x, self.origin_y = self.center_x, self.center_y
        self.pick_path(FISH_PATH, self.cur_path)

    def face_heading(self):
        """Pick the right picture and rotate it to match the heading"""
        # cos(heading) is positive when moving right and negative when moving left
        horizontal = math.cos(self.heading)

        # switch pictures once the shark is clearly heading the other way
        # without this gap swimming straight up or down (cos near 0) would
        # flicker between the two pictures every frame
        if horizontal < -0.2:
            self.facing_left = True
        elif horizontal > 0.2:
            self.facing_left = False

        # Index 0 is the right facing picture and index 1 is left facing
        # False and True work as 0 and 1 here
        texture = self.facing_textures[self.facing_left]
        if texture is not self.texture:
            self.texture = texture
            # arcade keeps the hit box from a sprite's first picture, so after
            # flipping the picture the hit box must be flipped to match it
            self.sync_hit_box_to_texture()

        # Rotate the sprite to match the heading
        # Arcade measures angles in degrees clockwise while
        # heading is radians counter-clockwise
        # so flip the sign
        self.angle = -math.degrees(self.heading)
