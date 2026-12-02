"""
Enemy creatures that threaten the player's shark

Enemy is the shared base: movement (turning, accelerating, staying in bounds,
facing the right way, beating its tail), backing out when rock has it stuck,
staying separated from the player on contact,
and biting with a cooldown and a multi-frame knockback. Every tunable value is
passed in through the constructor, so this class never references one
specific enemy type's constants — only choose_target (how an enemy decides
where to go) stays genuinely per-subclass behavior.
"""

import math
import arcade

from shark import angle_difference, point_along_heading, rock_has_stuck
from tail_animation import beat_tail, make_swim_frames, swim_frame

from constants import (BACK_OUT_SPEED, ENEMY_SHARK_ACCELERATION, ENEMY_SHARK_ATTACK_COOLDOWN,
                       ENEMY_SHARK_CRUISE_SPEED, ENEMY_SHARK_DAMAGE,
                       ENEMY_SHARK_DECELERATION, ENEMY_SHARK_GIVE_UP_RADIUS,
                       ENEMY_SHARK_IDLE_SPEED, ENEMY_SHARK_KNOCKBACK_DISTANCE,
                       ENEMY_SHARK_KNOCKBACK_SPEED, ENEMY_SHARK_LENGTH,
                       ENEMY_SHARK_PATROL_DISTANCE, ENEMY_SHARK_PUSH_SPEED,
                       ENEMY_SHARK_RETREAT_TIME, ENEMY_SHARK_SMELL_RADIUS,
                       ENEMY_SHARK_TERRITORY, ENEMY_SHARK_TURN_RATE, FLOOR_Y, IMAGES,
                       SHARK_IMAGE, SHARK_IMAGE_FACES_LEFT, SHARK_TAIL_BEATS_CRUISE,
                       SHARK_TAIL_BEATS_IDLE)
from level import SURFACE_Y, WORLD_WIDTH


