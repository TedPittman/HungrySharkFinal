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
import arcade

from shark import angle_difference

from constants import (ENEMY_SHARK_ACCELERATION, ENEMY_SHARK_ATTACK_COOLDOWN,
                       ENEMY_SHARK_CRUISE_SPEED, ENEMY_SHARK_DAMAGE, ENEMY_SHARK_DECELERATION,
                       ENEMY_SHARK_IDLE_SPEED, ENEMY_SHARK_KNOCKBACK_DISTANCE,
                       ENEMY_SHARK_KNOCKBACK_SPEED, ENEMY_SHARK_LENGTH, ENEMY_SHARK_PUSH_SPEED,
                       ENEMY_SHARK_TURN_RATE, ENEMY_SHARK_SMELL_RADIUS, FLOOR_Y, IMAGES,
                       SHARK_IMAGE, SHARK_IMAGE_FACES_LEFT, WORLD_WIDTH)
from level import SURFACE_Y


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


class EnemyShark(Enemy):
    """Chases and bites the player when in range, drifting back to its spawn otherwise"""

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

    def choose_target(self, player):
        distance_to_player = math.hypot(player.center_x - self.center_x,
                                        player.center_y - self.center_y)

        if distance_to_player < self.smell_radius:
            return player.center_x, player.center_y, self.cruise_speed   # chase

        return self.spawn_x, self.spawn_y, self.idle_speed   # drift back toward spawn

    def contact_damage(self):
        return self.damage
