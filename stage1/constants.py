"""
Tuning values

"""

from pathlib import Path

# Folder that holds the PNG images
IMAGES = Path(__file__).resolve().parent.parent / "images"

# window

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

# shark movement
SHARK_LENGTH = 150        # how long the shark appears on screen in pixels
IDLE_SPEED = 45           # gentle drift when there's no input (never fully stops)
CRUISE_SPEED = 280        # normal top speed in pixels per second
BOOST_SPEED = 560         # top speed while boosting
ACCELERATION = 650        # how quickly speed rises in pixels per second
DECELERATION = 420        # how quickly speed falls in pixels per second
TURN_RATE = 3.6           # fastest the shark can turn in radians per second (3.6 ~= 206 degrees)
BOOST_TURN_FACTOR = 0.7   # turning is slower while boosting so fast turns make wider arcs
MOUSE_DEAD_ZONE = 40      # cursor closer than this to the shark means "slow down"
MOUSE_FULL_SPEED = 260    # cursor this far from the shark or farther means full speed

# camera
CAMERA_SMOOTHING = 6.0    # how quickly camera catches up to the shark

# sky
SKY_HORIZON = (182, 224, 245)     # pale blue right above the water
SKY_TOP = (88, 150, 222)          # deeper blue at the top of the world
SURFACE_LINE = (230, 248, 255)    # white line where the water meets the sky

# HUD
# drawn in screen pixels on top of the game
HUD_PANEL = (0, 20, 40, 150)      # see through backing behind HUD text (R, G, B, alpha)
HUD_TEXT = (220, 235, 245)        # light text color
SPEED_COLOR = (90, 200, 255)      # speed bar while cruising
BOOST_COLOR = (255, 170, 60)      # speed bar while boosting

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
