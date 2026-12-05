"""
generic fish class has random pathing
"""
import math
import random
import arcade
from constants import (BACK_OUT_TIME, STUCK_FRACTION, STUCK_TIME, IMAGES, FISH_1_IMAGE,
                       FISH_1_IMAGE_FACES_LEFT, FISH_LENGTH, FISH_IDLE_SPEED, FISH_FLEE_SPEED,
                       FISH_ACCELERATION, FISH_DECELERATION,
                       FISH_TURN_RATE, FLOOR_Y, FISH_PATH, FISH_ESCAPE_RADIUS, FISH_FLEE_DISTANCE,
                       FISH_FLEE_SPREAD, FISH_SCORE, FISH_TAIL_BEATS_FLEE, FISH_TAIL_BEATS_IDLE,
                       FISH_TAIL_START, FISH_TAIL_TURN)
from level import SURFACE_Y, WORLD_WIDTH   # the water line and width, from the map
# fish steer and get unstuck from rock the same way as the shark
from shark import Shark, angle_difference, point_along_heading
# and swim with the same kind of tail beat
from tail_animation import beat_tail, make_swim_frames, swim_frame


class Fish(arcade.Sprite):
    """A fish swimming between random points around where it started"""

    # Settings for this kind of fish. A subclass (like Anglerfish in anglerfish.py) changes
    # these to be a different kind of fish that swims and gets eaten the same way
    IMAGE = FISH_1_IMAGE                    # picture in the images folder
    IMAGE_FACES_LEFT = FISH_1_IMAGE_FACES_LEFT
    LENGTH = FISH_LENGTH                    # nose to tail in pixels
    IDLE_SPEED = FISH_IDLE_SPEED            # pixels per second while wandering
    FLEE_SPEED = FISH_FLEE_SPEED            # pixels per second while running from the shark
    TURN_RATE = FISH_TURN_RATE              # radians per second
    ACCELERATION = FISH_ACCELERATION
    DECELERATION = FISH_DECELERATION
    PATH = FISH_PATH                        # points it wanders between, around where it spawned
    ESCAPE_RADIUS = FISH_ESCAPE_RADIUS      # flees when the shark gets this close
    FLEE_DISTANCE = FISH_FLEE_DISTANCE
    FLEE_SPREAD = FISH_FLEE_SPREAD
    TAIL_BEATS_IDLE = FISH_TAIL_BEATS_IDLE
    TAIL_BEATS_FLEE = FISH_TAIL_BEATS_FLEE
    TAIL_START = FISH_TAIL_START
    TAIL_TURN = FISH_TAIL_TURN
    SCORE = FISH_SCORE                      # points for eating one
    HEALTH = FISH_SCORE                     # health for eating one (Shark.eat)

    def __init__(self, x, y):

        picture = arcade.texture.default_texture_cache.load_or_get_texture(
                    IMAGES / self.IMAGE)

        # the swimming animation: the picture with its tail bent a little more each frame
        # facing right and facing left, made once and shared by every fish (tail_animation.py)
        self.swim_frames = make_swim_frames(picture, self.IMAGE_FACES_LEFT,
                                            self.TAIL_START, self.TAIL_TURN)
        super().__init__(self.swim_frames[0][0], center_x=x, center_y=y)

        self.scale = self.LENGTH / picture.width
        # how far through a tail beat it is (0 to 1):
        # each fish starts somewhere different so they don't all flap in unison
        self.tail_beat = random.random()

        self.heading = 0.0          # direction the shark points in radians: 0 = right, pi/2 = up
        self.speed = 0.0            # current speed in pixels per second
        self.facing_left = False    # picture direction

        self.origin_x = x           # PATH offsets are measured from the spawn point
        self.origin_y = y
        self.cur_path = -1          # no previous point yet
        self.target_angle = None
        self.fleeing = False        # True while swimming to a flee point picked by escape()
        self.pick_path(self.PATH, self.cur_path)

        # getting unstuck from rock, backing out the same way as the shark (see check_if_stuck)
        self.stuck_time = 0.0       # seconds since the latest stuck check
        self.stuck_spot = (x, y)    # where it was at the latest stuck check
        self.blocked = False        # True if rock got in its way since then
        self.escape_time = None     # seconds since it started backing out of rock, or None
        self.turn_tries = 0         # turn-around attempts since it started backing out

        self.trail = [(x, y)]       # saving this for the show_hit_boxes_and_path_lines()

        # position, heading and picture direction at the start of the latest update,
        # so the level can undo a move or turn that went into rock
        self.previous = (x, y, self.heading, self.facing_left)

    def pick_path(self, path_points, cur_path):
        """Pick a random point in path_points (like PATH) for fish to go to"""

        # pick point different from last point
        choices = [i for i in range(len(path_points)) if i != cur_path]
        self.cur_path = random.choice(choices)

        self.path_x = self.origin_x + path_points[self.cur_path][0] # x coordinate of new path
        self.path_y = self.origin_y + path_points[self.cur_path][1] # y coordinate of new path

    # takes the shark to flee from, unlike arcade.Sprite.update (same as Enemy.update)
    # pylint: disable-next=arguments-differ
    def update(self, delta_time, shark):
        """Move the Fish one frame, delta_time is seconds since last frame"""
        # Remember where the fish was before this frame's move and turn
        # the level uses it to stop the fish at the edge of rock
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)

        if self.escape_time is not None:
            # wedged in rock: back up tail first, then turn around (the shark's own rule)
            Shark._back_out(self, delta_time)   # pylint: disable=protected-access
        else:
            self._swim(delta_time, shark)

        # move along the heading (tail first while backing out)
        # cos/sin split the speed into horizontal and vertical parts
        # scaling by delta_time keeps the shark's speed the same at any frame rate
        distance = self.speed * delta_time
        if self.escape_time is not None and self.escape_time < BACK_OUT_TIME:
            distance = -distance
        self.center_x += math.cos(self.heading) * distance
        self.center_y += math.sin(self.heading) * distance

        # stay inside the world below the surface and above the sand
        self._keep_in_bounds()

        # beat the tail (faster while fleeing) and point the picture the way the fish is heading
        self.tail_beat = beat_tail(self.tail_beat, self.speed, self.FLEE_SPEED,
                                   (self.TAIL_BEATS_IDLE, self.TAIL_BEATS_FLEE), delta_time)
        self.face_heading()

        # if fish is in bounds of fish path pick a new path
        arrived = math.hypot(self.path_x - self.center_x,
                             self.path_y - self.center_y) < 10
        if arrived:
            if self.fleeing:
                # escaped: settle here so the normal path doesn't lead back toward the shark
                self.fleeing = False
                self.speed = self.IDLE_SPEED
                self.origin_x, self.origin_y = self.center_x, self.center_y
            self.pick_path(self.PATH, self.cur_path)

    def _swim(self, delta_time, shark):
        """Flee if the shark is close, turn toward the point it's swimming to and speed up
        or slow down"""
        # swim away if the shark is too close
        if self.check_distance(shark):
            self._escape(shark)

        # calculate angle between fish and path coordinate
        self.target_angle = math.atan2(self.path_y - self.center_y,
                                       self.path_x - self.center_x)

        # same code as shark.py without boosting mechanic
        if self.target_angle is not None:
            max_turn = self.TURN_RATE * delta_time
            needed = angle_difference(self.heading, self.target_angle)
            self.heading += max(-max_turn, min(max_turn, needed))

            self.heading = angle_difference(0.0, self.heading)
            target_speed = self.IDLE_SPEED
        else:
            target_speed = 0 # if for some reason there is no desired path the fish wont move

        if self.speed < target_speed:
            # Speed up but stop exactly at the target instead of overshooting
            self.speed = min(target_speed, self.speed + self.ACCELERATION * delta_time)
        else:
            # Slow down but stop exactly at the target instead of undershooting
            self.speed = max(target_speed, self.speed - self.DECELERATION * delta_time)

    def check_distance(self, shark):
        """True if the shark is within ESCAPE_RADIUS pixels of the fish (center to center)"""
        return math.dist(self.position, shark.position) < self.ESCAPE_RADIUS

    def _escape(self, shark):
        """Fish will swim away from shark if he gets too close"""
        # already fleeing to a point keep going there instead of picking a new one every frame
        if self.fleeing:
            return

        # direction from the shark to the fish
        direction_away = math.atan2(self.center_y - shark.center_y, self.center_x - shark.center_x)
        self.speed = self.FLEE_SPEED

        # if the shark is pointed at the fish (within 90 degrees either way) flee the way the
        # shark is heading so the fish runs out ahead of it instead of turning back past it,
        # otherwise just swim straight away from the shark
        if abs(angle_difference(shark.heading, direction_away)) < math.pi / 2:
            flee_angle = shark.heading
        else:
            flee_angle = direction_away

        # random spread so every fish doesn't flee in exactly the same line
        flee_angle += random.uniform(-self.FLEE_SPREAD, self.FLEE_SPREAD)

        # new target FLEE_DISTANCE pixels away in that direction
        self.path_x = self.center_x + math.cos(flee_angle) * self.FLEE_DISTANCE
        self.path_y = self.center_y + math.sin(flee_angle) * self.FLEE_DISTANCE
        self.fleeing = True

    def _keep_in_bounds(self):
        """Push the fish back inside the world if it swam past an edge"""
        half = self.LENGTH / 2  # distance from the shark's center to its nose or tail

        # Left and right edges: keep the whole body on the map
        self.center_x = max(half, min(WORLD_WIDTH - half, self.center_x))

        # how far the body reaches above and below its center
        # pointing straight up or down the nose or tail sticks out a full half length
        reach = max(abs(math.sin(self.heading)) * half, self.LENGTH * 0.2)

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
        """The level stopped the fish at rock: pick a new point to swim to instead of pushing
        into the wall"""
        if self.fleeing:
            self.fleeing = False   # stop fleeing here, the rock is in the way
            self.origin_x, self.origin_y = self.center_x, self.center_y
        self.pick_path(self.PATH, self.cur_path)

    def check_if_stuck(self, delta_time, hit_rock):
        """
        Notice when rock has the fish stuck (wedged in a corner, or pinned against rock at the
        surface or sea floor) and start backing it out, which then works like the shark's
        (Shark._back_out and Shark.check_if_stuck)
        Called every frame after the level has kept the fish out of rock and after hit_rock()
        """
        if self.escape_time is not None:
            # backing out: the shark's rule says when it has turned around (or given up)
            Shark.check_if_stuck(self, delta_time, hit_rock)
            if self.escape_time is None:
                # swim on the way it now faces and settle there, like after fleeing,
                # instead of heading straight back into the corner
                self.path_x = self.center_x + math.cos(self.heading) * self.FLEE_DISTANCE
                self.path_y = self.center_y + math.sin(self.heading) * self.FLEE_DISTANCE
                self.fleeing = True
            return

        # stuck: rock got in its way in the last STUCK_TIME seconds and it's still about where
        # it was then. Unlike the shark this looks at where it ended up instead of at each
        # frame's move, because a fish pinned at the surface or sea floor jiggles every frame
        self.stuck_time += delta_time
        self.blocked = self.blocked or hit_rock
        if self.stuck_time >= STUCK_TIME:
            moved = math.dist(self.position, self.stuck_spot)
            if self.blocked and moved < STUCK_FRACTION * self.speed * STUCK_TIME:
                self.escape_time = 0.0     # start backing out next frame (Shark._back_out)
                self.turn_tries = 0
            self.stuck_time, self.stuck_spot, self.blocked = 0.0, self.position, False

    def face_heading(self):
        """Pick the right picture and rotate it to match the heading
        (public because the level calls it after undoing a turn into rock)
        picture is the swim frame for how far through the tail beat it is"""
        point_along_heading(self, swim_frame(self.swim_frames, self.tail_beat))
