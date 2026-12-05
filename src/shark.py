"""
player's shark including movement, turning, jumping out of the water,
getting unstuck from rock, and staying inside the world
"""

import math
import arcade
from arcade.geometry import are_polygons_intersecting
from arcade import hitbox
from hud import Timer
from tail_animation import beat_tail, make_swim_frames, swim_frame
from constants import (BACK_OUT_GIVE_UP, BACK_OUT_SPEED, BACK_OUT_TIME, BOOST_SPEED,
                       BOOST_TURN_FACTOR, COOLDOWN, FISH_HEALTH_BONUS, FLOOR_Y, 
                       GRAVITY, HUNGER_GROWTH, IMAGES, KILL_FACTOR, MAX_BOOST, MAX_HEALTH,
                       PIXELS_PER_METER, SEAGULL_SCORE, SEAGULL_HEALTH_BONUS,
                       SHARK_ACCELERATION, SHARK_CRUISE_SPEED, SHARK_DECELERATION,
                       SHARK_EAT_HIT_BOX_POINTS, SHARK_IDLE_SPEED, SHARK_IMAGE,
                       SHARK_IMAGE_FACES_LEFT, SHARK_LENGTH, SHARK_TAIL_BEATS_CRUISE,
                       SHARK_TAIL_BEATS_IDLE, SHARK_TRAIL_POINTS, SHARK_TRAIL_SPACING,
                       SHARK_TURN_RATE, STUCK_FRACTION, STUCK_TIME,
                       TIMER_POSITION_X, TIMER_POSITION_Y, TIMER_RADIUS, WATER_ENTRY_DAMPING)
from level import SURFACE_Y, WORLD_WIDTH   # the water line and width, from the map

# when turning straight around is blocked by rock, the next frames try these many
# degrees away from straight around instead: closest first, alternating sides
TURN_AROUND_TRIES = (0, 15, -15, 30, -30, 45, -45, 60, -60, 75, -75, 90, -90)


def angle_difference(a, b):
    """
    Return the smallest signed angle in radians that turns angle a into angle b
    result is between -pi and pi: positive means turn counter-clockwise
    negative means turn clockwise
    i.e. going 350 degrees to 10 degrees gives +20
    """
    # shift by pi wrap into the range 0..2pi with modulo then shift back by pi
    return (b - a + math.pi) % math.tau - math.pi


def rock_has_stuck(sprite, delta_time, hit_rock):
    """
    True once rock has kept a sprite (the shark, an enemy) from getting anywhere for
    STUCK_TIME seconds: rock is in the way (hit_rock) and it covered only a small part
    of the distance its speed should have taken it
    The sprite needs previous, speed and stuck_time (the seconds counted so far, which
    start over when this says True or the sprite gets moving again)
    """
    old_x, old_y, _, _ = sprite.previous
    moved = math.dist((old_x, old_y), sprite.position)
    if not (hit_rock and moved < STUCK_FRACTION * sprite.speed * delta_time):
        sprite.stuck_time = 0.0
        return False
    sprite.stuck_time += delta_time
    if sprite.stuck_time < STUCK_TIME:
        return False
    sprite.stuck_time = 0.0
    return True


def point_along_heading(sprite, pictures=None):
    """
    Pick the right picture for a sprite that steers by heading (the shark, a fish)
    and rotate it to match its heading
    The sprite needs heading and facing_left. pictures is the (right facing, left facing)
    pair to choose from: the sprite's facing_textures if it isn't given
    """
    if pictures is None:
        pictures = sprite.facing_textures
    # cos(heading) is positive when moving right and negative when moving left
    horizontal = math.cos(sprite.heading)

    # switch pictures once the sprite is clearly heading the other way
    # without this gap swimming straight up or down (cos near 0) would
    # flicker between the two pictures every frame
    if horizontal < -0.2:
        sprite.facing_left = True
    elif horizontal > 0.2:
        sprite.facing_left = False

    # Index 0 is the right facing picture and index 1 is left facing
    # False and True work as 0 and 1 here
    texture = pictures[sprite.facing_left]
    if texture is not sprite.texture:
        sprite.texture = texture
        # arcade keeps the hit box from a sprite's first picture, so after
        # flipping the picture the hit box must be flipped to match it
        sprite.sync_hit_box_to_texture()

    # Rotate the sprite to match the heading
    # Arcade measures angles in degrees clockwise while
    # heading is radians counter-clockwise
    # so flip the sign
    sprite.angle = -math.degrees(sprite.heading)


