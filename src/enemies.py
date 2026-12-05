"""
Enemy sharks that patrol the map and chase the player's shark
"""

import math
import arcade

from shark import Shark, angle_difference, point_along_heading
from tail_animation import beat_tail, make_swim_frames, swim_frame

from constants import (BACK_OUT_GIVE_UP, BACK_OUT_TIME, ENEMY_SHARK_ACCELERATION,
                       ENEMY_SHARK_ATTACK_COOLDOWN, ENEMY_SHARK_BITE_RECOIL,
                       ENEMY_SHARK_CORNER_SLOWDOWN, ENEMY_SHARK_CRUISE_SPEED, ENEMY_SHARK_DAMAGE,
                       ENEMY_SHARK_DECELERATION, ENEMY_SHARK_HALF_WIDTH,
                       ENEMY_SHARK_KNOCKBACK_DISTANCE, ENEMY_SHARK_KNOCKBACK_SPEED,
                       ENEMY_SHARK_LENGTH, ENEMY_SHARK_LOST_SIGHT_TIME, ENEMY_SHARK_LUNGE_AIM,
                       ENEMY_SHARK_LUNGE_COOLDOWN, ENEMY_SHARK_LUNGE_RANGE,
                       ENEMY_SHARK_LUNGE_SPEED, ENEMY_SHARK_LUNGE_TIME, ENEMY_SHARK_LUNGE_WINDUP,
                       ENEMY_SHARK_LUNGE_WINDUP_SLOWDOWN, ENEMY_SHARK_PATROL_SPEED,
                       ENEMY_SHARK_PUSH_SPEED, ENEMY_SHARK_RETARGET_TIME,
                       ENEMY_SHARK_RETURN_SPEED, ENEMY_SHARK_SIGHT_STEP,
                       ENEMY_SHARK_TRAIL_SPACING, ENEMY_SHARK_TURN_RATE,
                       ENEMY_SHARK_WAYPOINT_RADIUS, FLOOR_Y, IMAGES, SHARK_IMAGE,
                       SHARK_IMAGE_FACES_LEFT, SHARK_TAIL_BEATS_CRUISE, SHARK_TAIL_BEATS_IDLE)
from level import WORLD_WIDTH

# enemy shark states
PATROL = "patrol"   # swimming around its route
CHASE = "chase"     # swimming at the player, leaving a trail behind it
RETURN = "return"   # following its trail back to where it left the route

# attacking states
WINDUP = "windup"   # slowing down for a moment: the warning that a lunge is coming
LUNGE = "lunge"     # the burst of speed