class Enemy(arcade.Sprite):
    """
    Base class for hostile creatures that threaten the player's shark
    Every tunable is passed in through the constructor so this class never
    references one specific enemy type's constants
    """

    # pylint: disable-next=too-many-arguments, too-many-positional-arguments
    def __init__(self, x, y, swim_frames, length, tail_beats,
                 idle_speed, cruise_speed, acceleration, deceleration, turn_rate,
                 attack_cooldown_duration, push_speed, knockback_distance, knockback_speed, damage):
        # swim_frames: (facing right, facing left) pictures of one tail beat, from
        # tail_animation.make_swim_frames
        # their hit box hugs the picture's outline needed so
        # the level's rock collision (built for player's shark) works the same way
        self.swim_frames = swim_frames
        super().__init__(swim_frames[0][0], center_x=x, center_y=y)

        self.length = length
        # the frames are only padded top and bottom
        self.scale = self.length / swim_frames[0][0].width
        self.tail_beats = tail_beats    # (beats per second drifting, beats per second cruising)
        self.tail_beat = 0.0            # how far through a tail beat it is 0 to 1

        self.heading = 0.0
        self.speed = 0.0
        self.facing_left = False
        self.target_angle = None

        # position, heading and picture direction at the start of the latest update,
        # so the level can undo a move or turn that went into rock
        self.previous = (x, y, self.heading, self.facing_left)

        # movement tuning: passed in so every subclass can tune its own feel
        # while sharing the same update() below
        self.idle_speed = idle_speed
        self.cruise_speed = cruise_speed
        self.acceleration = acceleration
        self.deceleration = deceleration
        self.turn_rate = turn_rate

        # getting unstuck (see check_if_stuck)
        self.stuck_time = 0.0           # seconds rock has kept it from getting anywhere
        self.back_out_time = 0.0        # seconds left backing away from rock, tail first

        # contact: biting, cooldown and knockback
        self.attack_cooldown_duration = attack_cooldown_duration
        self.attack_cooldown = 0.0
        self.push_speed = push_speed
        self.knockback_distance = knockback_distance
        self.knockback_speed = knockback_speed
        self.damage = damage

        self.knockback_remaining = 0.0
        self.knockback_dx = 0.0
        self.knockback_dy = 0.0

    def choose_target(self, player, delta_time):
        """
        Return (x, y, speed) to move toward this frame, or None to
        drift at idle_speed on the current heading. Subclasses implement this.
        """
        raise NotImplementedError

    def contact_damage(self):
        """Health to take from the player on contact"""
        return self.damage

    def on_bite(self):
        """Called right after this enemy bites the player, subclasses react to it"""

    def on_stuck(self):
        """Called when rock has this enemy stuck and it starts backing out, subclasses react to
        it (e.g. by picking somewhere else to go)"""

    def resolve_contact(self, player, delta_time):
        """Keep hit boxes from overlapping while touching, and bite if off cooldown"""
        self.attack_cooldown = max(0.0, self.attack_cooldown - delta_time)

        # check if there is a collision between the player and enemy
        if arcade.check_for_collision(self, player):
            # find the difference in the position x, y directions
            dx = player.center_x - self.center_x
            dy = player.center_y - self.center_y
            # compute the hypotenuse
            # "or 1.0" avoids dividing by zero if they're exactly stacked
            distance = math.hypot(dx, dy) or 1.0
            # unit vector from enemy to player
            direction_x, direction_y = dx / distance, dy / distance
            # nudge apart every frame they're still actually overlapping, until they're not
            step = self.push_speed * delta_time

            # push the player using magnitude * direction vector
            # player is pushed so hitboxes don't collide
            player.center_x += direction_x * step
            player.center_y += direction_y * step

            # if the cooldown timer is done
            if self.attack_cooldown <= 0.0:
                # player will take damage when colliding
                player.update_health(-self.contact_damage())
                # timer is reset to maximum duration
                self.attack_cooldown = self.attack_cooldown_duration
                # player is knocked back in direction of enemy hit
                self.knockback_dx, self.knockback_dy = direction_x, direction_y
                self.knockback_remaining = self.knockback_distance
                self.on_bite()

        # knockback timer is used so that it occurs over multiple frames
        # looks very choppy without it
        if self.knockback_remaining > 0:
            # don't overshoot what's left
            step = min(self.knockback_remaining, self.knockback_speed * delta_time)
            # knock back the player
            player.center_x += self.knockback_dx * step
            player.center_y += self.knockback_dy * step
            self.knockback_remaining -= step

    # called manually with (delta_time, player), not through arcade's sprite-list update() dispatch
    # pylint: disable-next=arguments-differ
    def update(self, delta_time, player):
        """Move this enemy one frame, delta_time is seconds since last frame"""
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)

        # choose target will target player if within smell radius
        target = self.choose_target(player, delta_time)
        if target is not None:
            target_x, target_y, target_speed = target
            self.target_angle = math.atan2(target_y - self.center_y, target_x - self.center_x)

            max_turn = self.turn_rate * delta_time   # most this enemy may turn this frame
            needed = angle_difference(self.heading, self.target_angle)
            self.heading += max(-max_turn, min(max_turn, needed))   # capped by max_turn
            self.heading = angle_difference(0.0, self.heading)   # wrap back into -pi..pi
        else:
            target_speed = self.idle_speed

        # accelerate up to target speed
        if self.speed < target_speed:
            self.speed = min(target_speed, self.speed + self.acceleration * delta_time)
        # decelerate
        else:
            self.speed = max(target_speed, self.speed - self.deceleration * delta_time)

        # move towards targetted position (tail first while backing away from rock)
        distance = self.speed * delta_time
        if self.back_out_time > 0:
            self.back_out_time -= delta_time
            distance = -BACK_OUT_SPEED * delta_time
        self.center_x += math.cos(self.heading) * distance
        self.center_y += math.sin(self.heading) * distance

        self._keep_in_bounds()
        self.tail_beat = beat_tail(self.tail_beat, self.speed, self.cruise_speed,
                                   self.tail_beats, delta_time)
        self.face_heading()

    def check_if_stuck(self, delta_time, hit_rock):
        """
        notice when rock has this enemy stuck and back it away from the rock tail first
        for half a body length
        Called every frame after the level has kept it out of rock
        hit_rock is True when rock stopped some of this frame's turn or move
        """
        if self.back_out_time > 0:
            return
        if rock_has_stuck(self, delta_time, hit_rock):
            self.back_out_time = self.length / 2 / BACK_OUT_SPEED
            self.on_stuck()

    def _keep_in_bounds(self):
        """Push this enemy back inside the world if it swam past an edge
        Logic taken from shark.py"""
        half = self.length / 2
        self.center_x = max(half, min(WORLD_WIDTH - half, self.center_x))

        reach = max(abs(math.sin(self.heading)) * half, self.length * 0.2)

        highest_point = self.center_y + reach
        if highest_point > SURFACE_Y:
            self.center_y -= highest_point - SURFACE_Y

        lowest_point = self.center_y - reach
        if lowest_point < FLOOR_Y:
            self.center_y += FLOOR_Y - lowest_point

    def face_heading(self):
        """Pick the right picture and rotate it to match the heading
        (public because the level calls it after undoing a turn into rock)
        picture is the swim frame for how far through the tail beat it is"""
        point_along_heading(self, swim_frame(self.swim_frames, self.tail_beat))


