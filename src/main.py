"""
Hungry Shark

Swim around the ocean eating fish and seagulls to stay alive as long as you can, while
the enemy shark hunts you and mines wait in the deep

Run with uv run src/main.py or python src/main.py

Controls
    Mouse                 the shark swims toward the cursor
    WASD / arrow keys     steer with the keyboard instead
    Left click / Space    boost
    Esc                   back to the main menu

Opens maximized. Set MAXIMIZED = False in constants.py for a 1280 x 720 window

Screens: main menu -> game -> game over (type your name) -> leaderboard
The menus are in menus.py and scores saved by leaderboard.py
"""

import math
import random
import arcade   # window, sprites, camera, input, text
from arcade.particles import EmitBurst, Emitter, FadeParticle

from constants import (CAMERA_SMOOTHING,
                       ENEMY_SHARK_MIN_SPAWN_DISTANCE, ENEMY_SHARK_OFFSCREEN_MARGIN,
                       ENEMY_SHARK_RELOCATE_TIME, ENEMY_SHARK_RESPAWN_TIME,
                       ENEMY_SHARK_KILL_SCORE, ENEMY_SHARK_MINE_HITS, EAT_COLOR,
                       EATING_SOUND_FILE, FOAM_COLOR, GRAVITY,
                       MAXIMIZED, MOUSE_DEAD_ZONE, MOUSE_FULL_SPEED, SCREEN_HEIGHT,
                       SCREEN_TITLE, SCREEN_WIDTH, SHARK_BUBBLES_BOOST, SHARK_BUBBLES_SWIM,
                       SHARK_LENGTH, SPLASH_FULL_SPEED, SPLASH_MIN_SPEED, WATER_SPLASH_SOUND_FILE)

from shark import Shark
from anglerfish import Anglerfish
from fish_spawning import replace_eaten_fish, spawn_fish
from seagulls import Flock
from enemies import EnemyShark
from hud import Hud
from bubbles import BubbleField
# the map, and its size and water line
from level import SURFACE_Y, WORLD_HEIGHT, WORLD_WIDTH, Level
from leaderboard import Leaderboard
from menus import GameOverView, LeaderboardView, MenuView

# Keys that steer in each direction
# WASD and the arrow keys both work for each direction
LEFT_KEYS = {arcade.key.A, arcade.key.LEFT}
RIGHT_KEYS = {arcade.key.D, arcade.key.RIGHT}
UP_KEYS = {arcade.key.W, arcade.key.UP}
DOWN_KEYS = {arcade.key.S, arcade.key.DOWN}
# Keys that boost
BOOST_KEYS = {arcade.key.SPACE, arcade.key.LSHIFT, arcade.key.RSHIFT}
# steering key, pressing any of them take back control from the mouse
STEER_KEYS = LEFT_KEYS | RIGHT_KEYS | UP_KEYS | DOWN_KEYS

# a soft white dot, arcade's built-in picture for the drops of a splash (see GameView.splash)
SPRAY = arcade.make_soft_circle_texture(24, FOAM_COLOR)
# a small light grey dot for the burst where the shark eats something (see eating_burst)
EAT_ANIM = arcade.make_soft_circle_texture(20, EAT_COLOR)
EATING_SOUND = arcade.load_sound(str(EATING_SOUND_FILE))
WATER_SPLASH_SOUND = arcade.load_sound(str(WATER_SPLASH_SOUND_FILE))


def fall(drop):
    """Gravity on a drop of spray: arcade calls this every update, about every 1/60 of a second"""
    drop.change_y -= GRAVITY / 60 / 60


def eating_burst(x, y):
    """Create a quick, small burst of grey when the shark eats prey."""
    def spark(_emitter):
        angle = random.uniform(0, math.tau)   # any direction (a full circle is 2 pi radians)
        speed = random.uniform(60, 140) / 60
        return FadeParticle(
            EAT_ANIM,
            (math.cos(angle) * speed, math.sin(angle) * speed),
            random.uniform(0.15, 0.3),
            scale=random.uniform(0.5, 1),
        )

    return Emitter((x, y), EmitBurst(3), spark)