class EnemyShark(arcade.Sprite):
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

    Close to a player it's facing, it slows down for a moment (the warning) then lunges.
    A bite makes it recoil (its speed drops at once, then builds back up), and it can't bite
    again for ENEMY_SHARK_ATTACK_COOLDOWN, so the player can get away instead of being pinned

    If rock gets it stuck it backs out tail first and turns around, the same way the
    player's shark does, then carries on with whatever it was doing

    The game calls think() before update() to pick the state, and check_if_stuck() after
    the level has kept it out of rock
    """

    def __init__(self, route, corner):
        """route is a list of (x, y) corners, the shark starts at route[corner]"""
        # the same picture and tail beat as the player's shark: one whole tail beat of
        # (facing right, facing left) pictures (make_swim_frames is cached, so they're shared)
        # algo_detailed traces a hit box that hugs the outline, needed so the level's rock
        # collision works the same way as it does for the player
        picture = arcade.texture.default_texture_cache.load_or_get_texture(
            IMAGES / SHARK_IMAGE, hit_box_algorithm=arcade.hitbox.algo_detailed)
        self.swim_frames = make_swim_frames(picture, SHARK_IMAGE_FACES_LEFT)
        x, y = route[corner]
        super().__init__(self.swim_frames[0][0], center_x=x, center_y=y)
        # the frames are only padded top and bottom, so their width is the shark's length
        self.scale = ENEMY_SHARK_LENGTH / self.swim_frames[0][0].width
        self.tail_beat = 0.0            # how far through a tail beat it is, 0 to 1

        self.heading = 0.0
        self.speed = 0.0
        self.facing_left = False
        # position, heading and picture direction at the start of the latest update,
        # so the level can undo a move or turn that went into rock
        self.previous = (x, y, self.heading, self.facing_left)

        # biting and knocking the player back
        self.attack_cooldown = 0.0      # seconds until it can bite again
        self.knockback_remaining = 0.0  # how much further to push the player after a bite
        self.knockback_direction = (0.0, 0.0)   # which way to push it (x, y)

        self.route = route

        self.state = PATROL
        self.state_time = 0.0       # seconds spent in the current state
        self.calm_time = 0.0        # seconds since it last chased the player (or respawned)
        self.lost_sight_time = 0.0  # seconds in a row rock has hidden the player during a chase
        self.airborne = False       # True while out of the water
        self.escape_time = None     # seconds since it started backing out of rock, or None
        self.turn_tries = 0         # turn-around attempts since it started backing out
        self.stuck_time = 0.0       # seconds in a row rock has held it nearly still
        self.trail = []             # keeps a trail so it can backtrack to patrol route
        self.next_corner = 0        # index in route of the corner it's swimming to
        self.chase_target = None    # what it swims at during a chase: the player, a point on
                                    # the player's trail, or None if it can reach neither
        self.targeting_player = False   # True when chase_target is the player itself
        self.retarget_time = 0.0    # seconds until it picks chase_target again
        self.lunge = None           # None, WINDUP or LUNGE
        self.lunge_time = 0.0       # seconds into the current lunge phase
        self.lunge_cooldown = 0.0   # seconds until it may lunge again
        self.mine_hits = 0          # mines it has swum into (ENEMY_SHARK_MINE_HITS kills it)
        self.respawn(corner)

    def respawn(self, corner):
        """
        Put the shark on route[corner], facing the next corner, patrolling and calm
        Used when it's first spawns, and to put a shark that's stuck off screen back on its route
        """
        self.center_x, self.center_y = self.route[corner]
        self.next_corner = (corner + 1) % len(self.route)
        next_x, next_y = self.route[self.next_corner]
        self.heading = math.atan2(next_y - self.center_y, next_x - self.center_x)
        self.face_heading()

        # reset these variables when respawning
        self.speed = 0.0
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left) 
        self.knockback_remaining = 0.0
        self.stuck_time = 0.0
        self.escape_time = None
        self.airborne = False
        self.trail = []
        self.calm_time = 0.0
        self.set_state(PATROL)          # spawns on patrol

    def set_state(self, state):
        self.state = state              # state determine its target and behavior
        self.state_time = 0.0           # time in current state
        self.lost_sight_time = 0.0      # when chasing and can no longer see player
        self.lunge = None               # resets the lunge

    def start_chase(self):
        """The trail starts where it leaves the route; if it was already heading home
        (state: RETURN) then the trail it has still leads back there, so keep adding to it"""
        if not self.trail:
            self.trail = [self.position]
        self.retarget_time = 0.0   # pick what to swim at straight away
        self.set_state(CHASE)

    def pick_chase_target(self, player, level):
        """Choose the player if a wide path enough path is clear to it,
        otherwise the newest point on the player's trail with a wide clear path, 
        otherwise the newest with at least a clear center line, 
        or None if there's none of those
        """
        self.targeting_player = False
        if level.clear_path(self.position, player.position, ENEMY_SHARK_HALF_WIDTH,
                            ENEMY_SHARK_SIGHT_STEP, shark_barriers=True):
            self.targeting_player = True
            return player.position
        for point in reversed(player.trail):
            if level.clear_path(self.position, point, ENEMY_SHARK_HALF_WIDTH,
                                ENEMY_SHARK_SIGHT_STEP, shark_barriers=True):
                return point
        # nothing with room to spare: a narrower way along the trail still beats swimming
        # straight at the player through rock
        for point in reversed(player.trail):
            if level.clear_line(self.position, point, ENEMY_SHARK_SIGHT_STEP,
                                shark_barriers=True):
                return point
        return None

    def give_up(self):
        """Stop chasing and head back along the trail"""
        self.set_state(RETURN if self.trail else PATROL)

    def turn_back_along_trail(self):
        """Face the trail point it's heading home to, all at once instead of swinging round
        (only done off screen, where the player can't see it snap round)"""
        while len(self.trail) > 1 and math.dist(self.position,
                                                self.trail[-1]) < ENEMY_SHARK_WAYPOINT_RADIUS:
            self.trail.pop()
        trail_x, trail_y = self.trail[-1]
        self.heading = math.atan2(trail_y - self.center_y, trail_x - self.center_x)
        self.face_heading()

    def drop_trail(self):
        """Add a trail point once it's 60 pixels from the last one. If it swam a loop,
        cut the loop out so it skips it on the way home."""
        last_x, last_y = self.trail[-1]
        if math.hypot(self.center_x - last_x, self.center_y - last_y) <= ENEMY_SHARK_TRAIL_SPACING:
            return
        for i, point in enumerate(self.trail[:-1]):
            if math.dist(point, self.position) <= ENEMY_SHARK_TRAIL_SPACING:
                del self.trail[i + 1:]
                break
        self.trail.append(self.position)

    def can_chase(self, player, level, on_screen):
        """True if the shark is on screen and can see the player (no rock or barrier between)"""
        return on_screen and self.can_see(player, level)

    def can_see(self, player, level):
        return level.clear_line(self.position, player.position, ENEMY_SHARK_SIGHT_STEP,
                                shark_barriers=True)

    def update_lunge(self, delta_time, player):
        """Start, time and end a lunge (called each frame of a chase)"""
        self.lunge_time += delta_time
        if self.lunge == WINDUP and self.lunge_time >= ENEMY_SHARK_LUNGE_WINDUP:
            self.lunge, self.lunge_time = LUNGE, 0.0
            self.speed = ENEMY_SHARK_LUNGE_SPEED   # a burst, not a gradual speed-up
        elif self.lunge == LUNGE and self.lunge_time >= ENEMY_SHARK_LUNGE_TIME:
            self.lunge = None
            self.lunge_cooldown = ENEMY_SHARK_LUNGE_COOLDOWN
        elif self.lunge is None and self.lunge_cooldown <= 0.0:
            # only at a close player it's already facing, with a clear path (chase_target is
            # the player itself only when a path as wide as the shark is clear)
            to_player = math.atan2(player.center_y - self.center_y,
                                   player.center_x - self.center_x)
            if (self.targeting_player
                    and math.dist(self.position, player.position) < ENEMY_SHARK_LUNGE_RANGE
                    and abs(angle_difference(self.heading, to_player)) < ENEMY_SHARK_LUNGE_AIM):
                self.lunge, self.lunge_time = WINDUP, 0.0

    def resolve_contact(self, player, delta_time):
        """
        Keep hit boxes from overlapping while touching the player, and bite if off cooldown
        (ENEMY_SHARK_ATTACK_COOLDOWN, which is what stops it pinning the player)
        Returns True on the frame it bites
        """
        bit = False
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
            step = ENEMY_SHARK_PUSH_SPEED * delta_time

            # push the player using magnitude * direction vector
            # player is pushed so hitboxes don't collide
            player.center_x += direction_x * step
            player.center_y += direction_y * step

            # if the cooldown timer is done
            if self.attack_cooldown <= 0.0:
                # player will take damage when colliding
                player.update_health(-ENEMY_SHARK_DAMAGE)
                # timer is reset to maximum duration
                self.attack_cooldown = ENEMY_SHARK_ATTACK_COOLDOWN
                # player is knocked back in direction of enemy hit
                self.knockback_direction = (direction_x, direction_y)
                self.knockback_remaining = ENEMY_SHARK_KNOCKBACK_DISTANCE
                bit = True
                # recoil: its speed drops the moment it bites (not gradually like its normal
                # braking), then builds back up as usual. A bite also ends a lunge
                self.speed = min(self.speed, ENEMY_SHARK_CRUISE_SPEED * ENEMY_SHARK_BITE_RECOIL)
                self.lunge = None
                self.lunge_cooldown = ENEMY_SHARK_LUNGE_COOLDOWN

        # knockback timer is used so that it occurs over multiple frames
        # looks very choppy without it
        if self.knockback_remaining > 0:
            # don't overshoot what's left
            step = min(self.knockback_remaining, ENEMY_SHARK_KNOCKBACK_SPEED * delta_time)
            # knock back the player
            push_x, push_y = self.knockback_direction
            player.center_x += push_x * step
            player.center_y += push_y * step
            self.knockback_remaining -= step
        return bit

    def think(self, delta_time, player, level, on_screen, off_screen):
        """
        Pick this frame's state, called before update
        on_screen: any part of the shark is in the player's view
        off_screen: it's out of view by at least ENEMY_SHARK_OFFSCREEN_MARGIN
        there is a gap between the two keeps it from flickering between chasing and giving up
        """
        self.state_time += delta_time
        self.calm_time = 0.0 if self.state == CHASE else self.calm_time + delta_time

        self.lunge_cooldown = max(0.0, self.lunge_cooldown - delta_time)

        if self.state == CHASE:
            self.drop_trail()

            # pick what to swim at a few times a second (each pick checks several paths)
            self.retarget_time -= delta_time
            if self.retarget_time <= 0.0:
                self.retarget_time = ENEMY_SHARK_RETARGET_TIME
                self.chase_target = self.pick_chase_target(player, level)

            # count how long it has neither seen the player nor had a way along its trail
            if self.chase_target is not None or self.can_see(player, level):
                self.lost_sight_time = 0.0
            else:
                self.lost_sight_time += delta_time

            if off_screen or self.lost_sight_time > ENEMY_SHARK_LOST_SIGHT_TIME:
                self.give_up()
                if off_screen:
                    self.turn_back_along_trail()
                return

            self.update_lunge(delta_time, player)
            return

        # PATROL or RETURN: attack as soon as it sees the player
        if self.can_chase(player, level, on_screen):
            self.start_chase()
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
                self.set_state(PATROL)

    # called with (delta_time, player), not through arcade's sprite-list update()
    # pylint: disable-next=arguments-differ
    def update(self, delta_time, player):
        """
        Move one frame, delta_time is seconds since last frame: flying through the air if it
        jumped, backing out of rock if stuck, otherwise swimming at whatever choose_target picks
        """
        self.previous = (self.center_x, self.center_y, self.heading, self.facing_left)
        if self.airborne:
            self.fly(delta_time)
        elif self.escape_time is not None:
            self.back_out(delta_time)
        else:
            self.swim(delta_time, player)
        self._keep_in_bounds()
        # the tail beats faster the faster it swims
        self.tail_beat = beat_tail(self.tail_beat, self.speed, ENEMY_SHARK_CRUISE_SPEED,
                                   (SHARK_TAIL_BEATS_IDLE, SHARK_TAIL_BEATS_CRUISE), delta_time)
        self.face_heading()

    def swim(self, delta_time, player):
        """Turn toward this frame's target (as fast as its turn rate allows), speed up or slow
        down toward the target's speed, and move along the heading"""
        target_x, target_y, target_speed = self.choose_target(player)
        target_angle = math.atan2(target_y - self.center_y, target_x - self.center_x)
        max_turn = ENEMY_SHARK_TURN_RATE * delta_time   # most it may turn this frame
        needed = angle_difference(self.heading, target_angle)
        self.heading += max(-max_turn, min(max_turn, needed))
        self.heading = angle_difference(0.0, self.heading)   # wrap back into -pi..pi

        if self.speed < target_speed:
            self.speed = min(target_speed, self.speed + ENEMY_SHARK_ACCELERATION * delta_time)
        else:
            self.speed = max(target_speed, self.speed - ENEMY_SHARK_DECELERATION * delta_time)

        self.center_x += math.cos(self.heading) * self.speed * delta_time
        self.center_y += math.sin(self.heading) * self.speed * delta_time

    def back_out(self, delta_time):
        """Stuck: back out and turn around with the player's shark's own rule (Shark._back_out),
        moving tail first until it turns, then nose first along the new heading"""
        Shark._back_out(self, delta_time)   # pylint: disable=protected-access
        distance = self.speed * delta_time
        if self.escape_time < BACK_OUT_TIME:
            distance = -distance
        self.center_x += math.cos(self.heading) * distance
        self.center_y += math.sin(self.heading) * distance

    def fly(self, delta_time):
        """
        Out of the water: it can't steer and gravity bends its path into an arc, the same as
        Shark._fly, and the nose follows the arc
        """
        Shark._fly(self, delta_time)   # pylint: disable=protected-access
        self.center_x += math.cos(self.heading) * self.speed * delta_time
        self.center_y += math.sin(self.heading) * self.speed * delta_time


    def check_if_stuck(self, delta_time, hit_rock):
        """
        Notice when rock has the shark stuck and start backing it out, with the player's
        shark's own rule (Shark.check_if_stuck)
        Returns True if it backed out but couldn't turn around within BACK_OUT_GIVE_UP
        (Shark's version doesn't say, so that's worked out here)
        """
        turned = self.heading != self.previous[2]
        gave_up = (self.escape_time is not None and self.escape_time > BACK_OUT_GIVE_UP
                   and not (self.escape_time >= BACK_OUT_TIME and turned))
        Shark.check_if_stuck(self, delta_time, hit_rock)
        return gave_up

    def corner_speed(self, target_x, target_y, speed):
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
            if self.lunge == WINDUP:   # the warning: slow down, still facing the player
                return (player.center_x, player.center_y,
                        ENEMY_SHARK_CRUISE_SPEED * ENEMY_SHARK_LUNGE_WINDUP_SLOWDOWN)
            if self.lunge == LUNGE:
                return player.center_x, player.center_y, ENEMY_SHARK_LUNGE_SPEED
            # the player or a point on its trail; straight at the player if it can reach neither
            # (the player moves every frame, so aim at where it is now, not where it was picked)
            if self.targeting_player or self.chase_target is None:
                target_x, target_y = player.position
            else:
                target_x, target_y = self.chase_target
            speed = self.corner_speed(target_x, target_y, ENEMY_SHARK_CRUISE_SPEED)
            return target_x, target_y, speed

        if self.state == RETURN:
            trail_x, trail_y = self.trail[-1]
            return trail_x, trail_y, self.corner_speed(trail_x, trail_y, ENEMY_SHARK_RETURN_SPEED)

        corner_x, corner_y = self.route[self.next_corner]
        return corner_x, corner_y, ENEMY_SHARK_PATROL_SPEED

    def _keep_in_bounds(self):
        """Push the shark back inside the world if it swam past the sides or the sea floor
        (not the surface: enemy sharks leap out of the water like the player's shark)
        Logic taken from shark.py"""
        half = ENEMY_SHARK_LENGTH / 2
        self.center_x = max(half, min(WORLD_WIDTH - half, self.center_x))

        reach = max(abs(math.sin(self.heading)) * half, ENEMY_SHARK_LENGTH * 0.2)

        lowest_point = self.center_y - reach
        if lowest_point < FLOOR_Y:
            self.center_y += FLOOR_Y - lowest_point

    def face_heading(self):
        """Pick the swim frame for how far through its tail beat it is, facing the right way,
        and rotate it to match the heading (shark.point_along_heading)
        (public because the level calls it after undoing a turn into rock)"""
        point_along_heading(self, swim_frame(self.swim_frames, self.tail_beat))

    # leaping out of the water or falling back in: the player's shark's own rule
    cross_surface = Shark.cross_surface