class EnemyShark(Enemy):
    """
    Patrols back and forth near where it spawned and chases the player who comes close
    After each bite it swims off for a moment before coming back for another pass, and it
    gives up when the player gets far enough away or leads it too far from home
    """

    def __init__(self, x, y):
        # the same picture and tail beat as the player's shark (make_swim_frames is cached,
        # so the frames are shared)
        # algo_detailed traces a hit box that hugs the outline
        picture = arcade.texture.default_texture_cache.load_or_get_texture(
            IMAGES / SHARK_IMAGE, hit_box_algorithm=arcade.hitbox.algo_detailed)
        swim_frames = make_swim_frames(picture, SHARK_IMAGE_FACES_LEFT)

        super().__init__(x, y, swim_frames, length=ENEMY_SHARK_LENGTH,
                         tail_beats=(SHARK_TAIL_BEATS_IDLE, SHARK_TAIL_BEATS_CRUISE),
                         idle_speed=ENEMY_SHARK_IDLE_SPEED,
                         cruise_speed=ENEMY_SHARK_CRUISE_SPEED,
                         acceleration=ENEMY_SHARK_ACCELERATION,
                         deceleration=ENEMY_SHARK_DECELERATION,
                         turn_rate=ENEMY_SHARK_TURN_RATE,
                         attack_cooldown_duration=ENEMY_SHARK_ATTACK_COOLDOWN,
                         push_speed=ENEMY_SHARK_PUSH_SPEED,
                         knockback_distance=ENEMY_SHARK_KNOCKBACK_DISTANCE,
                         knockback_speed=ENEMY_SHARK_KNOCKBACK_SPEED, damage=ENEMY_SHARK_DAMAGE)

        self.smell_radius = ENEMY_SHARK_SMELL_RADIUS    # distance that player is detected
        self.spawn_x, self.spawn_y = x, y               # spawn location

        # "patrol": back and forth near its spawn until it smells the player
        # "chase":  after the player until the player gets away or it's too far from home
        # "return": back home ignoring the player until it gets there
        self.mode = "patrol"
        # the two ends of its patrol, either side of its spawn
        # (if one is in rock, the shark turns back when it gets stuck there, see on_stuck)
        self.patrol_points = [(x - ENEMY_SHARK_PATROL_DISTANCE, y),
                              (x + ENEMY_SHARK_PATROL_DISTANCE, y)]
        self.patrol_index = 0    # which end it's heading for
        self.retreat_time = 0.0  # seconds left swimming off after a bite

    def on_bite(self):
        # swim off for a moment before coming back for another bite
        self.retreat_time = ENEMY_SHARK_RETREAT_TIME

    def on_stuck(self):
        # rock is in the way of the end of its patrol: turn back for the other end
        if self.mode == "patrol":
            self.patrol_index = 1 - self.patrol_index
        # rock is in the way home: stop trying and patrol from here
        elif self.mode == "return":
            self.mode = "patrol"

    def choose_target(self, player, delta_time):
        distance_to_player = math.dist(self.position, player.position)
        distance_from_home = math.dist(self.position, (self.spawn_x, self.spawn_y))

        # just bit the player: swim straight away from it for a moment
        if self.retreat_time > 0:
            self.retreat_time -= delta_time
            away = math.atan2(self.center_y - player.center_y, self.center_x - player.center_x)
            return (self.center_x + math.cos(away) * self.length * 2,
                    self.center_y + math.sin(away) * self.length * 2, self.cruise_speed)

        if self.mode == "chase" and (distance_to_player > ENEMY_SHARK_GIVE_UP_RADIUS
                                     or distance_from_home > ENEMY_SHARK_TERRITORY):
            self.mode = "return"     # the player got away or led it too far from home
        elif self.mode == "return" and distance_from_home < ENEMY_SHARK_PATROL_DISTANCE:
            self.mode = "patrol"     # home again
        elif self.mode == "patrol" and distance_to_player < self.smell_radius:
            self.mode = "chase"

        if self.mode == "chase":
            return player.center_x, player.center_y, self.cruise_speed

        if self.mode == "return":
            return self.spawn_x, self.spawn_y, self.idle_speed

        # patrolling: turn back once it reaches the end it was heading for
        patrol_x, patrol_y = self.patrol_points[self.patrol_index]
        if math.dist(self.position, (patrol_x, patrol_y)) < self.length / 2:
            self.patrol_index = 1 - self.patrol_index
            patrol_x, patrol_y = self.patrol_points[self.patrol_index]
        return patrol_x, patrol_y, self.idle_speed

    def contact_damage(self):
        return self.damage
