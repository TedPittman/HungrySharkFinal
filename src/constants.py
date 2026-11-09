"""
Tuning values

"""

from pathlib import Path
import arcade

# Folder that holds the PNG images
IMAGES = Path(__file__).resolve().parent.parent / "images"

# map made in Tiled: open this file in Tiled to edit caves, rocks, props and vents
MAP_FILE = Path(__file__).resolve().parent.parent / "maps" / "ocean.tmj"

# rock from the map
ROCK_COLOR_DEEP = (34, 40, 52)        # rock color near the sea floor
ROCK_COLOR_SHALLOW = (92, 100, 116)   # rock color near the surface
ROCK_EDGE_COLOR = (128, 136, 150)     # outline around every rock
VENT_GLOW_COLOR = (255, 120, 40, 170) # orange glow of volcanic vents (R, G, B, alpha: 0 = invisible, 255 = solid)

# window

MAXIMIZED = True                                    # start with the window maximized (False: SCREEN_WIDTH x SCREEN_HEIGHT)
# Everything is laid out for this screen size. In a bigger window it's scaled up to fill it,
# keeping its shape, so the game looks the same at any window size, just bigger
SCREEN_WIDTH = 1280                                 # window width, in pixels
SCREEN_HEIGHT = 720                                 # window height, in pixels
SCREEN_TITLE = "Hungry Shark (Stage 1: Swimming)"   # text shown in the title bar
BACKGROUND_COLOR = (20, 92, 148)                    # ocean blue: shows wherever the sky and sand don't (R, G, B)

# world
# World coordinates are in pixels with (0, 0) at bottom-left corner and
# y growing upward, x growing to the right

TILE_SIZE = 128                   # each sand tile image is 128 x 128 pixels
WORLD_WIDTH = 70 * TILE_SIZE      # 70 tiles across (8960 px), wider than the window
SURFACE_Y = 2600                  # height of the water's surface; the shark can't swim above it
WORLD_HEIGHT = SURFACE_Y + 500    # top of the world: leaves 500 px of sky above the water
SAND_ROWS = 2                     # how many rows of sand tiles are stacked at the bottom
# Height of the top of the sand
# wavy edge on the top tile starts a little
# below the top of the image, so subtract a few pixels
FLOOR_Y = SAND_ROWS * TILE_SIZE - 12

# shark picture
SHARK_IMAGE = "great_white_shark.webp"
# which way shark in picture is facing
SHARK_IMAGE_FACES_LEFT = True

# fish picture
FISH_1_IMAGE = "fish_1.webp"
FISH_1_IMAGE_FACES_LEFT = True

# shark movement
SHARK_LENGTH = 150        # how long the shark appears on screen in pixels
SHARK_IDLE_SPEED = 45     # gentle drift when there's no input (never fully stops)
SHARK_CRUISE_SPEED = 280  # normal top speed in pixels per second
SHARK_ACCELERATION = 650  # how quickly speed rises in pixels per second
SHARK_DECELERATION = 420  # how quickly speed falls in pixels per second
SHARK_TURN_RATE = 3.6     # fastest the shark can turn in radians per second (3.6 ~= 206 degrees)
MOUSE_DEAD_ZONE = 40      # cursor closer than this to the shark means "slow down"
MOUSE_FULL_SPEED = 260    # cursor this far from the shark or farther means full speed
PIXELS_PER_METER = 30     # How many pixels the shark has to move up or down before depth changes by 1 meter
# PIXELS_PER_METER is set to thirty because the shark is 150 pixels and great white sharks are around 5 meters avg

# health and score
MAX_HEALTH = 1000         # Shark's starting and max health
KILL_FACTOR = 11.7        # health lost per second = speed / KILL_FACTOR (cruising at 280 px/s costs about 24/s)
FISH_SCORE = 100          # Score achieved by eating a fish

# boosting
MAX_BOOST = 5             # Max number of seconds player can boost for consecutively
BOOST_SPEED = 560         # top speed while boosting
COOLDOWN = 5              # Cooldown time before boost begins to recharge
BOOST_TURN_FACTOR = 0.7   # turning is slower while boosting so fast turns make wider arcs

# enemy shark
ENEMY_SHARK_IMAGE = "great_white_shark.webp"   # placeholder: reuses the player's sprite until a distinct enemy asset exists
ENEMY_SHARK_LENGTH = 200          # bigger than the player's 150 so it reads as a real threat
ENEMY_SHARK_IDLE_SPEED = 60       # drift speed with no target in range
ENEMY_SHARK_CRUISE_SPEED = 350    # faster than the player's cruise speed,
ENEMY_SHARK_ACCELERATION = 500    # pixels/second^2 speeding up
ENEMY_SHARK_DECELERATION = 350    # pixels/second^2 slowing down
ENEMY_SHARK_TURN_RATE = 2.4       # radians/second, slower than the player's turn rate

# enemy shark damage
ENEMY_SHARK_DAMAGE = MAX_HEALTH * 0.1          # health lost per bite
ENEMY_SHARK_ATTACK_COOLDOWN = 1.0              # seconds between bites on the same contact, so standing in it doesn't melt health instantly
ENEMY_SHARK_SMELL_RADIUS = 1500
ENEMY_SHARK_PUSH_SPEED = 400
ENEMY_SHARK_KNOCKBACK_DISTANCE = 80
ENEMY_SHARK_KNOCKBACK_SPEED = 600      # pixels/second it plays out at (80/600 ≈ 0.13s, ~8 frames at 60fps)

