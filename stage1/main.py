"""
Hungry Shark

shark swimming above the sea floor

Run with:  python main.py or uv run main.py

Controls
    Mouse                 the shark swims toward the cursor
    WASD / arrow keys     steer with the keyboard instead
    Left click / Space    boost
"""

import math
import arcade   # window, sprites, camera, input, text
from arcade.shape_list import ShapeElementList, create_line, create_rectangle_filled_with_colors

from constants import (BACKGROUND_COLOR, BOOST_COLOR, BOOST_SPEED, CAMERA_SMOOTHING, HUD_PANEL, HUD_TEXT, IMAGES,
                       MOUSE_DEAD_ZONE, MOUSE_FULL_SPEED, SAND_ROWS, SCREEN_HEIGHT, SCREEN_TITLE, SCREEN_WIDTH,
                       SKY_HORIZON, SKY_TOP, SPEED_COLOR, SURFACE_LINE, SURFACE_Y, TILE_SIZE, WORLD_HEIGHT,
                       WORLD_WIDTH, PIXELS_PER_METER)
from shark import Shark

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

# help text along bottom of the screen
CONTROLS_TEXT = "Mouse: swim toward the cursor      WASD / Arrows: steer      Click / Space / Shift: boost"

# Layout of the speed gauge in top left corner, in window pixels
# from the left edge and down from the top edge
SPEED_GAUGE_LEFT = 12            # left edge of the gauge's backing panel
SPEED_GAUGE_RIGHT = 252          # right edge of the backing panel
SPEED_GAUGE_TOP = 12             # gap between the top of the window and the panel
SPEED_GAUGE_HEIGHT = 44          # height of the panel
BAR_LEFT = 86                    # where the bar starts
BAR_WIDTH = 150                  # length of the bar when full
BAR_HEIGHT = 14                  # thickness of the bar
CONTROLS_HEIGHT = 40             # height of the strip behind the controls text

# Layout of the depth gauge in top left corner, in window pixels
# from the left edge and down from the top edge
DEPTH_GAUGE_LEFT = SCREEN_WIDTH - 60            # left edge of the gauge's backing panel
DEPTH_GAUGE_RIGHT = SCREEN_WIDTH - 16           # right edge of the backing panel
DEPTH_GAUGE_TOP = 12                            # gap between the top of the window and the panel
DEPTH_GAUGE_HEIGHT = 44                         # height of the panel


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


