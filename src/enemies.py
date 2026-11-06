import math
import arcade

from shark import angle_difference

from constants import (ENEMY_SHARK_ACCELERATION, ENEMY_SHARK_CRUISE_SPEED, ENEMY_SHARK_DAMAGE,
                       ENEMY_SHARK_DECELERATION, ENEMY_SHARK_IDLE_SPEED, SHARK_IMAGE,
                       ENEMY_SHARK_LENGTH, ENEMY_SHARK_TURN_RATE, FLOOR_Y, IMAGES,
                       SHARK_IMAGE_FACES_LEFT, SURFACE_Y, WORLD_WIDTH)     

class Enemy(arcade.Sprite):
    """Base class for hostile creatures that threaten the player's shark."""

    def __init__(self, x, y, picture, length, faces_left, turn_rate, 
                 idle_speed, cruise_speed, acceleration, deceleration):
        
        texture = arcade.texture.default_texture_cache.load_or_get_texture(
            picture, hit_box_algorithm=arcade.hitbox.algo_detailed)

        facing_right = texture.flip_left_right() if faces_left else texture

        super().__init__(facing_right, center_x=x, center_y=y)

        self.heading = 0.0
        self.speed = 0.0
        self.facing_left = False

        # track previous position so that the level can undo a move if shark swims into rock
        self.previous = (x, y, self.heading, self.facing_left)

        self.turn_rate = turn_rate
        self.idle_speed = idle_speed
        self.cruise_speed = cruise_speed
        self.acceleration = acceleration
        self.deceleration = deceleration

    def choose_target(self, player):
        """Return (x, y) this enemy wants to move toward this frame. Subclasses implement."""
        raise NotImplementedError

    def contact_damage(self):
        """Health to take from the player on contact. Subclasses implement."""
        raise NotImplementedError

    def update(self, delta_time, player):
        """Move this enemy one frame, delta_time is seconds since last frame"""
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)

        target = self.choose_target(player)
        if target is not None:
            target_x, target_y = target
            self.target_angle = math.atan2(target_y - self.center_y, target_x - self.center_x)

            max_turn = self.turn_rate * delta_time
            needed = angle_difference(self.heading, self.target_angle)
            self.heading += max(-max_turn, min(max_turn, needed))
            self.heading = angle_difference(0.0, self.heading)
            target_speed = self.cruise_speed
        else:
            target_speed = self.idle_speed

        if self.speed < target_speed:
            self.speed = min(target_speed, self.speed + self.acceleration * delta_time)
        else:
            self.speed = max(target_speed, self.speed - self.deceleration * delta_time)

        self.center_x += math.cos(self.heading) * self.speed * delta_time
        self.center_y += math.sin(self.heading) * self.speed * delta_time

        self._keep_in_bounds()
        self.face_heading()

    def _keep_in_bounds(self):
        """Push this enemy back inside the world if it swam past an edge"""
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
        (public because the level calls it after undoing a turn into rock)"""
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
    def __init__(self, x, y):        
        super().__init__(x, y, picture = IMAGES / SHARK_IMAGE, length = ENEMY_SHARK_LENGTH, faces_left = SHARK_IMAGE_FACES_LEFT,
                         turn_rate = ENEMY_SHARK_TURN_RATE, idle_speed = ENEMY_SHARK_IDLE_SPEED, cruise_speed=ENEMY_SHARK_CRUISE_SPEED,
                         acceleration = ENEMY_SHARK_ACCELERATION, deceleration = ENEMY_SHARK_DECELERATION)

    def choose_target(self, player):
        return player.center_x, player.center_y   # always chases player

    def contact_damage(self):
        return ENEMY_SHARK_DAMAGE