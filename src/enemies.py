"""
Enemy creatures that threaten the player's shark

Enemy is the shared base: movement (turning, accelerating, staying in bounds,
facing the right way), staying separated from the player on contact, and
biting with a cooldown and a multi-frame knockback. Every tunable value is
passed in through the constructor, so this class never references one
specific enemy type's constants — only choose_target (how an enemy decides
where to go) stays genuinely per-subclass behavior.
"""

import math
import random
import arcade

from shark import angle_difference

from constants import (ENEMY_SHARK_ACCELERATION, ENEMY_SHARK_ATTACK_COOLDOWN,
                       ENEMY_SHARK_CRUISE_SPEED, ENEMY_SHARK_DAMAGE, ENEMY_SHARK_DECELERATION,
                       ENEMY_SHARK_DETOUR_TIME, ENEMY_SHARK_GIVE_UP_RADIUS,
                       ENEMY_SHARK_IDLE_SPEED, ENEMY_SHARK_KNOCKBACK_DISTANCE,
                       ENEMY_SHARK_KNOCKBACK_SPEED, ENEMY_SHARK_LENGTH,
                       ENEMY_SHARK_LOST_SIGHT_TIME, ENEMY_SHARK_MAX_CHASE_TIME,
                       ENEMY_SHARK_PUSH_SPEED, ENEMY_SHARK_REARM_TIME, ENEMY_SHARK_SIGHT_STEP,
                       ENEMY_SHARK_SMELL_RADIUS, ENEMY_SHARK_TURN_RATE, FLOOR_Y, IMAGES,
                       SHARK_IMAGE, SHARK_IMAGE_FACES_LEFT, STUCK_FRACTION, STUCK_TIME)
from level import SURFACE_Y, WORLD_WIDTH


