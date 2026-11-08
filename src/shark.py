"""
player's shark including movement, turning, and staying inside the world
"""

import math
import arcade
from arcade.geometry import are_polygons_intersecting
from arcade import hitbox
from hud import Timer
from constants import (BOOST_SPEED, BOOST_TURN_FACTOR, COOLDOWN, FISH_SCORE, FLOOR_Y, IMAGES, KILL_FACTOR, MAX_BOOST,
                       MAX_HEALTH, PIXELS_PER_METER, SHARK_ACCELERATION, SHARK_CRUISE_SPEED, SHARK_DECELERATION, SHARK_EAT_HIT_BOX_POINTS,
                       SHARK_IDLE_SPEED, SHARK_IMAGE, SHARK_IMAGE_FACES_LEFT, SHARK_LENGTH, SHARK_TURN_RATE, SURFACE_Y,
                       TIMER_POSITION_X, TIMER_POSITION_Y, TIMER_RADIUS, WORLD_WIDTH)


def angle_difference(a, b):
    """
    Return the smallest signed angle in radians that turns angle a into angle b
    result is between -pi and pi: positive means turn counter-clockwise
    negative means turn clockwise
    i.e. going 350 degrees to 10 degrees gives +20
    """
    # shift by pi wrap into the range 0..2pi with modulo then shift back by pi
    return (b - a + math.pi) % math.tau - math.pi


class Shark(arcade.Sprite):
    # A sprite that steers toward a direction instead of moving instantly
    def __init__(self, x, y):
        # Load the shark picture chosen in constants.py
        # algo_detailed traces a hit box that hugs the shark's outline (nose, fins, tail)
        # instead of arcade's default loose 8-sided box, so collisions match what you see
        # loaded through arcade's texture cache: first game traces it
        # and every new game after reuses it
        picture = arcade.texture.default_texture_cache.load_or_get_texture(
            IMAGES / SHARK_IMAGE, hit_box_algorithm=arcade.hitbox.algo_detailed)
        # movement code below treats a heading of 0 as "facing right" so
        # the picture has to face right too
        # If it faces left just mirror it left to right
        # but this only changes how it's drawn
        facing_right = picture.flip_left_right() if SHARK_IMAGE_FACES_LEFT else picture
        # arcade.Sprite init
        super().__init__(facing_right, center_x=x, center_y=y)

        # keep a flipped copy of the picture for swimming left
        # facing left means rotating the sprite 180 degrees which would put dorsal fin underneath
        # Flipping the picture top-to-bottom first cancels that out so the fin stays on top
        self.facing_textures = (facing_right, facing_right.flip_top_bottom())
        # Scale picture so shark is SHARK_LENGTH pixels long on screen
        # whatever size the image file happens to be
        self.scale = SHARK_LENGTH / facing_right.width

        self.heading = 0.0          # direction the shark points in radians: 0 = right, pi/2 = up
        self.facing_left = False    # picture direction

        # position, heading and picture direction at the start of the latest update,
        # so the level can undo a move or turn that went into rock
        self.previous = (x, y, self.heading, self.facing_left)

        self.speed = 0.0                    # current speed in pixels per second
        self.boosting = False               # True while actually boosting (speed gauge turns orange)
        self.was_boosting = False           # True when the user was boosting in the previous frame

        # Timers to track boost and cooldown
        self.boost_timer = Timer(MAX_BOOST, MAX_BOOST, TIMER_POSITION_X, TIMER_POSITION_Y, TIMER_RADIUS)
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

    def eat(self, fish_list):
        """Check for collisions with hit box and fish, eat fish"""
        # sync the eat hit box with current angle and position
        self.eat_hit_box.position = self.position
        self.eat_hit_box.angle = self.angle
        eat_points = self.eat_hit_box.get_adjusted_points()

        hits = [ # check through collision with every fish sprite
            fish for fish in fish_list
            if are_polygons_intersecting(eat_points, fish.hit_box.get_adjusted_points())
        ]

        for fish in hits:
            fish.remove_from_sprite_lists()
            self.fish_eaten += 1

            self.add_score(FISH_SCORE)        # add score
            self.update_health(FISH_SCORE)    # feed the shark

    def update_health(self, change):
        """Increases or decreases health of the shark by a given value"""
        self.health = min(self.health + change, MAX_HEALTH)
        # Shark dies when health reaches 0: the game checks every frame
        # and shows the game over screen

    def add_score(self, amount):
        """Add score to the player's total"""
        self.score += amount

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
        )

        # Player is actively boosting
        if self.boosting:
            if not arcade.get_window().debugging:   # Boost tank doesn't drain in debug mode
                self.boost_timer.update(delta_time) # Update the boost timer (remove boost from tank)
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
            target_speed = BOOST_SPEED if self.boosting else max(SHARK_IDLE_SPEED, SHARK_CRUISE_SPEED * self.throttle)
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

        # 4. update the sharks health, depending on how fast it is moving
        # scaled by delta_time so health drains at the same rate at any frame rate
        # skipped in debug mode so the shark doesn't starve while testing
        if not arcade.get_window().debugging:
            self.update_health(-self.speed / KILL_FACTOR * delta_time)

        # 5. move along the heading
        # cos/sin split the speed into horizontal and vertical parts
        # scaling by delta_time keeps the shark's speed the same at any frame rate
        self.center_x += math.cos(self.heading) * self.speed * delta_time
        self.center_y += math.sin(self.heading) * self.speed * delta_time
        self.distance_traveled += self.speed * delta_time
        self.time_alive += delta_time

        # 6. stay inside the world, below the surface and above the sand
        self._keep_in_bounds()

        # 7. point the picture the way the shark is heading
        self.face_heading()

    def _keep_in_bounds(self):
        """Push the shark back inside the world if it swam past an edge"""
        half = SHARK_LENGTH / 2  # distance from the shark's center to its nose or tail

        # Left and right edges: keep the whole body on the map
        self.center_x = max(half, min(WORLD_WIDTH - half, self.center_x))

        # how far the body reaches above and below its center
        # pointing straight up or down the nose or tail sticks out a full half length
        reach = max(abs(math.sin(self.heading)) * half, SHARK_LENGTH * 0.2)

        # Water surface: the shark can't leave the water so push it back
        # down if any part of it pokes up into the sky
        highest_point = self.center_y + reach
        if highest_point > SURFACE_Y:
            self.center_y -= highest_point - SURFACE_Y

        # Sea floor: lift the shark straight up if any part of it dips into the sand
        # in both cases the heading is untouched so the shark skims
        # along the edge and steering away still works
        lowest_point = self.center_y - reach
        if lowest_point < FLOOR_Y:
            self.center_y += FLOOR_Y - lowest_point

    def face_heading(self):
        """Pick the right picture and rotate it to match the heading
        (public because the level calls it after undoing a turn into rock)"""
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

    def get_depth(self):
        """How far below the water surface the shark is, in meters"""
        half = SHARK_LENGTH / 2
        reach = max(abs(math.sin(self.heading)) * half, SHARK_LENGTH * 0.2)
        return (SURFACE_Y - self.center_y - reach) / PIXELS_PER_METER
        # subtracting reach so depth is measured from top of shark

    def draw_eat_hit_box(self):
        """Eating hitbox for debugging"""
        self.eat_hit_box.position = self.position
        self.eat_hit_box.angle = self.angle

        arcade.draw_polygon_outline(
            self.eat_hit_box.get_adjusted_points(),
            arcade.color.RED,
            2,
        )