# timers
TIMER_POSITION_X = 285                      # Horizontal position of center of boost timer
TIMER_POSITION_Y = SCREEN_HEIGHT - 46       # Vertical position of center of boost timer
TIMER_RADIUS = 20                           # Radius of boost timer
TIMER_THICKNESS = 8                         # Thickness of circle outline border

SCORE_POSITION_X = SCREEN_WIDTH - 100
SCORE_POSITION_Y = SCREEN_HEIGHT - 20

# fish movement
FISH_LENGTH = 50
FISH_IDLE_SPEED = 50
FISH_TURN_RATE= 8.0
FISH_ACCELERATION = 200
FISH_DECELERATION = 100

# fish pathing
FISH_PATH = [(-150, 50), (150, 50),
             (-150, -50), (150, -50)]

# camera
CAMERA_SMOOTHING = 6.0    # how quickly camera catches up to the shark

# sky
SKY_HORIZON = (182, 224, 245)     # pale blue right above the water
SKY_TOP = (88, 150, 222)          # deeper blue at the top of the world
SURFACE_LINE = (230, 248, 255)    # white line where the water meets the sky

# HUD
PANEL_COLOR = (0, 20, 40, 150)    # see through backing behind HUD text (R, G, B, alpha)
TEXT_COLOR = (220, 235, 245)      # light text color
BAR_COLOR = (255, 255, 255, 40)   # color of faint box that shows bar's full length
SPEED_COLOR = (90, 200, 255)      # speed bar while cruising
BOOST_COLOR = (255, 170, 60)      # speed bar while boosting

# Panel layouts
PANEL_LEFT = 12                   # left edge of the gauge's backing panel
PANEL_WIDTH = 240                 # width of the backing panel
SMALL_PANEL_WIDTH = 75            # width of the smaller panel
PANEL_HEIGHT = 28                 # height of the panel

# Progress bars
BAR_LEFT = 40                     # where the bar starts
BAR_WIDTH = 200                   # length of the bar when full
BAR_HEIGHT = 14                   # thickness of the bar

# Bottom of the gauges (distance from top of screen)
HEALTH_GAUGE_BOTTOM = 40           
SPEED_GAUGE_BOTTOM = 80            
DEPTH_GAUGE_BOTTOM = 120

# Icon image files
DEPTH_ICON = "depth_icon.png"
SPEED_ICON = "speedometer.png"
HEALTH_ICON = "heart.webp"

# Icon Image Bounds Defined
DEPTH_ICON_IMAGE_BOUNDS = arcade.LBWH(PANEL_LEFT + 4, SCREEN_HEIGHT - DEPTH_GAUGE_BOTTOM + 4, 20, 20)
SPEED_ICON_IMAGE_BOUNDS = arcade.LBWH(PANEL_LEFT + 4, SCREEN_HEIGHT - SPEED_GAUGE_BOTTOM + 4, 20, 20)
HEALTH_ICON_IMAGE_BOUNDS = arcade.LBWH(PANEL_LEFT + 4, SCREEN_HEIGHT - HEALTH_GAUGE_BOTTOM + 4, 20, 20)

# Controls info text and location 
CONTROLS_TEXT = "Mouse: swim toward the cursor      WASD / Arrows: steer      Click / Space / Shift: boost      Esc: menu"
CONTROLS_HEIGHT = 40             # height of the strip behind the controls text

# bubbles
BUBBLE_SPAWN_RATE = 4     # new ambient bubbles per second
BUBBLE_MAX = 150           # hard cap on how many exist at once
BUBBLE_MIN_SIZE = 6        # smallest bubble diameter in pixels
BUBBLE_MAX_SIZE = 24       # largest bubble diameter in pixels
BUBBLE_MIN_RISE = 40       # rise speed of the smallest bubbles (pixels per second)
BUBBLE_MAX_RISE = 120      # rise speed of the largest bubbles
BUBBLE_SWAY = 10           # sideways sway distance in pixels
BUBBLE_FADE_IN = 0.6       # seconds to fade in after spawning
BUBBLE_OFF_KILL = 150      # how far off-screen a bubble can drift before it's removed

# menus (main menu, game over, leaderboard)
TITLE_COLOR = (255, 255, 255)        # big headings
HIGHLIGHT_COLOR = (255, 200, 90)     # the player's own row on the leaderboard, and warnings
OVERLAY_COLOR = (0, 20, 40, 200)     # dark see-through layer over the last frame of a finished game
BUTTON_WIDTH = 220                   # width of every menu button in pixels
BUTTON_SPACING = 20                  # gap between buttons in pixels
NAME_MAX_LENGTH = 16                 # longest name a player can type

# leaderboard
LEADERBOARD_SIZE = 10                # how many of the best scores are listed
# Firebase key for the team's online leaderboard. It's secret, so .gitignore keeps it out of git:
# put your copy in the hungry_shark folder. Without it, scores are saved in LEADERBOARD_FILE
CREDENTIALS_FILE = Path(__file__).resolve().parent.parent / "credentials.json"
LEADERBOARD_FILE = Path(__file__).resolve().parent.parent / "leaderboard.json"