class Enemy(arcade.Sprite):
    """
    Base class for hostile creatures that threaten the player's shark
    Every tunable is passed in through the constructor so this class never
    references one specific enemy type's constants
    """

    # pylint: disable-next=too-many-arguments, too-many-positional-arguments
    def __init__(self, x, y, picture, length, faces_left,
                 idle_speed, cruise_speed, acceleration, deceleration, turn_rate,
                 attack_cooldown_duration, push_speed, knockback_distance, knockback_speed, damage):
        # algo_detailed traces a hit box that hugs the picture's outline, needed so the
        # level's rock collision (built for the player's shark) works the same way here
        texture = arcade.texture.default_texture_cache.load_or_get_texture(
            picture, hit_box_algorithm=arcade.hitbox.algo_detailed)

        # flips the image if facing to the right
        facing_right = texture.flip_left_right() if faces_left else texture
        super().__init__(facing_right, center_x=x, center_y=y)

        # save copies of both textures
        self.facing_textures = (facing_right, facing_right.flip_top_bottom())
        self.length = length
        self.scale = self.length / facing_right.width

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

    def choose_target(self, player):
        """
        Return (x, y, speed) to move toward this frame, or None to
        drift at idle_speed on the current heading. Subclasses implement this.
        """
        raise NotImplementedError

    def contact_damage(self):
        """Health to take from the player on contact"""
        return self.damage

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
        target = self.choose_target(player)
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

        # move towards targetted position
        self.center_x += math.cos(self.heading) * self.speed * delta_time
        self.center_y += math.sin(self.heading) * self.speed * delta_time

        self._keep_in_bounds()
        self.face_heading()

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
        Logic taken from shark.py"""

        horizontal = math.cos(self.heading)

        if horizontal < -0.2:
            self.facing_left = True
        elif horizontal > 0.2:
            self.facing_left = False

        texture = self.facing_textures[self.facing_left]
        if texture is not self.texture:
            self.texture = texture
            self.sync_hit_box_to_texture()

        self.angle = -math.degrees(self.heading)


# what an EnemyShark is doing (EnemyShark.state)
PATROL = "patrol"   # drifting back to its spawn point
CHASE = "chase"     # swimming at the player
DETOUR = "detour"   # stuck on rock where the player can see it, swimming away from the rock


class EnemyShark(Enemy):
    """
    Patrols near its spawn point and chases the player when it can smell and see it

    It gives up the chase when the player gets far enough away, hides behind rock or the
    chase goes on too long. After giving up it won't chase again until the player has left
    its smell radius (or ENEMY_SHARK_REARM_TIME passes), so it can be shaken off

    The game calls think() before update() to pick the state, and check_if_stuck() after
    the level has kept it out of rock
    """

    def __init__(self, x, y):
        super().__init__(x, y, picture=IMAGES / SHARK_IMAGE, length=ENEMY_SHARK_LENGTH,
                         faces_left=SHARK_IMAGE_FACES_LEFT, idle_speed=ENEMY_SHARK_IDLE_SPEED,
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

        self.state = PATROL
        self.state_time = 0.0       # seconds spent in the current state
        self.lost_sight_time = 0.0  # seconds in a row rock has hidden the player during a chase
        self.armed = True           # False after giving up, until it may chase again
        self.rearm_time = 0.0       # seconds left until it re-arms even with the player near
        self.detour_heading = 0.0   # heading to swim away from rock on during a DETOUR
        self.stuck_time = 0.0       # seconds in a row rock has held it nearly still

    def respawn(self, x, y):
        """Put the shark back in at a new spawn point, patrolling and calm"""
        self.center_x, self.center_y = x, y
        self.spawn_x, self.spawn_y = x, y
        self.speed = 0.0
        self.previous = (x, y, self.heading, self.facing_left)
        self.stuck_time = 0.0
        self.knockback_remaining = 0.0
        self._set_state(PATROL)

    def _set_state(self, state):
        self.state = state
        self.state_time = 0.0
        self.lost_sight_time = 0.0

    def _give_up(self):
        """Stop chasing, and don't chase again until re-armed"""
        self._set_state(PATROL)
        self.armed = False
        self.rearm_time = ENEMY_SHARK_REARM_TIME

    def think(self, delta_time, player, level):
        """Pick this frame's state, called before update()"""
        self.state_time += delta_time
        distance = math.dist(self.position, player.position)

        if self.state == CHASE:
            # rock between them: count how long the player has been hidden
            if level.clear_line(self.position, player.position, ENEMY_SHARK_SIGHT_STEP):
                self.lost_sight_time = 0.0
            else:
                self.lost_sight_time += delta_time

            if (distance > ENEMY_SHARK_GIVE_UP_RADIUS
                    or self.state_time > ENEMY_SHARK_MAX_CHASE_TIME
                    or self.lost_sight_time > ENEMY_SHARK_LOST_SIGHT_TIME):
                self._give_up()

        elif self.state == DETOUR:
            if self.state_time > ENEMY_SHARK_DETOUR_TIME:
                self._give_up()

        else:   # PATROL
            if not self.armed:
                # re-arm once the player has left, or after a while anyway
                self.rearm_time -= delta_time
                if distance > self.smell_radius or self.rearm_time <= 0.0:
                    self.armed = True
            # only start a chase it can see, so it doesn't charge into rock
            elif (distance < self.smell_radius and
                  level.clear_line(self.position, player.position, ENEMY_SHARK_SIGHT_STEP)):
                self._set_state(CHASE)

    def check_if_stuck(self, delta_time, hit_rock):
        """
        True once rock has held the shark nearly still for STUCK_TIME seconds
        (same rule as the player's Shark.check_if_stuck)
        Called after the level has kept it out of rock, hit_rock is what that returned
        """
        old_x, old_y, _, _ = self.previous
        moved = math.dist((old_x, old_y), self.position)
        if hit_rock and moved < STUCK_FRACTION * self.speed * delta_time:
            self.stuck_time += delta_time
        else:
            self.stuck_time = 0.0

        if self.stuck_time >= STUCK_TIME:
            self.stuck_time = 0.0
            return True
        return False

    def start_detour(self):
        """Turn away from the rock it's stuck on (roughly back the way it came) and swim off"""
        self.detour_heading = self.heading + math.pi + random.uniform(-0.6, 0.6)
        self._set_state(DETOUR)

    def choose_target(self, player):
        if self.state == CHASE:
            return player.center_x, player.center_y, self.cruise_speed

        if self.state == DETOUR:
            # a point far off along the detour heading
            return (self.center_x + math.cos(self.detour_heading) * 1000,
                    self.center_y + math.sin(self.detour_heading) * 1000,
                    self.cruise_speed / 2)

        return self.spawn_x, self.spawn_y, self.idle_speed   # drift back toward spawn

    def contact_damage(self):
        return self.damage