class SharkGame(arcade.Window):
    def __init__(self):
        # open the window
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
        # color the window is cleared to every frame
        # the water is anything not covered by sky or the sand (background)
        self.background_color = BACKGROUND_COLOR

        # sky at top of world
        # sand at the bottom
        self.sky = build_sky()
        self.sea_floor = build_sea_floor()

        # start the shark in the middle of the water
        self.shark = Shark(WORLD_WIDTH / 2, SURFACE_Y / 2)
        # Arcade draws sprites through SpriteLists
        self.shark_list = arcade.SpriteList()
        self.shark_list.append(self.shark)

        # world is bigger than the view window so a camera follows the
        # shark and decides which part of the world is on screen
        self.camera = arcade.Camera2D()
        self.camera.position = self.shark.position   # start centered on the shark
        # second camera for the HUD never moves
        self.gui_camera = arcade.Camera2D()

        # Text objects are built once and reused
        # Building text is slower
        top = self.height   # y of the top edge of the window
        self.speed_label = arcade.Text("SPEED", SPEED_GAUGE_LEFT + 12, top - SPEED_GAUGE_TOP - SPEED_GAUGE_HEIGHT / 2,
                                       HUD_TEXT, 12, bold=True, anchor_y="center")
        self.speed_tracker = arcade.Text(str(int(self.shark.speed/PIXELS_PER_METER)) + " m/s", SPEED_GAUGE_LEFT +
                                         SPEED_GAUGE_RIGHT / 2,  top - SPEED_GAUGE_TOP -
                                         SPEED_GAUGE_HEIGHT / 2 + 1, HUD_TEXT, 12, bold=True, anchor_y="center")
        self.depth_label = arcade.Text(str(int(self.shark.get_depth())), DEPTH_GAUGE_LEFT + 21, top - DEPTH_GAUGE_TOP -
                                       DEPTH_GAUGE_HEIGHT / 2, HUD_TEXT, 12, bold=True, anchor_y="center")
        self.controls_text = arcade.Text(CONTROLS_TEXT, self.width / 2, CONTROLS_HEIGHT / 2,
                                         HUD_TEXT, 12, anchor_x="center", anchor_y="center")

        # Input state kept up to date by event handlers
        self.keys = set()             # keys currently held down
        self.mouse_pos = None         # last cursor position in window pixels, or None before the mouse moves
        self.mouse_steering = False   # True when the mouse is in control
        self.mouse_boost = False      # True while the left mouse button is held

    # input
    # Arcade calls these methods automatically when the player uses keyboard or mouse
    # they only record the input and on_update() uses that recording to update per frame

    def on_key_press(self, key, modifiers):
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
            # cursor is in window pixels so find where the shark appears in window
            # project() converts world coordinates to window pixels
            shark_x, shark_y = self.camera.project(self.shark.position)
            mouse_x, mouse_y = self.mouse_pos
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
        self.follow_shark(delta_time)             # move the camera after it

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
        half_width = self.width / 2
        half_height = self.height / 2
        camera_x = max(half_width, min(WORLD_WIDTH - half_width, camera_x))
        camera_y = max(half_height, min(WORLD_HEIGHT - half_height, camera_y))

        self.camera.position = (camera_x, camera_y)

    # draw
    def on_draw(self):
        """Called by arcade every frame to draw the screen"""
        self.clear()               # wipe the last frame with the background (water) color

        # world seen through the camera that follows the shark
        # things drawn later appear on top so go from back to front
        self.camera.use()
        self.sky.draw()            # sky above the surface
        self.sea_floor.draw()      # sand at the bottom
        self.shark_list.draw()     # the shark in front of both

        # HUD drawn last with the fixed camera so it sits on top of
        # everything and doesn't move with the world
        self.gui_camera.use()
        self.draw_speed_gauge()
        self.draw_depth_gauge()
        self.draw_controls()

    def draw_speed_gauge(self):
        """A bar in the top-left corner that fills up as the shark speeds up"""

        # see through panel behind the gauge, so it's readable over the sky or water
        panel_top = self.height - SPEED_GAUGE_TOP
        panel_bottom = panel_top - SPEED_GAUGE_HEIGHT
        arcade.draw_lrbt_rectangle_filled(SPEED_GAUGE_LEFT, SPEED_GAUGE_RIGHT, panel_bottom, panel_top, HUD_PANEL)
        self.speed_label.draw()    # the word "SPEED"

        # update the speed tracker to reflect the shark's current speed
        self.speed_tracker = arcade.Text(str(int(self.shark.speed/PIXELS_PER_METER)) + " m/s", SPEED_GAUGE_LEFT +
                                         SPEED_GAUGE_RIGHT / 2, panel_top -
                                         SPEED_GAUGE_HEIGHT / 2 + 1, HUD_TEXT, 12, bold=True, anchor_y="center")

        # bar centered vertically in the panel
        bar_bottom = panel_bottom + (SPEED_GAUGE_HEIGHT - BAR_HEIGHT) / 2
        bar_top = bar_bottom + BAR_HEIGHT
        # faint track showing the bar's full length
        arcade.draw_lrbt_rectangle_filled(BAR_LEFT, BAR_LEFT + BAR_WIDTH, bar_bottom, bar_top, (255, 255, 255, 40))

        # How full the bar is:
        # 0 when still, 1 at top boost speed
        fraction = min(1.0, self.shark.speed / BOOST_SPEED)
        if fraction > 0:   # zero width rectangle has nothing to be drawn
            # Orange while boosting and blue otherwise
            color = BOOST_COLOR if self.shark.boosting else SPEED_COLOR
            arcade.draw_lrbt_rectangle_filled(BAR_LEFT, BAR_LEFT + BAR_WIDTH * fraction, bar_bottom, bar_top, color)

        # draw the speed in m/s
        self.speed_tracker.draw()

    def draw_depth_gauge(self):
        """An anchor in the top right of the screen with a number of meters stating the depth of the shark"""

        # update the depth label
        self.depth_label = arcade.Text(str(int(self.shark.get_depth())) + " m", DEPTH_GAUGE_LEFT + 4,
                                       self.height - DEPTH_GAUGE_TOP - DEPTH_GAUGE_HEIGHT / 2,
                                       HUD_TEXT, 12, bold=True, anchor_y="center")

        # anchor behind the gauge so it's readable over the sky or water
        panel_top = self.height - DEPTH_GAUGE_TOP
        panel_bottom = panel_top - DEPTH_GAUGE_HEIGHT
        arcade.draw_lrbt_rectangle_filled(DEPTH_GAUGE_LEFT, DEPTH_GAUGE_RIGHT, panel_bottom, panel_top, HUD_PANEL)
        self.depth_label.draw()    # display the depth

    def draw_controls(self):
        """A strip along the bottom of the screen listing the controls"""
        # see through strip the full width of the window behind the text
        arcade.draw_lrbt_rectangle_filled(0, self.width, 0, CONTROLS_HEIGHT, HUD_PANEL)
        self.controls_text.draw()


def main():
    SharkGame()    # create the window and everything in it
    arcade.run()   # start arcade's loop which calls on_update and on_draw until window closes


if __name__ == "__main__":
    main()
