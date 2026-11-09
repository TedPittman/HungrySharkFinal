"""
Hungry Shark

shark swimming above the sea floor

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
from arcade.shape_list import ShapeElementList, create_line, create_rectangle_filled_with_colors

from constants import (BACKGROUND_COLOR, CAMERA_SMOOTHING, IMAGES, MAXIMIZED, MOUSE_DEAD_ZONE, MOUSE_FULL_SPEED,
                       SAND_ROWS, SCREEN_HEIGHT, SCREEN_TITLE, SCREEN_WIDTH, SKY_HORIZON, SKY_TOP, SURFACE_LINE,
                       SURFACE_Y, TILE_SIZE, WORLD_HEIGHT, WORLD_WIDTH)

from shark import Shark
from fish import Fish
from enemies import EnemyShark
from hud import Hud
from bubbles import BubbleField
from level import Level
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


def build_sea_floor():
    """Lay rows of sand tiles along the bottom of the world using the two sand textures"""
    # Load each tile picture once
    # Every sprite below shares these two textures
    top_tile = arcade.load_texture(IMAGES / "terrain_sand_top_a.png")   # sand with a wavy top edge
    fill_tile = arcade.load_texture(IMAGES / "terrain_sand_a.png")      # plain sand for the rows underneath

    # A SpriteList draws all of its sprites in one batch, which is faster
    # than drawing many tiles individually
    floor = arcade.SpriteList()
    for column in range(WORLD_WIDTH // TILE_SIZE):   # one column per tile across the world
        for row in range(SAND_ROWS):                  # stack the rows from the bottom up
            # only the top row gets the wavy edge
            texture = top_tile if row == SAND_ROWS - 1 else fill_tile
            # Sprites are positioned by their center, so add half a tile to the
            # corner position
            floor.append(arcade.Sprite(texture,
                                       center_x=(column + 0.5) * TILE_SIZE,
                                       center_y=(row + 0.5) * TILE_SIZE))
    return floor


def build_sky():
    """sky above the water: a color fade with a bright line at the surface"""
    # ShapeElementList stores shapes once so drawing
    # them every frame costs almost nothing
    sky = ShapeElementList()

    # sky's edges: whole width of the world from water's surface
    # up to the top of the world
    left, right = 0, WORLD_WIDTH
    bottom, top = SURFACE_Y, WORLD_HEIGHT

    # one rectangle for the whole sky
    # each corner gets its own color and gets blended which makes the fade
    # corners go bottom-left, bottom-right, top-right, top-left
    # colors are (R, G, B, alpha)
    corners = [(left, bottom), (right, bottom), (right, top), (left, top)]
    colors = [SKY_HORIZON + (255,), SKY_HORIZON + (255,), SKY_TOP + (255,), SKY_TOP + (255,)]
    sky.append(create_rectangle_filled_with_colors(corners, colors))

    # 4 pixel thick line along water surface so the edge is easy to see
    sky.append(create_line(left, SURFACE_Y, right, SURFACE_Y, SURFACE_LINE, 4))
    return sky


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

        # sky at top of world
        # sand at the bottom
        self.sky = build_sky()
        self.sea_floor = build_sea_floor()

        # caves, rocks, props and vents from the Tiled map (maps/ocean.tmj)
        self.level = Level()

        # start the shark where the map defines it, or center if not
        self.shark = Shark(*self.level.spawn_point("shark_start", (WORLD_WIDTH / 2, SURFACE_Y / 2)))
        # Arcade draws sprites through SpriteLists
        self.shark_list = arcade.SpriteList()
        self.shark_list.append(self.shark)

        self.hud = Hud(self.shark)          # Create instance game HUD class

        self.fish_list = arcade.SpriteList()

        # spawn first test fish
        self.fish1 = Fish(self.shark.center_x + 500, self.shark.center_y)
        self.fish_list.append(self.fish1)
        # another test fish
        self.fish2 = Fish(self.shark.center_x - 500, self.shark.center_y)
        self.fish_list.append(self.fish2)

        self.enemy_list = arcade.SpriteList()
        # one enemy shark, spawned at a randomly chosen point from the map
        if self.level.enemy_spawns:
            x, y = random.choice(self.level.enemy_spawns)
            self.enemy_list.append(EnemyShark(x, y))

        # world is bigger than the view window so a camera follows the
        # shark and decides which part of the world is on screen
        # (always a SCREEN_WIDTH x SCREEN_HEIGHT piece of it, scaled to fill the window)
        self.camera = self.window.make_camera(self.shark.position)   # start centered on the shark
        # second camera for the HUD never moves
        self.gui_camera = self.window.make_camera()

        # Input state kept up to date by event handlers
        self.keys = set()             # keys currently held down
        self.mouse_pos = None         # last cursor position in window pixels, or None before the mouse moves
        self.mouse_steering = False   # True when the mouse is in control
        self.mouse_boost = False      # True while the left mouse button is held

        self.debugging = True        # "debugging mode to show lines and hitboxes" 

        # bubble inits
        self.bubbles = BubbleField()
        self.bubbles.fill(self.view_bounds())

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

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self.window.show_menu()        # Esc leaves the game for the main menu
            return
        self.keys.add(key)                 # remember the key is held
        if key in STEER_KEYS:
            self.mouse_steering = False    # a steering key takes control away from the mouse

    def on_key_release(self, key, modifiers):
        self.keys.discard(key)             # the key is no longer held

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
            distance = math.hypot(mouse_x - shark_x, mouse_y - shark_y)   # pixels from shark to cursor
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
        self.level.update(delta_time, self.shark, self.bubbles, self.view_bounds())
        
        for fish in self.fish_list:               # update every fish
            fish.update(delta_time)

        for enemy in self.enemy_list:
            enemy.update(delta_time, self.shark)
            self.level.keep_shark_out_of_rock(enemy)
            enemy.resolve_contact(self.shark, delta_time)
        
        self.level.keep_shark_out_of_rock(self.shark)

        self.follow_shark(delta_time)             # move the camera after it
        self.bubbles.update(delta_time, self.view_bounds())

        self.shark.eat(self.fish_list)      # constantly checks for collision between shark and fish_list

        if self.debugging: # Displays lines of fish while in "debugging mode"
            for fish in self.fish_list:
                last_x, last_y = fish.trail[-1]
                if math.hypot(fish.center_x - last_x, fish.center_y - last_y) > 5:
                    fish.trail.append((fish.center_x, fish.center_y))

        # out of health: the game stops here and the game over screen takes over
        if self.shark.health <= 0:
            self.window.show_game_over(self)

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

        # water: fill the game area, anything not covered by sky or sand shows it
        self.gui_camera.use()
        arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, BACKGROUND_COLOR)

        # world seen through the camera that follows the shark
        # things drawn later appear on top so go from back to front
        self.camera.use()
        self.sky.draw()            # sky above the surface
        self.bubbles.draw()        # bubbles (behind the rock, so ones inside rock are hidden)
        self.level.draw_rock()     # caves and rocks from the map
        self.sea_floor.draw()      # sand at the bottom, covering the bottom edge of the rock
        self.level.draw_props()    # seaweed and rocks placed in the map
        self.level.draw_vents()    # glow of the volcanic vents
        self.shark_list.draw()     # the shark in front of everything
        self.enemy_list.draw()     # draw enemies
        self.fish_list.draw()      # test fish

        if self.debugging: self.show_hit_boxes_and_path_lines()

        # HUD drawn last with the fixed camera so it sits on top of
        # everything and doesn't move with the world
        self.gui_camera.use()
        self.hud.draw_hud()         # health, speed, boost and depth gauges plus the controls strip

    def show_hit_boxes_and_path_lines(self):

        self.shark.draw_hit_box(color=arcade.color.RED, line_thickness=1)

        for fish in self.fish_list:
            fish.draw_hit_box(color=arcade.color.RED, line_thickness=1)

            # draw this fish's path so far
            if len(fish.trail) > 1:
                arcade.draw_line_strip(fish.trail, arcade.color.RED, 2)

        for enemy in self.enemy_list:
            enemy.draw_hit_box(color=arcade.color.RED, line_thickness=1)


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
        self.leaderboard = Leaderboard()   # saved scores used by the game over and leaderboard screens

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
        the game is laid out for that size so it looks the same at any window size
        only bigger screens call this again whenever the window changes size
        """
        # projection: how much the camera shows (in game pixels)
        camera.projection = arcade.XYWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
        # match_window stretches it over the window: the aspect keeps the 16:9 shape, so a
        # window of a different shape gets bars at the edges instead of a squashed game
        # projection=False keeps it showing the same SCREEN_WIDTH x SCREEN_HEIGHT area
        camera.match_window(projection=False, aspect=SCREEN_WIDTH / SCREEN_HEIGHT)

    def show_menu(self):
        self.show_view(MenuView())

    def start_game(self):
        self.show_view(GameView())   # a fresh game every time

    def show_game_over(self, game):
        self.show_view(GameOverView(game))

    def show_leaderboard(self, request, highlight=None):
        self.show_view(LeaderboardView(request, highlight))


def main():
    window = SharkWindow()   # open the window
    window.show_menu()       # start on the main menu
    arcade.run()             # start arcade's loop which calls on_update and on_draw until window closes


if __name__ == "__main__":
    main()