def distance_to_route(point, route):
    """Shortest distance from point (x, y) to the loop of corners route"""
    px, py = point
    best = math.inf
    for (x1, y1), (x2, y2) in zip(route, route[1:] + route[:1]):
        dx, dy = x2 - x1, y2 - y1
        # how far along this edge the closest point is, from 0 (start) to 1 (end)
        along = ((px - x1) * dx + (py - y1) * dy) / ((dx * dx + dy * dy) or 1.0)
        along = max(0.0, min(1.0, along))
        best = min(best, math.dist(point, (x1 + dx * along, y1 + dy * along)))
    return best


class GameView(arcade.View):
    """
    One game from the shark's first swim until it runs out of health
    A view is one screen of the window
    a new GameView is made for every game
    """
    def __init__(self):
        super().__init__()
        # color the window is cleared to every frame: black, for the bars at the edges
        # of the window when its shape isn't 16:9 (see SharkWindow.fit_camera)
        # on_draw then paints the water over the game area
        self.background_color = arcade.color.BLACK

        # sky, clouds, waves, caves, rocks, sand, props, vents and seagulls from the Tiled map
        # (maps/ocean.tmj)
        self.level = Level()

        # start the shark where the map defines it, or center if not
        self.shark = Shark(*self.level.spawn_point("shark_start", (WORLD_WIDTH / 2, SURFACE_Y / 2)))
        # Arcade draws sprites through SpriteLists
        self.shark_list = arcade.SpriteList()
        self.shark_list.append(self.shark)

        self.hud = Hud(self.shark)          # Create instance game HUD class

        # a school of fish in each of the map's fish_schools boxes
        self.fish_list = spawn_fish(self.level)

        # seagulls flying over the water, for the shark to catch by jumping
        self.seagulls = Flock(self.level)

        # world is bigger than the view window so a camera follows the
        # shark and decides which part of the world is on screen
        # (always a SCREEN_WIDTH x SCREEN_HEIGHT piece of it, scaled to fill the window)
        self.camera = self.window.make_camera(self.shark.position)   # start centered on the shark
        # second camera for the HUD never moves
        self.gui_camera = self.window.make_camera()

        # enemy sharks: decided on only having 1
        # (still a SpriteList so it draws like every other sprite; it holds 0 or 1 sharks)
        self.enemy_list = arcade.SpriteList()
        self.spawn_enemy()
        # seconds until a new enemy shark appears after a mine got the last one
        self.enemy_respawn_time = 0.0
        # debug mode text above each enemy shark showing its state
        self.enemy_label = arcade.Text("", 0, 0, arcade.color.RED, 14, anchor_x="center")

        # Input state kept up to date by event handlers
        self.keys = set()             # keys currently held down
        self.mouse_pos = None         # last cursor position in window pixels, or None before the
                                      # mouse moves
        self.mouse_steering = False   # True when the mouse is in control
        self.mouse_boost = False      # True while the left mouse button is held

        # bubble inits
        self.bubbles = BubbleField()
        self.bubbles.fill(self.view_bounds())
        self.level.fill_vents(self.bubbles)   # each vent's column of bubbles, there from the start
        self.splashes = []   # bursts of spray where the shark broke the surface (see splash)
        self.eating_effects = []

    def is_off_screen(self, sprite, margin=ENEMY_SHARK_OFFSCREEN_MARGIN):
        """True if the sprite is out of view, by at least margin pixels"""
        left, right, bottom, top = self.view_bounds()
        return (sprite.right < left - margin or sprite.left > right + margin
                or sprite.top < bottom - margin or sprite.bottom > top + margin)

    def pick_spawn_corner(self, route, closest=False):
        """
        Index of a corner of this patrol route a shark can (re)spawn at, or None
        It must be at least ENEMY_SHARK_MIN_SPAWN_DISTANCE from the player and off screen
        closest=True picks the allowed corner nearest the player instead of a random one
        """
        left, right, bottom, top = self.view_bounds()
        margin = ENEMY_SHARK_OFFSCREEN_MARGIN
        allowed = [i for i, (x, y) in enumerate(route)
                   if math.dist((x, y), self.shark.position) >= ENEMY_SHARK_MIN_SPAWN_DISTANCE
                   and not (left - margin < x < right + margin
                            and bottom - margin < y < top + margin)]
        if not allowed:
            return None
        if closest:
            return min(allowed, key=lambda i: math.dist(route[i], self.shark.position))
        return random.choice(allowed)

    def routes_nearest_first(self):
        """The patrol routes, the one passing closest to the player first"""
        return sorted(self.level.patrol_routes,
                      key=lambda route: distance_to_route(self.shark.position, route))

    def find_spawn_spot(self):
        """
        (route, corner) for the enemy shark to (re)spawn at: on the route that passes closest
        to the player, at its corner nearest the player that's still off screen and at least
        ENEMY_SHARK_MIN_SPAWN_DISTANCE away. None if no route has such a corner right now
        """
        for route in self.routes_nearest_first():
            corner = self.pick_spawn_corner(route, closest=True)
            if corner is not None:
                return route, corner
        return None

    def spawn_enemy(self):
        """Add the enemy shark if there isn't one yet; if there's nowhere to put it right now,
        update_enemies calls this again next frame"""
        if self.enemy_list:
            return
        spot = self.find_spawn_spot()
        if spot is not None:
            self.enemy_list.append(EnemyShark(*spot))

    def relocate_enemy(self, enemy):
        """
        A shark that hasn't chased the player for ENEMY_SHARK_RELOCATE_TIME is moved to the
        route nearest the player, so a player who stays away from its route still meets it.
        Only while it's out of sight
        """
        if enemy.calm_time < ENEMY_SHARK_RELOCATE_TIME or not self.is_off_screen(enemy):
            return
        spot = self.find_spawn_spot()
        if spot is not None:   # otherwise try again next frame
            enemy.route, corner = spot
            enemy.respawn(corner)   # also resets calm_time

    def update_enemies(self, delta_time):
        """Move every enemy shark, get stuck ones loose, and take out any that swam into a mine"""
        # after a mine got the shark, wait ENEMY_SHARK_RESPAWN_TIME before a new one appears
        if self.enemy_respawn_time > 0:
            self.enemy_respawn_time -= delta_time
        else:
            self.spawn_enemy()
        # a copy of the list, because a mine can take a shark out of it
        for enemy in list(self.enemy_list):
            enemy.think(delta_time, self.shark, self.level,
                        on_screen=not self.is_off_screen(enemy, margin=0),
                        off_screen=self.is_off_screen(enemy))
            enemy.update(delta_time, self.shark)
            hit_rock = self.level.keep_out_of_rock(enemy, shark_barriers=True)
            # with the move final, see if it leapt out of the water or fell back in
            self.splash(enemy.cross_surface(), enemy.center_x)
            # stuck sharks back out and turn around on their own; one that still can't
            # turn around is put back on its route, but only where the player can't see it
            if enemy.check_if_stuck(delta_time, hit_rock) and self.is_off_screen(enemy):
                corner = self.pick_spawn_corner(enemy.route)
                if corner is not None:
                    enemy.respawn(corner)
            # swam into a mine: the mine goes off, and once ENEMY_SHARK_MINE_HITS of them have
            # hit it the shark is gone, the player scores for luring it there,
            # and a new one appears after a while
            if self.level.hit_mine(enemy):
                enemy.mine_hits += 1
                if enemy.mine_hits >= ENEMY_SHARK_MINE_HITS:
                    enemy.remove_from_sprite_lists()
                    self.shark.add_score(ENEMY_SHARK_KILL_SCORE)
                    self.enemy_respawn_time = ENEMY_SHARK_RESPAWN_TIME
                    continue
            self.relocate_enemy(enemy)
            enemy.resolve_contact(self.shark, delta_time)

    def on_resize(self, width, height):
        # the window was resized or maximized: fit both cameras to its new size
        self.window.fit_camera(self.camera)
        self.window.fit_camera(self.gui_camera)

    def view_bounds(self):
        """The part of the world the camera currently shows: (left, right, bottom, top)"""
        camera_x, camera_y = self.camera.position
        return (camera_x - SCREEN_WIDTH / 2, camera_x + SCREEN_WIDTH / 2,
                camera_y - SCREEN_HEIGHT / 2, camera_y + SCREEN_HEIGHT / 2)

    # input
    # Arcade calls these methods automatically when the player uses keyboard or mouse
    # they only record the input and on_update() uses that recording to update per frame

    # symbol is the key that was pressed (arcade's name for it)
    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.ESCAPE:
            self.window.show_menu()        # Esc leaves the game for the main menu
            return
        self.keys.add(symbol)              # remember the key is held
        if symbol in STEER_KEYS:
            self.mouse_steering = False    # a steering key takes control away from the mouse

    def on_key_release(self, symbol, modifiers):
        self.keys.discard(symbol)          # the key is no longer held

    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse_pos = (x, y)            # remember where the cursor is
        self.mouse_steering = True         # moving the mouse takes control back from the keyboard

    def on_mouse_press(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.mouse_pos = (x, y)
            self.mouse_steering = True
            self.mouse_boost = True        # holding the left button boosts

    def on_mouse_release(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.mouse_boost = False       # let go of the button: stop boosting

    def read_steering(self):
        """Turn the current keys / mouse into (target angle, throttle, boost)"""
        # boost if the left mouse button or any boost key is held
        boost = self.mouse_boost or bool(self.keys & BOOST_KEYS)

        # Keyboard: add up the held keys into a direction
        # Right = +1  left = -1 and both at once cancel out
        # (True and False act as 1 and 0)
        dx = bool(self.keys & RIGHT_KEYS) - bool(self.keys & LEFT_KEYS)
        dy = bool(self.keys & UP_KEYS) - bool(self.keys & DOWN_KEYS)
        if dx or dy:
            # atan2 turns the (dx, dy) direction into an angle
            # Keys always mean full throttle
            return math.atan2(dy, dx), 1.0, boost

        # Mouse: swim toward the cursor
        if self.mouse_steering and self.mouse_pos:
            # cursor is in window pixels so find the spot in the world it points at
            # unproject() converts window pixels to world coordinates
            mouse_x, mouse_y, _ = self.camera.unproject(self.mouse_pos)
            shark_x, shark_y = self.shark.position
            # pixels from shark to cursor
            distance = math.hypot(mouse_x - shark_x, mouse_y - shark_y)
            if distance > MOUSE_DEAD_ZONE:
                # farther cursor = faster shark so map distance onto 0..1,
                # with a floor so the shark never stops
                throttle = (distance - MOUSE_DEAD_ZONE) / (MOUSE_FULL_SPEED - MOUSE_DEAD_ZONE)
                throttle = min(1.0, max(0.3, throttle))
                return math.atan2(mouse_y - shark_y, mouse_x - shark_x), throttle, boost

        # No input (or cursor is right on top of shark) = just drift
        return None, 0.0, False

    # update
    def on_update(self, delta_time):
        """Called by arcade about 60 times a second to advance the game"""
        # If the window stalls the next frame's delta_time can be huge
        # capping it stops the shark from teleporting through the sea floor or other movement bugs
        delta_time = min(delta_time, 1 / 30)

        self.shark.steer(*self.read_steering())   # hand player's input to shark class
        self.shark.update(delta_time)             # let the shark turn and move
        # vents push the shark, then undo any part of the move or turn that went into rock
        self.level.update(delta_time, self.shark, self.bubbles)
        hit_rock = self.level.keep_out_of_rock(self.shark)
        # if rock has the shark stuck, it backs out and turns around
        self.shark.check_if_stuck(delta_time, hit_rock)
        # with the move final, see if it leapt out of the water or fell back in
        crossing_speed = self.shark.cross_surface()
        self.splash(crossing_speed)
        # splash sound only when it fell back in fast enough to make a visible splash
        # (not for the little bobs of a shark resting its nose at the surface)
        if crossing_speed > SPLASH_MIN_SPEED and not self.shark.airborne:
            arcade.play_sound(WATER_SPLASH_SOUND)
        for splash in self.splashes:              # fly the spray, and drop finished splashes
            splash.update(delta_time)
        self.splashes = [splash for splash in self.splashes if not splash.can_reap()]

        for fish in self.fish_list:               # update every fish
            fish.update(delta_time, self.shark)
            hit_rock = self.level.keep_out_of_rock(fish)   # undo any move into rock
            if hit_rock:
                fish.hit_rock()                    # and swim somewhere else
            # wedged in a corner: back out and turn around, like the sharks
            fish.check_if_stuck(delta_time, hit_rock)

        # once enough fish are eaten, a new school swims in to replace them
        # (and a new anglerfish down in the trench for each one eaten)
        replace_eaten_fish(self.fish_list, self.level, self.shark)

        self.seagulls.update(delta_time, self.view_bounds())

        self.update_enemies(delta_time)

        # an enemy bite knocks the shark back, which mustn't push it into rock either
        self.level.keep_out_of_rock(self.shark)
        # the shark's move for this frame is final now
        self.shark.record_trail()                 # the trail enemy sharks follow around corners
        # how far it really got (not its speed, which stays up while it's pushing into rock)
        self.shark.distance_traveled += math.dist(self.shark.previous[:2], self.shark.position)

        self.follow_shark(delta_time)             # move the camera after it
        # a few bubbles off the shark's tail while it swims, a few more while it boosts
        if not self.shark.airborne:
            tail_x = self.shark.center_x - math.cos(self.shark.heading) * SHARK_LENGTH / 2
            tail_y = self.shark.center_y - math.sin(self.shark.heading) * SHARK_LENGTH / 2
            rate = SHARK_BUBBLES_BOOST if self.shark.boosting else SHARK_BUBBLES_SWIM
            self.bubbles.trail(tail_x, tail_y, rate, delta_time)
        self.bubbles.update(delta_time, self.view_bounds())

        eaten = self.shark.eat(self.fish_list)
        # seagulls fly above the water, so they can only be caught with the shark up near the
        # surface
        if self.shark.center_y > SURFACE_Y - SHARK_LENGTH:
            eaten.extend(self.shark.eat_seagulls(self.seagulls.birds))

        if eaten:
            arcade.play_sound(EATING_SOUND)
        for prey in eaten:
            self.eating_effects.append(eating_burst(prey.center_x, prey.center_y))
        for effect in self.eating_effects:
            effect.update(delta_time)
        self.eating_effects = [effect for effect in self.eating_effects
                               if not effect.can_reap()]

        # out of health: the game stops here and the game over screen takes over
        if self.shark.health <= 0:
            self.window.show_game_over(self)

    def splash(self, speed, x=None):
        """
        Spray and bubbles where a shark leapt out of the water or fell back in,
        bigger the faster it went through the surface (speed is 0 if it didn't)
        x is where it crossed, the player's shark unless given
        """
        if speed <= SPLASH_MIN_SPEED:
            return
        strength = min(1.0, speed / SPLASH_FULL_SPEED)   # 0 to 1
        if x is None:
            x = self.shark.center_x

        def drop(_emitter):
            # one drop of spray thrown up and a little to either side fading as it falls back
            # arcade particles move by change_xy every 1/60 of a second, so speeds are divided by 60
            # (arcade passes in the emitter making the drop, which isn't needed here)
            angle = math.radians(random.uniform(55, 125))
            throw = random.uniform(150, 420) * (0.5 + strength) / 60
            # https://api.arcade.academy/en/2.6.17/_modules/arcade/particle.html
            # FadeParticle is subset of this, used to make the particles fade out over time
            # and can be given a callback to mutate the particle each update
            return FadeParticle(SPRAY, (math.cos(angle) * throw, math.sin(angle) * throw),
                                random.uniform(0.5, 1.0),
                                center_xy=(random.uniform(-25, 25), 0),
                                scale=random.uniform(0.5, 1.0),
                                mutation_callback=fall)

        # particle emitter throws out the whole burst of drops at once
        self.splashes.append(Emitter((x, SURFACE_Y), EmitBurst(int(10 + strength * 22)), drop))
        self.bubbles.emit(x, SURFACE_Y - 30, int(6 + strength * 10), 40)

    def follow_shark(self, delta_time):
        """Glide the camera toward the shark, without showing past the world's edges"""
        camera_x, camera_y = self.camera.position

        # Move a fraction of the remaining distance each frame, so the camera
        # eases in instead of snapping, exp() makes the easing feel the same
        blend = 1 - math.exp(-CAMERA_SMOOTHING * delta_time)
        camera_x += (self.shark.center_x - camera_x) * blend
        camera_y += (self.shark.center_y - camera_y) * blend

        # camera position is center of the screen
        # keep it at least half a screen away from every edge of the world
        half_width = SCREEN_WIDTH / 2
        half_height = SCREEN_HEIGHT / 2
        camera_x = max(half_width, min(WORLD_WIDTH - half_width, camera_x))
        camera_y = max(half_height, min(WORLD_HEIGHT - half_height, camera_y))

        self.camera.position = (camera_x, camera_y)

    # draw
    def on_draw(self):
        """Called by arcade every frame to draw the screen"""
        self.clear()               # wipe the last frame (black)

        # world seen through the camera that follows the shark
        # things drawn later appear on top so go from back to front
        self.camera.use()
        self.level.draw_water(self.camera.position[0])   # water and sunlight, furthest back
        self.level.draw_sky()      # sky and clouds above the surface
        self.bubbles.draw()        # bubbles (behind the rock, so ones inside rock are hidden)
        self.level.draw_waves()    # waves along the water line, in front of the sky's bottom edge
        self.level.draw_rock()     # caves and rocks from the map
        self.level.draw_sand()     # sand of the sea floor, covering the bottom edge of the rock
        self.level.draw_props()    # seaweed and rocks placed in the map
        self.level.draw_vents()    # glow of the volcanic vents
        self.level.draw_mines()    # mines and their explosions
        self.seagulls.draw()       # seagulls in the sky (behind the shark so it can leap past them)
        for splash in self.splashes:
            splash.draw()          # spray where the shark broke the surface
        self.fish_list.draw()      # fish and anglerfish
        for fish in self.fish_list:
            if isinstance(fish, Anglerfish):
                fish.draw_lure()   # glowing lure, so anglerfish show up in the dark deep water
        self.enemy_list.draw()     # the enemy shark
        self.shark_list.draw()     # the player's shark in front of everything
        for effect in self.eating_effects:
            effect.draw()          # bursts where the shark ate something, over its mouth

        if self.window.debugging:
            self.show_hit_boxes_and_path_lines()

        # HUD drawn last with the fixed camera so it sits on top of
        # everything and doesn't move with the world
        self.gui_camera.use()
        self.hud.draw_hud()         # health, speed, boost and depth gauges plus the controls strip

    def show_hit_boxes_and_path_lines(self):
        """
        Debug mode: outline every hit box in red, and draw the player's trail and the enemy
        shark's routes, barriers, trail and target
        """
        self.shark.draw_hit_box(color=arcade.color.RED, line_thickness=1)
        if len(self.shark.trail) > 1:   # the player's trail that enemy sharks follow
            arcade.draw_line_strip(self.shark.trail, arcade.color.WHITE, 1)
        self.shark.draw_eat_hit_box()

        for seagull in self.seagulls.birds:
            seagull.draw_hit_box(color=arcade.color.RED, line_thickness=1)

        for fish in self.fish_list:
            fish.draw_hit_box(color=arcade.color.RED, line_thickness=1)

        # patrol routes in light blue
        for route in self.level.patrol_routes:
            arcade.draw_line_strip(route + route[:1], arcade.color.LIGHT_BLUE, 2)
        # shark_keep_out barriers in magenta
        for barrier in self.level.shark_barriers:
            arcade.draw_polygon_outline(barrier.points, arcade.color.MAGENTA, 2)

        for enemy in self.enemy_list:
            enemy.draw_hit_box(color=arcade.color.RED, line_thickness=1)
            # the trail it will follow home, and the corner it's heading to
            if enemy.trail:
                arcade.draw_line_strip(enemy.trail + [enemy.position], arcade.color.ORANGE, 2)
            # what it's swimming at during a chase: the player or a point on the player's trail
            if enemy.state == "chase" and enemy.chase_target is not None:
                arcade.draw_line(enemy.center_x, enemy.center_y, *enemy.chase_target,
                                 arcade.color.YELLOW, 1)
            corner_x, corner_y = enemy.route[enemy.next_corner]
            arcade.draw_circle_outline(corner_x, corner_y, 20, arcade.color.LIGHT_BLUE, 2)

            # its state above it, e.g. "chase 2.4s"
            label = self.enemy_label
            label.text = f"{enemy.state} {enemy.state_time:.1f}s"
            if enemy.escape_time is not None:
                label.text += " backing out"
            if enemy.lunge is not None:
                label.text += f" {enemy.lunge}"
            label.position = (enemy.center_x, enemy.top + 10)
            label.draw()


class SharkWindow(arcade.Window):
    """
    The game window: shows one screen (view) at a time and holds the leaderboard
    Screens move on by calling these methods e.g. self.window.start_game()
    """
    def __init__(self):
        # resizable: a normal window the player can resize, maximize and restore
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, resizable=True)
        self.set_minimum_size(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        if MAXIMIZED:
            self.maximize()   # fill the screen but keep the title bar and taskbar (not fullscreen)
        # saved scores used by the game over and leaderboard screens
        self.leaderboard = Leaderboard()

        # debug mode, switched on and off by the main menu's Debug Mode button: the game
        # draws hit boxes and paths, and turns off hunger, vent burns and boost drain
        self.debugging = False

    def clear(self, color=None, color_normalized=None, viewport=None):
        """Every screen calls this at the start of each frame (self.clear() in on_draw)"""
        # arcade only clears the area of the camera used last, which leaves out the bars
        # at the edges, so they'd keep old pixels and flicker. Switching to the
        # whole-window camera first makes the clear cover the whole window
        self.default_camera.use()
        super().clear(color=color, color_normalized=color_normalized, viewport=viewport)

    def make_camera(self, position=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)):
        """A camera centered on position and fitted to the window (see fit_camera)"""
        camera = arcade.Camera2D(position=position)
        self.fit_camera(camera)
        return camera

    def fit_camera(self, camera):
        """
        Make the camera show a SCREEN_WIDTH x SCREEN_HEIGHT area scaled up to fill the window:
        the game is laid out for that size, so it looks the same at any window size, just
        bigger. Every screen calls this again whenever the window changes size
        """
        # projection: how much the camera shows (in game pixels)
        camera.projection = arcade.XYWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
        # match_window stretches it over the window: the aspect keeps the 16:9 shape, so a
        # window of a different shape gets bars at the edges instead of a squashed game
        # projection=False keeps it showing the same SCREEN_WIDTH x SCREEN_HEIGHT area
        camera.match_window(projection=False, aspect=SCREEN_WIDTH / SCREEN_HEIGHT)

    def show_menu(self):
        """Switch to the main menu"""
        self.show_view(MenuView())

    def start_game(self):
        """Start a fresh game"""
        self.show_view(GameView())

    def show_game_over(self, game):
        """Switch to the game over screen, with the finished game frozen behind it"""
        self.show_view(GameOverView(game))

    def show_leaderboard(self, request, highlight=None):
        """Switch to the leaderboard, filled in when the request (see leaderboard.py) is done"""
        self.show_view(LeaderboardView(request, highlight))


def main():
    """Open the window on the main menu and run the game until it's closed"""
    window = SharkWindow()   # open the window
    window.show_menu()       # start on the main menu
    # start arcade's loop, which calls on_update and on_draw until the window closes
    arcade.run()


if __name__ == "__main__":
    main()