class Shark(arcade.Sprite):
    """A sprite that steers toward a direction instead of moving instantly"""
    def __init__(self, x, y):
        # Load the shark picture chosen in constants.py
        # algo_detailed traces a hit box that hugs the shark's outline (nose, fins, tail)
        # instead of arcade's default loose 8-sided box, so collisions match what you see
        # loaded through arcade's texture cache: first game traces it
        # and every new game after reuses it
        picture = arcade.texture.default_texture_cache.load_or_get_texture(
            IMAGES / SHARK_IMAGE, hit_box_algorithm=arcade.hitbox.algo_detailed)
        # the swimming animation: the picture with its tail bent a little more each frame
        # (made once by tail_animation.py every later game reuses the same frames)
        # movement code below treats a heading of 0 as "facing right" so
        # the frames are turned to face right too (only changes how they're drawn)
        # theres also second set for swimming left: facing left means rotating
        # sprite 180 degrees which would put the dorsal fin underneath, so those frames are
        # flipped top to bottom first to cancel that out and keep the fin on top
        # index 0 is the right facing frames and index 1 is the left facing ones
        self.swim_frames = make_swim_frames(picture, SHARK_IMAGE_FACES_LEFT)
        # arcade.Sprite init
        super().__init__(self.swim_frames[0][0], center_x=x, center_y=y)

        # Scale picture so shark is SHARK_LENGTH pixels long on screen
        # whatever size the image file happens to be
        # uses still picture: frames have extra see through margin for the tail
        self.scale = SHARK_LENGTH / picture.width

        self.heading = 0.0          # direction the shark points in radians: 0 = right, pi/2 = up
        self.facing_left = False    # picture direction
        self.tail_beat = 0.0        # how far through a tail beat it is: 0 to 1, then starts over

        # position, heading and picture direction at the start of the latest update,
        # so the level can undo a move or turn that went into rock
        self.previous = (x, y, self.heading, self.facing_left)

        self.speed = 0.0                    # current speed in pixels per second
        self.boosting = False               # True while boosting (the speed gauge turns orange)
        self.was_boosting = False           # True when the user was boosting in the previous frame
        self.airborne = False               # True while out of the water (see cross_surface)

        # getting unstuck (see check_if_stuck)
        self.stuck_time = 0.0               # seconds rock has kept the shark from getting anywhere
        self.escape_time = None             # seconds since it started backing out, or None
        self.turn_tries = 0                 # turn-around attempts since it started backing out

        self.trail = [(x, y)]               # recent positions, newest last, for enemy sharks to
                                            # follow around corners (see record_trail)

        # Timers to track boost and cooldown
        self.boost_timer = Timer(MAX_BOOST, MAX_BOOST, TIMER_POSITION_X, TIMER_POSITION_Y,
                                 TIMER_RADIUS)
        self.cooldown_timer = Timer(COOLDOWN)

        self.health = MAX_HEALTH            # Initialize health
        self.score = 0                      # Initialize score

        # stats for the game over screen and the leaderboard database
        self.time_alive = 0.0               # seconds since the game started
        self.distance_traveled = 0.0        # pixels swum
        self.fish_eaten = 0

        # What the player is asking for this frame
        # steer() fills these in and update() uses them each frame
        self.target_angle = None    # direction to swim toward or None when there's no input
        self.throttle = 0.0         # 0 to 1 for how hard the player is pushing input
        self.wants_boost = False    # True while the boost button is held

        self.eat_hit_box = hitbox.RotatableHitBox(
            SHARK_EAT_HIT_BOX_POINTS,
            position=self.position,
            angle=self.angle,
            scale=self.scale,
        )

    def steer(self, target_angle, throttle, boost):
        """Record what angle the player wants this frame"""
        self.target_angle = target_angle
        self.throttle = throttle
        self.wants_boost = boost

    def bite(self, prey_list):
        """Eat every sprite in prey_list that's touching the shark's mouth and return them"""
        # sync the eat hit box with current angle and position
        self.eat_hit_box.position = self.position
        self.eat_hit_box.angle = self.angle
        eat_points = self.eat_hit_box.get_adjusted_points()

        hits = [ # check through collision with every sprite
            prey for prey in prey_list
            if are_polygons_intersecting(eat_points, prey.hit_box.get_adjusted_points())
        ]
        for prey in hits:
            prey.remove_from_sprite_lists()
        return hits

    def eat(self, fish_list):
        """Eat any fish at the shark's mouth: score and health for each"""
        eaten = self.bite(fish_list)
        for fish in eaten:
            self.fish_eaten += 1

            # each kind of fish says what it's worth (Fish.SCORE and Fish.HEALTH)
            self.add_score(fish.SCORE)        # add score
            self.update_health(fish.HEALTH)   # feed the shark
        return eaten

    def eat_seagulls(self, seagull_list):
        """Eat any seagulls at the shark's mouth (they're in the sky, so it has to jump)"""
        eaten = self.bite(seagull_list)
        for _ in eaten:
            self.add_score(SEAGULL_SCORE)
            self.update_health(SEAGULL_SCORE)
        return eaten

    def update_health(self, change):
        """Increases or decreases health of the shark by a given value"""
        self.health = min(self.health + change, MAX_HEALTH)
        # Shark dies when health reaches 0: the game checks every frame
        # and shows the game over screen

    def add_score(self, amount):
        """Add score to the player's total"""
        self.score += amount

    def record_trail(self):
        """Keeps a trail of points every 60 pixels. Only stores 30 points"""
        if math.dist(self.trail[-1], self.position) > SHARK_TRAIL_SPACING:
            self.trail.append(self.position)
            del self.trail[:-SHARK_TRAIL_POINTS]    # deletes all except 30

    # same arguments as arcade.Sprite.update, which pylint flags
    # pylint: disable-next=keyword-arg-before-vararg
    def update(self, delta_time=1 / 60, *args, **kwargs):
        """Move the shark one frame, delta_time is seconds since last frame"""
        # Remember where the shark was before this frame's move and turn.
        # Needed every frame: the level uses it to stop the shark at the edge of rock
        # (without it, hitting rock would snap the shark back to wherever this was last set)
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)

        # 1. Determine if player is boosting and manage the boost tank
        self.boosting = (
            self.wants_boost                        # Player is attempting to boost
            and self.throttle > 0                   # Player is moving in some direction
            and not self.boost_timer.is_finished    # Player has boost in the tank
            and not self.airborne                   # can't boost without water to push against
            and self.escape_time is None            # or while backing out of a tight spot
        )

        # Player is actively boosting
        if self.boosting:
            if not arcade.get_window().debugging:   # Boost tank doesn't drain in debug mode
                self.boost_timer.update(delta_time) # Update the boost timer (remove boost from
                                                    # tank)
            self.cooldown_timer.reset()             # Reset the cooldown

        # Player was boosting last frame, but not is not
        elif self.was_boosting:
            self.cooldown_timer.reset()             # Reset the cooldown timer

        # Cooldown timer is not finished recharging
        elif not self.cooldown_timer.is_finished:
            self.cooldown_timer.update(delta_time)  # Update the cooldown timer

        # Player is not boosting and cooldown timer is fully charged
        else:
            self.boost_timer.recharge(delta_time)   # Refill the boost tank

        # Note that player was boosting on this frame so that
        # it is known on the next frame
        self.was_boosting = self.boosting

        # 2. and 3. pick the heading and speed for this frame
        if self.escape_time is not None:
            self._back_out(delta_time)   # stuck: back out and turn around, ignoring the player
        elif self.airborne:
            self._fly(delta_time)        # out of the water: no steering, gravity pulls it into an
                                         # arc
        else:
            self._swim(delta_time)       # in the water: steer the way the player wants

        # 4. update the sharks health, depending on how fast it is moving
        # and how long the game has been going: the shark gets hungrier over time
        # hunger starts at 1 and grows by HUNGER_GROWTH (0.01) every second, a slow steady
        # climb (1.5 after 50 seconds, 2 after 100), and multiplies how much health it loses
        # scaled by delta_time so health drains at the same rate at any frame rate
        # skipped in debug mode so the shark doesn't starve while testing
        hunger = 1 + HUNGER_GROWTH * self.time_alive
        if not arcade.get_window().debugging:
            self.update_health(-self.speed / KILL_FACTOR * hunger * delta_time)

        # 5. move along the heading (tail first while backing out of a tight spot)
        # cos/sin split the speed into horizontal and vertical parts
        # scaling by delta_time keeps the shark's speed the same at any frame rate
        distance = self.speed * delta_time
        if self.escape_time is not None and self.escape_time < BACK_OUT_TIME:
            distance = -distance
        self.center_x += math.cos(self.heading) * distance
        self.center_y += math.sin(self.heading) * distance
        self.distance_traveled += self.speed * delta_time
        self.time_alive += delta_time

        # 6. stay inside the world and above the sand
        # (leaving or falling back into the water is checked once the move is final, see
        # cross_surface)
        self._keep_in_bounds()

        # 7. beat the tail: faster the faster the shark swims, never slower than the idle beat
        self.tail_beat = beat_tail(self.tail_beat, self.speed, SHARK_CRUISE_SPEED,
                                   (SHARK_TAIL_BEATS_IDLE, SHARK_TAIL_BEATS_CRUISE), delta_time)

        # 8. point the picture the way the shark is heading
        self.face_heading()

    def _swim(self, delta_time):
        """Turn toward the direction the player is steering and speed up or slow down"""
        # 2. turn toward direction the player is steering
        if self.target_angle is not None and self.throttle > 0:
            # most the shark may turn this frame (less while boosting)
            max_turn = SHARK_TURN_RATE * (BOOST_TURN_FACTOR if self.boosting else 1.0) * delta_time
            # how far it would have to turn to point straight at the target
            needed = angle_difference(self.heading, self.target_angle)
            # turn by the amount needed but never more than max_turn either way
            self.heading += max(-max_turn, min(max_turn, needed))
            # wrap heading back into -pi..pi so it doesn't keep growing
            # after many full circles, direction itself is unchanged
            self.heading = angle_difference(0.0, self.heading)
            # the speed to aim for: boost speed or cruise speed scaled by how
            # hard the player is pushing but never below idle drift
            if self.boosting:
                target_speed = BOOST_SPEED
            else:
                target_speed = max(SHARK_IDLE_SPEED, SHARK_CRUISE_SPEED * self.throttle)
        else:
            # No input = keep the current heading and ease down to a gentle drift
            target_speed = SHARK_IDLE_SPEED

        # 3. speed up or slow down gradually toward the target speed
        if self.speed < target_speed:
            # Speed up but stop exactly at the target instead of overshooting
            self.speed = min(target_speed, self.speed + SHARK_ACCELERATION * delta_time)
        else:
            # Slow down but stop exactly at the target instead of undershooting
            self.speed = max(target_speed, self.speed - SHARK_DECELERATION * delta_time)

    def _fly(self, delta_time):
        """Out of the water: shark cant steer and gravity bends its path in an arc"""
        # split the speed into sideways and up/down parts let gravity slow the
        # upward part (or speed up falling) then put them back together
        # the heading follows the arc so the nose points up on the way up and down on the way down
        sideways = math.cos(self.heading) * self.speed
        upward = math.sin(self.heading) * self.speed - GRAVITY * delta_time
        self.heading = math.atan2(upward, sideways)
        self.speed = math.hypot(sideways, upward)

    def _back_out(self, delta_time):
        """
        Stuck against rock: back up tail first for a moment then turn around
        (check_if_stuck starts this and decides when done)
        """
        self.escape_time += delta_time
        self.speed = BACK_OUT_SPEED
        if self.escape_time >= BACK_OUT_TIME:
            # backed out far enough: turn around all at once instead of swinging round
            # because swinging a long shark round in a tight spot is what hits the rock
            # facing the other way the picture is just mirrored so it usually fits where the shark
            # already is
            # it keeps going the same way as it was backing out, now nose first
            # the level undoes the turn if it would still touch rock so each frame tries a
            # heading a little further from straight around (e.g. shark wedged
            # diagonally in a narrow shaft fits once it points along the shaft)
            offset = TURN_AROUND_TRIES[self.turn_tries % len(TURN_AROUND_TRIES)]
            self.turn_tries += 1
            self.heading = angle_difference(0.0, self.heading + math.pi + math.radians(offset))

    def check_if_stuck(self, delta_time, hit_rock):
        """
        Notice when rock has the shark stuck, and start backing it out
        Called every frame after the level has kept the shark out of rock
        hit_rock is True when rock stopped some of this frame's turn or move
        """
        old_heading = self.previous[2]

        # backing out: done once it tried turning around w/ _back_out and the
        # level didnt undo the turn which would have put the old heading back
        if self.escape_time is not None:
            if self.escape_time >= BACK_OUT_TIME and self.heading != old_heading:
                self.escape_time = None    # turned around: the player has control again
            elif self.escape_time > BACK_OUT_GIVE_UP:
                self.escape_time = None    # couldnt turn around: give the player control back
                                           # anyway
            return

        # stuck: rock is in the way and the shark covered only a small part of the
        # distance its speed should have taken it
        if rock_has_stuck(self, delta_time, hit_rock):
            self.escape_time = 0.0     # start backing out next frame (_back_out)
            self.turn_tries = 0

    def cross_surface(self):
        """
        shark leaping out of the water or falling back in
        Called every frame once this frame's move is final (after vents and rock)
        and returns how fast it went up or down through the surface (for splash)
        or 0 if it didn't cross it
        The shark is out of the water whenever its center is above the water line at any speed:
        a slow shark just pokes out and drops back in, a fast one fully jumps
        """
        out_of_water = self.center_y >= SURFACE_Y
        if out_of_water == self.airborne:
            return 0.0
        self.airborne = out_of_water
        crossing_speed = abs(math.sin(self.heading) * self.speed)
        if not out_of_water:
            self.speed *= WATER_ENTRY_DAMPING   # hitting the water slows it down
        return crossing_speed

    def _keep_in_bounds(self):
        """Push the shark back inside the world if it swam past an edge"""
        half = SHARK_LENGTH / 2  # distance from the shark's center to its nose or tail

        # Left and right edges: keep the whole body on the map
        self.center_x = max(half, min(WORLD_WIDTH - half, self.center_x))

        # how far the body reaches above and below its center
        # pointing straight up or down the nose or tail sticks out a full half length
        reach = max(abs(math.sin(self.heading)) * half, SHARK_LENGTH * 0.2)

        # Sea floor: lift the shark straight up if any part of it dips into the sand
        # the heading is untouched so the shark skims
        # along the edge and steering away still works
        lowest_point = self.center_y - reach
        if lowest_point < FLOOR_Y:
            self.center_y += FLOOR_Y - lowest_point

    def face_heading(self):
        """Pick the right picture and rotate it to match the heading
        (public because the level calls it after undoing a turn into rock)
        picture is the swim frame for how far through the tail beat it is"""
        # the frame for how far through the tail beat the shark is facing right and left
        # all frames facing one way share the same hit box, so the tail doesnt change it
        point_along_heading(self, swim_frame(self.swim_frames, self.tail_beat))

    def get_depth(self):
        """How far below the water surface the shark is, in meters"""
        half = SHARK_LENGTH / 2
        reach = max(abs(math.sin(self.heading)) * half, SHARK_LENGTH * 0.2)
        # subtracting reach so depth is measured from top of shark
        # never below 0: out of the water in a jump the depth is just 0
        return max(0.0, (SURFACE_Y - self.center_y - reach) / PIXELS_PER_METER)

    def draw_eat_hit_box(self):
        """Eating hitbox for debugging"""
        self.eat_hit_box.position = self.position
        self.eat_hit_box.angle = self.angle

        arcade.draw_polygon_outline(
            self.eat_hit_box.get_adjusted_points(),
            arcade.color.RED,
            2,
        )
