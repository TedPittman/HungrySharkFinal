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

from shark import TURN_AROUND_TRIES, angle_difference

from constants import (BACK_OUT_GIVE_UP, BACK_OUT_SPEED, BACK_OUT_TIME,
                       ENEMY_SHARK_ACCELERATION, ENEMY_SHARK_ATTACK_COOLDOWN,
                       ENEMY_SHARK_CORNER_SLOWDOWN,
                       ENEMY_SHARK_CRUISE_SPEED, ENEMY_SHARK_DAMAGE, ENEMY_SHARK_DECELERATION,
                       ENEMY_SHARK_HALF_WIDTH, ENEMY_SHARK_IDLE_SPEED,
                       ENEMY_SHARK_KNOCKBACK_DISTANCE, ENEMY_SHARK_KNOCKBACK_SPEED,
                       ENEMY_SHARK_LENGTH,
                       ENEMY_SHARK_LOST_SIGHT_TIME,
                       ENEMY_SHARK_PATROL_SPEED, ENEMY_SHARK_PUSH_SPEED,
                       ENEMY_SHARK_RETARGET_TIME,
                       ENEMY_SHARK_RETURN_SPEED, ENEMY_SHARK_SIGHT_STEP,
                       ENEMY_SHARK_TRAIL_SPACING, ENEMY_SHARK_TURN_RATE,
                       ENEMY_SHARK_WAYPOINT_RADIUS, FLOOR_Y, IMAGES,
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

        # the subclass picks where to go this frame (or None to drift)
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
PATROL = "patrol"   # swimming around its route
CHASE = "chase"     # swimming at the player, leaving a trail behind it
RETURN = "return"   # following its trail back to where it left the route


class EnemyShark(Enemy):
    """
    Swims around a patrol route from the map and chases the player when it's on screen and
    can see it

    While chasing it drops a trail of points (like the fish's debug trail). When it gives up
    it follows that trail back to the spot where it left the route, so it only ever swims
    through water it has already been through, then carries on around the route

    While chasing it swims straight at the player when a path as wide as its body is clear,
    and otherwise follows the player's own trail (Shark.trail) around corners

    It gives up the chase when it falls off screen (the player outswam it), or when it can
    neither see the player nor reach any point on the player's trail (rock or a
    shark_keep_out barrier in the way: invisible walls only sharks bump into and can't see
    through). There's no cooldown: if it sees the player again on the way home it attacks
    again

    If rock gets it stuck it backs out tail first and turns around, the same way the
    player's shark does, then carries on with whatever it was doing

    The game calls think() before update() to pick the state, and check_if_stuck() after
    the level has kept it out of rock
    """

    def __init__(self, route, corner):
        """route is a list of (x, y) corners, the shark starts at route[corner]"""
        x, y = route[corner]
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

        self.route = route

        self.state = PATROL
        self.state_time = 0.0       # seconds spent in the current state
        self.lost_sight_time = 0.0  # seconds in a row rock has hidden the player during a chase
        self.escape_time = None     # seconds since it started backing out of rock, or None
        self.turn_tries = 0         # turn-around attempts since it started backing out
        self.stuck_time = 0.0       # seconds in a row rock has held it nearly still
        self.trail = []             # points dropped since it left the route, oldest first
        self.next_corner = 0        # index in route of the corner it's swimming to
        self.chase_target = None    # what it swims at during a chase: the player, a point on
                                    # the player's trail, or None if it can reach neither
        self.retarget_time = 0.0    # seconds until it picks chase_target again
        self._place_at(corner)

    def _place_at(self, corner):
        """Put the shark on route[corner], facing the next corner, patrolling and calm"""
        self.center_x, self.center_y = self.route[corner]
        self.next_corner = (corner + 1) % len(self.route)
        next_x, next_y = self.route[self.next_corner]
        self.heading = math.atan2(next_y - self.center_y, next_x - self.center_x)
        self.face_heading()
        self.speed = 0.0
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)
        self.stuck_time = 0.0
        self.knockback_remaining = 0.0
        self.escape_time = None
        self.trail = []
        self._set_state(PATROL)

    def respawn(self, corner):
        """Put the shark back in at another corner of its route (used when stuck off screen)"""
        self._place_at(corner)

    def _set_state(self, state):
        self.state = state
        self.state_time = 0.0
        self.lost_sight_time = 0.0

    def _start_chase(self):
        # the trail starts where it leaves the route; if it was already heading home
        # (RETURN) the trail it has still leads back there, so keep adding to it
        if not self.trail:
            self.trail = [self.position]
        self.retarget_time = 0.0   # pick what to swim at straight away
        self._set_state(CHASE)

    def _pick_chase_target(self, player, level):
        """
        The player if a path as wide as the shark is clear to it, otherwise the newest point
        on the player's trail it has a clear path to, or None if there's neither
        """
        for point in [player.position] + player.trail[::-1]:
            if level.clear_path(self.position, point, ENEMY_SHARK_HALF_WIDTH,
                                ENEMY_SHARK_SIGHT_STEP, shark_barriers=True):
                return point
        return None

    def _give_up(self):
        """Stop chasing and head back along the trail"""
        self._set_state(RETURN if self.trail else PATROL)

    def _turn_back_along_trail(self):
        """Face the trail point it's heading home to, all at once instead of swinging round
        (only done off screen, where the player can't see it snap round)"""
        while len(self.trail) > 1 and math.dist(self.position,
                                                self.trail[-1]) < ENEMY_SHARK_WAYPOINT_RADIUS:
            self.trail.pop()
        trail_x, trail_y = self.trail[-1]
        self.heading = math.atan2(trail_y - self.center_y, trail_x - self.center_x)
        self.face_heading()

    def _drop_trail(self):
        """
        Add a trail point once it's ENEMY_SHARK_TRAIL_SPACING from the last one
        (same idea as the fish's debug trail)
        If it's back near an older point it swam a loop (circling the player): cut the loop
        out, so the way home skips it
        """
        last_x, last_y = self.trail[-1]
        if math.hypot(self.center_x - last_x, self.center_y - last_y) <= ENEMY_SHARK_TRAIL_SPACING:
            return
        for i, point in enumerate(self.trail[:-1]):
            if math.dist(point, self.position) <= ENEMY_SHARK_TRAIL_SPACING:
                del self.trail[i + 1:]
                break
        self.trail.append(self.position)

    def _can_chase(self, player, level, on_screen):
        """True if the shark is on screen and can see the player (no rock or barrier between)"""
        return on_screen and self._can_see(player, level)

    def _can_see(self, player, level):
        return level.clear_line(self.position, player.position, ENEMY_SHARK_SIGHT_STEP,
                                shark_barriers=True)

    def think(self, delta_time, player, level, on_screen, off_screen):
        """
        Pick this frame's state, called before update()
        on_screen: any part of the shark is in the player's view
        off_screen: it's out of view by at least ENEMY_SHARK_OFFSCREEN_MARGIN
        (the gap between the two keeps it from flickering between chasing and giving up)
        """
        self.state_time += delta_time

        if self.state == CHASE:
            self._drop_trail()

            # pick what to swim at a few times a second (each pick checks several paths)
            self.retarget_time -= delta_time
            if self.retarget_time <= 0.0:
                self.retarget_time = ENEMY_SHARK_RETARGET_TIME
                self.chase_target = self._pick_chase_target(player, level)

            # count how long it has neither seen the player nor had a way along its trail
            if self.chase_target is not None or self._can_see(player, level):
                self.lost_sight_time = 0.0
            else:
                self.lost_sight_time += delta_time

            if off_screen or self.lost_sight_time > ENEMY_SHARK_LOST_SIGHT_TIME:
                self._give_up()
                if off_screen:
                    self._turn_back_along_trail()
            return

        # PATROL or RETURN: attack as soon as it sees the player
        if self._can_chase(player, level, on_screen):
            self._start_chase()
            return

        if self.state == PATROL:
            # reached the corner: on to the next one, back to the first after the last
            if math.dist(self.position, self.route[self.next_corner]) < ENEMY_SHARK_WAYPOINT_RADIUS:
                self.next_corner = (self.next_corner + 1) % len(self.route)
        else:   # RETURN
            # reached the newest trail point: drop it and head for the one before
            if math.dist(self.position, self.trail[-1]) < ENEMY_SHARK_WAYPOINT_RADIUS:
                self.trail.pop()
            if not self.trail:
                # back where it left the route, which is on the way to next_corner
                self._set_state(PATROL)

    # called manually with (delta_time, player), like Enemy.update
    # pylint: disable-next=arguments-differ
    def update(self, delta_time, player):
        """Move one frame: backing out of rock if stuck, otherwise the normal Enemy.update"""
        if self.escape_time is None:
            super().update(delta_time, player)
            return

        # stuck: back out and turn around, the same as Shark._back_out
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)
        self.escape_time += delta_time
        self.speed = BACK_OUT_SPEED
        if self.escape_time >= BACK_OUT_TIME:
            # backed out far enough: turn around all at once instead of swinging round
            # (the level undoes the turn if it would still touch rock, so each frame tries a
            # heading a little further from straight around)
            offset = TURN_AROUND_TRIES[self.turn_tries % len(TURN_AROUND_TRIES)]
            self.turn_tries += 1
            self.heading = angle_difference(0.0, self.heading + math.pi + math.radians(offset))

        # tail first while backing out, then nose first along the new heading
        distance = self.speed * delta_time
        if self.escape_time < BACK_OUT_TIME:
            distance = -distance
        self.center_x += math.cos(self.heading) * distance
        self.center_y += math.sin(self.heading) * distance

        self._keep_in_bounds()
        self.face_heading()

    def check_if_stuck(self, delta_time, hit_rock):
        """
        Notice when rock has the shark stuck and start backing it out (same rule as the
        player's Shark.check_if_stuck)
        Called after the level has kept it out of rock, hit_rock is what that returned
        Returns True if it backed out but couldn't turn around within BACK_OUT_GIVE_UP
        """
        old_x, old_y, old_heading, _ = self.previous

        # backing out: done once it tried turning around and the level didn't undo the turn
        if self.escape_time is not None:
            if self.escape_time >= BACK_OUT_TIME and self.heading != old_heading:
                self.escape_time = None    # turned around: back to chasing, returning or patrol
            elif self.escape_time > BACK_OUT_GIVE_UP:
                self.escape_time = None    # couldn't turn around
                return True
            return False

        # stuck: rock is in the way and it covered only a small part of the distance its
        # speed should have taken it
        moved = math.dist((old_x, old_y), self.position)
        if hit_rock and moved < STUCK_FRACTION * self.speed * delta_time:
            self.stuck_time += delta_time
            if self.stuck_time >= STUCK_TIME:
                self.stuck_time = 0.0
                self.escape_time = 0.0     # start backing out next frame
                self.turn_tries = 0
        else:
            self.stuck_time = 0.0
        return False

    def _corner_speed(self, target_x, target_y, speed):
        """
        speed, slowed down the more it has to turn to face (target_x, target_y): full speed
        straight ahead, down to ENEMY_SHARK_CORNER_SLOWDOWN of it for a right angle or more
        Its turn rate doesn't change, so slower means a tighter turn that stays off the rock
        when following the player's trail around corners
        """
        needed = abs(angle_difference(self.heading,
                                      math.atan2(target_y - self.center_y,
                                                 target_x - self.center_x)))
        return speed * max(ENEMY_SHARK_CORNER_SLOWDOWN, math.cos(needed))

    def choose_target(self, player):
        if self.state == CHASE:
            # the player or a point on its trail; straight at the player if it can reach neither
            target_x, target_y = self.chase_target or player.position
            return target_x, target_y, self._corner_speed(target_x, target_y, self.cruise_speed)

        if self.state == RETURN:
            trail_x, trail_y = self.trail[-1]
            return trail_x, trail_y, self._corner_speed(trail_x, trail_y, ENEMY_SHARK_RETURN_SPEED)

        corner_x, corner_y = self.route[self.next_corner]
        return corner_x, corner_y, ENEMY_SHARK_PATROL_SPEED
