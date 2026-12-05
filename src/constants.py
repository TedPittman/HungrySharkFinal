"""
Tuning values

"""

import math
from pathlib import Path
import arcade

# Folder that holds the PNG images
IMAGES = Path(__file__).resolve().parent.parent / "images"
SOUNDS = Path(__file__).resolve().parent.parent / "sounds"
EATING_SOUND_FILE = SOUNDS / "freesound_community-eating-sound-effect-36186 (1).mp3"
EXPLOSION_SOUND_FILE = SOUNDS / "universfield-cartoon-explosion-567193.mp3"
WATER_SPLASH_SOUND_FILE = SOUNDS / "universfield-water-splash-229315.mp3"
MENU_THEME_FILE = SOUNDS / "Theme Song By Lucas Eggers.mp3"

# map made in Tiled: open this file in Tiled to edit caves, rocks, props, vents,
# the sky and water line, clouds and seagulls (see level.py for its layers)
MAP_FILE = Path(__file__).resolve().parent.parent / "maps" / "ocean.tmj"

# rock from the map
# every outline on the rock layer is rock, unless it has a custom property "material" set to
# one of the other names here (the beach is sand, the pier and shipwreck are wood)
# colors for each: (near the sea floor, near the surface, outline)
MATERIAL_COLORS = {
    "rock": ((34, 40, 52), (92, 100, 116), (128, 136, 150)),
    "sand": ((196, 186, 146), (233, 223, 179), (247, 237, 190)),   # same as the sand tiles
    "wood": ((60, 40, 24), (138, 96, 58), (96, 66, 40)),
}
VENT_GLOW_COLOR = (255, 120, 40, 170)  # orange glow of volcanic vents (R, G, B, alpha: 0 =
                                       # invisible, 255 = solid)

# window

MAXIMIZED = True                                    # start with the window maximized (False:
                                                    # SCREEN_WIDTH x SCREEN_HEIGHT)
# Everything is laid out for this screen size. In a bigger window it's scaled up to fill it,
# keeping its shape, so the game looks the same at any window size, just bigger
SCREEN_WIDTH = 1280                                 # window width, in pixels
SCREEN_HEIGHT = 720                                 # window height, in pixels
SCREEN_TITLE = "Hungry Shark Remake"   # text shown in the title bar
BACKGROUND_COLOR = (20, 92, 148)                    # ocean blue: the menus' background, and the
                                                    # water's color at DEEP_WATER_HEIGHT (R, G, B)

# world
# World coordinates are in pixels with (0, 0) at bottom-left corner and
# y growing upward, x growing to the right

TILE_SIZE = 128                   # each sand tile image is 128 x 128 pixels
# the width of the world, the water's surface (SURFACE_Y) and the top of the world
# (WORLD_HEIGHT) all come from the map, so they're in level.py
# Nothing can swim lower than this: the top of the two rows of sand along the very bottom
# of the world (where the map's sand layer has them; rock covers the rest of the bottom)
# wavy edge on the top tile starts a little
# below the top of the image, so subtract a few pixels
FLOOR_Y = 2 * TILE_SIZE - 12
# the water gets darker the deeper it is: it fades from SHALLOW_WATER_COLOR at the surface to
# BACKGROUND_COLOR at DEEP_WATER_HEIGHT, and on to DEEP_WATER_COLOR at the very bottom (the abyss)
SHALLOW_WATER_COLOR = (44, 136, 182)
DEEP_WATER_HEIGHT = 12 * TILE_SIZE
DEEP_WATER_COLOR = (4, 24, 46)

# shark picture
SHARK_IMAGE = "great_white_shark.webp"
# which way shark in picture is facing
SHARK_IMAGE_FACES_LEFT = True

# fish picture
FISH_1_IMAGE = "fish_1.webp"
FISH_1_IMAGE_FACES_LEFT = True

# shark tail animation: back of the picture is bent into a side to side tail beat
SHARK_TAIL_FRAMES = 16        # pictures in one tail beat (more is smoother)
SHARK_TAIL_START = 0.42       # where the body starts bending (fraction of its length from the nose)
SHARK_TAIL_TURN = 55          # degrees the tail fin turns toward or away from us at each sweep end
SHARK_TAIL_BEATS_IDLE = 0.8   # tail beats per second while drifting (slowest rate it beats)
SHARK_TAIL_BEATS_CRUISE = 2.2 # tail beats per second at cruise speed (faster while boosting)

# the player's trail, which enemy sharks follow around corners 
SHARK_TRAIL_SPACING = 60      # a point every this many pixels
SHARK_TRAIL_POINTS = 30       # only the newest this many are kept

# fish tail animation (made the same way as the shark's see tail_animation.py)
FISH_TAIL_START = 0.45        # fish's tail is a bigger part of its body so it bends further forward
FISH_TAIL_TURN = 75           # degrees the tail fin turns at each sweep end
FISH_TAIL_BEATS_IDLE = 2.0    # tail beats per second while swimming around
FISH_TAIL_BEATS_FLEE = 5.0    # tail beats per second at flee speed

# shark movement
SHARK_LENGTH = 150        # how long the shark appears on screen in pixels
SHARK_IDLE_SPEED = 45     # gentle drift when there's no input (never fully stops)
SHARK_CRUISE_SPEED = 280  # normal top speed in pixels per second
SHARK_ACCELERATION = 550  # how quickly speed rises in pixels per second
SHARK_DECELERATION = 420  # how quickly speed falls in pixels per second
SHARK_TURN_RATE = 3.6     # fastest the shark can turn in radians per second (3.6 ~= 206 degrees)
MOUSE_DEAD_ZONE = 40      # cursor closer than this to the shark means "slow down"
MOUSE_FULL_SPEED = 260    # cursor this far from the shark or farther means full speed
PIXELS_PER_METER = 30     # How many pixels the shark has to move up or down before depth changes by
                          # 1 meter
# PIXELS_PER_METER is set to thirty because the shark is 150 pixels and great white sharks are
# around 5 meters avg

# getting unstuck: when rock stops the shark and it's barely moving for a moment,
# it backs out tail first and then turns around (see Shark.check_if_stuck)
STUCK_TIME = 0.4          # seconds of being blocked by rock and barely moving before the shark
                          # counts as stuck
STUCK_FRACTION = 0.2      # "barely moving": covering less than this fraction of the distance its
                          # speed should cover
BACK_OUT_TIME = 0.3       # seconds the shark backs up tail first before it turns around
BACK_OUT_SPEED = 200      # speed while backing out, in pixels per second
BACK_OUT_GIVE_UP = 2.0    # if it still can't turn around after this many seconds the player gets
                          # control back

# jumping out of the water: the shark is out of the water whenever its center is above SURFACE_Y
GRAVITY = 1100            # how quickly the shark falls once it's out of the water, in pixels per
                          # second per second
WATER_ENTRY_DAMPING = 0.7 # hitting the water keeps this fraction of the shark's speed
SPLASH_MIN_SPEED = 120    # crossing the surface slower than this (up or down, pixels per second)
                          # makes no splash
SPLASH_FULL_SPEED = 650   # crossing it this fast or faster makes the biggest splash

# shark hitbox for eating
SHARK_EAT_HIT_BOX_POINTS = [(200, -50), (300, -50), (300, 25), (200, 50)]

# health and score
MAX_HEALTH = 1000         # Shark's starting and max health
KILL_FACTOR = 25          # health lost per second = speed / KILL_FACTOR
HUNGER_GROWTH = 0.005     # the shark gets hungrier the longer the game goes on: the health
                          # drain is multiplied by 1 at the start, and the multiplier grows by
                          # this much every second (2 after 100 seconds, 3 after 200)
FISH_SCORE = 100          # Score achieved by eating a fish
FISH_HEALTH_BONUS = 20    # Health gained by eating a fish

# boosting
MAX_BOOST = 5             # Max number of seconds player can boost for consecutively
BOOST_SPEED = 500         # top speed while boosting
COOLDOWN = 2              # Cooldown time before boost begins to recharge
BOOST_TURN_FACTOR = 0.7   # turning is slower while boosting so fast turns make wider arcs

# boost timer
TIMER_POSITION_X = 285                      # Horizontal position of center of boost timer
TIMER_POSITION_Y = SCREEN_HEIGHT - 46       # Vertical position of center of boost timer
TIMER_RADIUS = 20                           # Radius of boost timer
TIMER_THICKNESS = 8                         # Thickness of circle outline border

# ENEMY SHARK
ENEMY_SHARK_LENGTH = 200          # bigger than the player's 150 so it reads as a real threat
ENEMY_SHARK_CRUISE_SPEED = 300    # just faster than the player's cruise speed (280)
ENEMY_SHARK_ACCELERATION = 500    # pixels/second^2 speeding up
ENEMY_SHARK_DECELERATION = 350    # pixels/second^2 slowing down
ENEMY_SHARK_TURN_RATE = 2.4       # radians/second, slower than the player's turn rate

# attacking and damage
ENEMY_SHARK_DAMAGE = MAX_HEALTH * 0.1  # health lost per bite
ENEMY_SHARK_ATTACK_COOLDOWN = 2.0      # seconds between possible bites 

# lunging
ENEMY_SHARK_LUNGE_RANGE = 300          # lunges at a player when within this distance...
ENEMY_SHARK_LUNGE_AIM = math.radians(25)   # ...and within this angle of where it's heading
ENEMY_SHARK_LUNGE_WINDUP = 0.6         # seconds that it slows down before lunge
ENEMY_SHARK_LUNGE_WINDUP_SLOWDOWN = 0.4    # fraction of its speed during the warning
ENEMY_SHARK_LUNGE_SPEED = 600          # burst speed, faster than the player's boost
ENEMY_SHARK_LUNGE_TIME = 0.6           # seconds the burst lasts
ENEMY_SHARK_LUNGE_COOLDOWN = 3.0       # seconds before it can lunge again
ENEMY_SHARK_BITE_RECOIL = 0.5          # its speed drops to this fraction of cruise the moment it
                                       # bites, then it speeds back up as usual

# knockback
ENEMY_SHARK_PUSH_SPEED = 400           # speed at which enemy pushes player
ENEMY_SHARK_KNOCKBACK_DISTANCE = 120   # distance that enemy collision knocks player back
ENEMY_SHARK_KNOCKBACK_SPEED = 400      # pixels/second for knockback

# chasing 
ENEMY_SHARK_LOST_SIGHT_TIME = 1.5      # if shark can't see player for this much time, it gives up
ENEMY_SHARK_SIGHT_STEP = 50            # line of sight checks for rock every this many pixels
ENEMY_SHARK_HALF_WIDTH = 50            # it swims straight at something only when the path is clear
                                       # this far either side of center 
ENEMY_SHARK_RETARGET_TIME = 0.15       # seconds between picking what to swim at during a chase
                                       # constant checks are expensive
ENEMY_SHARK_CORNER_SLOWDOWN = 0.2      # slows to this fraction of its speed for a sharp turn
                                       # (slower = tighter turns, so it doesn't swing into rock)

# patrolling 
ENEMY_SHARK_PATROL_SPEED = 150         # swimming speed around its route
ENEMY_SHARK_RETURN_SPEED = 200         # swimming speed back along its trail after a chase
ENEMY_SHARK_WAYPOINT_RADIUS = 80       # this close to a route corner or trail point counts as there
ENEMY_SHARK_TRAIL_SPACING = 60         # while chasing it drops a trail point this many pixels apart

# spawning
ENEMY_SHARK_MIN_SPAWN_DISTANCE = 2000  # the shark (re)spawns at a route corner at least this far
                                       # from the player
ENEMY_SHARK_OFFSCREEN_MARGIN = 200     # how far past the screen edge counts as off screen
ENEMY_SHARK_RELOCATE_TIME = 30.0       # a shark that hasn't chased the player for this many
                                       # seconds is moved (out of sight) to the patrol route
                                       # nearest the player

ENEMY_SHARK_MINE_HITS = 3              # mines the enemy shark has to swim into before it dies
                                       # (each one goes off and is gone from the map)
ENEMY_SHARK_KILL_SCORE = 500           # score for luring the enemy shark into its last mine
ENEMY_SHARK_RESPAWN_TIME = 20          # seconds after the mines get it before a new one appears

# seagulls flying over the water (see seagulls.py)
# where they are, how big and how fast is set in the map: pictures on its "seagulls" layer
SEAGULL_SCORE = 250           # score for catching one
SEAGULL_HEALTH_BONUS = 100    # health for catching one
SEAGULL_RESPAWN_TIME = 6.0    # seconds before an eaten seagull flies back in where it was placed

# fish movement
FISH_LENGTH = 50
FISH_IDLE_SPEED = 75
FISH_FLEE_SPEED = 200
FISH_TURN_RATE = 8.0
FISH_ACCELERATION = 200
FISH_DECELERATION = 100

# fish pathing
FISH_PATH = [(-150, 25), (150, 25),
             (-150, -25), (150, -25)]

FISH_ESCAPE_RADIUS = 300               # Radius for when fish will try to escape shark
FISH_FLEE_DISTANCE = 300               # how far away the fish's flee point is
FISH_FLEE_SPREAD = math.radians(25)    # spread of angle the fish will flee

# anglerfish: slow, rare prey down in the caves (anglerfish.py)
ANGLERFISH_IMAGE = "Angler_Fish.webp"
ANGLERFISH_IMAGE_FACES_LEFT = True
ANGLERFISH_LENGTH = 110
ANGLERFISH_IDLE_SPEED = 35
ANGLERFISH_FLEE_SPEED = 140      # slower than the shark, so it's easy to catch once found
ANGLERFISH_PATH = [(-80, 0), (80, 0)]
ANGLERFISH_ESCAPE_RADIUS = 200
ANGLERFISH_SCORE = 400           # worth four normal fish
ANGLERFISH_HEALTH = 200
ANGLERFISH_COUNT = 3             # how many swim in the trench at once
ANGLERFISH_LURE = (72, 57)       # the lure's glowing tip in the picture, in pixels from top left
ANGLERFISH_LURE_COLOR = (255, 230, 140)
ANGLERFISH_GLOW_RADIUS = 26      # pixels

# mines (placed on the "mines" layer in Tiled)
MINE_IMAGE = "mine.png"   # picture in the images folder
MINE_WIDTH = 60           # how wide a mine appears on screen in pixels
MINE_DAMAGE = 200         # health lost when the shark touches one

# camera
CAMERA_SMOOTHING = 6.0    # how quickly camera catches up to the shark

# sky
SKY_HORIZON = (182, 224, 245)     # pale blue right above the water
SKY_TOP = (88, 150, 222)          # deeper blue at the top of the world
FOAM_COLOR = (230, 248, 255)      # white foam along the tops of the waves, and the splash
# where clouds float and how fast they drift is set in the map: pictures on its "clouds" layer

# waves along the water line (see Level._build_waves)
WAVE_LENGTH = 256                 # distance from one wave crest to the next, in pixels
WAVE_SPEED = 38                   # how fast the waves roll right, pixels per second (a fainter line
                                  # behind rolls left)

# sunlight shining down through the water from the surface (see Level._build_sunlight)
SUNLIGHT_COLOR = (215, 245, 255, 60)  # color of the light at the top of a beam (R, G, B, alpha:
                                      # 0 = invisible, 255 = solid); it fades out below that
SUNLIGHT_LENGTH = 1700            # how far down the beams reach, in pixels
SUNLIGHT_LEAN = 420               # how far right the bottom of a beam is from its top, in pixels
SUNLIGHT_WIDTH = (120, 320)       # narrowest and widest a beam can be, in pixels
SUNLIGHT_SPACING = 320            # distance from one beam to the next, in pixels
SUNLIGHT_PARALLAX = 0.5           # how fast the beams slide past compared with the water
                                  # (1 = same speed, smaller looks further away)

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

# score listing position
SCORE_POSITION_X = SCREEN_WIDTH - 20        # distance from right of screen
SCORE_POSITION_Y = SCREEN_HEIGHT - 30       # distance from top of screen

CLOCK_POSITION_X = SCORE_POSITION_X         # aligned with score
CLOCK_POSITION_Y = SCORE_POSITION_Y - 20    # vertical gap between score and clock

# Icon image files
DEPTH_ICON = "depth_icon.png"
SPEED_ICON = "speedometer.png"
HEALTH_ICON = "heart.webp"

# Icon Image Bounds Defined
DEPTH_ICON_IMAGE_BOUNDS = arcade.LBWH(PANEL_LEFT + 4, SCREEN_HEIGHT - DEPTH_GAUGE_BOTTOM + 4,
                                      20, 20)
SPEED_ICON_IMAGE_BOUNDS = arcade.LBWH(PANEL_LEFT + 4, SCREEN_HEIGHT - SPEED_GAUGE_BOTTOM + 4,
                                      20, 20)
HEALTH_ICON_IMAGE_BOUNDS = arcade.LBWH(PANEL_LEFT + 4, SCREEN_HEIGHT - HEALTH_GAUGE_BOTTOM + 4,
                                       20, 20)

# Controls info text and location
CONTROLS_TEXT = ("Mouse: swim toward the cursor      WASD / Arrows: steer      "
                 "Click / Space / Shift: boost      Esc: menu")
CONTROLS_HEIGHT = 40             # height of the strip behind the controls text

# bubbles
BUBBLE_SPAWN_RATE = 4     # new ambient bubbles per second
BUBBLE_MAX = 150           # no new ambient bubbles while this many exist not counting vents'
AMBIENT_BUBBLE_SIZE = (3, 8)   # smallest and largest diameter of the bubbles drifting around
BUBBLE_MIN_SIZE = 6        # smallest diameter of the vents' and splashes' bubbles, in pixels
# bigger bubbles rise faster: one BUBBLE_MIN_SIZE across rises at BUBBLE_MIN_RISE, one
# BUBBLE_MAX_SIZE across at BUBBLE_MAX_RISE, and other sizes in proportion
BUBBLE_MAX_SIZE = 24
BUBBLE_MIN_RISE = 40       # pixels per second
BUBBLE_MAX_RISE = 120
BUBBLE_SWAY = 10           # sideways sway distance in pixels
BUBBLE_FADE_IN = 0.6       # seconds to fade in after spawning
BUBBLE_OFF_KILL = 150      # how far off screen a bubble can drift before it's removed
SHARK_BUBBLES_SWIM = 5     # bubbles per second off the shark's tail while it swims
SHARK_BUBBLES_BOOST = 15   # bubbles per second off its tail while it boosts
SHARK_BUBBLE_SIZE = (2, 4) # smallest and largest diameter of those bubbles in pixels
SHARK_BUBBLE_LIFE = 2.0    # seconds each of those bubbles lasts before it pops

# menus (main menu, game over, leaderboard)
TITLE_COLOR = (255, 255, 255)        # big headings
HIGHLIGHT_COLOR = (255, 200, 90)     # the player's own row on the leaderboard, and warnings
OVERLAY_COLOR = (0, 20, 40, 200)     # dark see-through layer over the last frame of a finished game
BUTTON_WIDTH = 220                   # width of every menu button in pixels
BUTTON_SPACING = 20                  # gap between buttons in pixels
NAME_MAX_LENGTH = 16                 # longest name a player can type

# leaderboard
LEADERBOARD_SIZE = 10                # how many players are listed, the best game first
ROW_HOVER_COLOR = (255, 255, 255, 30)  # behind the leaderboard row under the mouse
# Firebase key for the team's online leaderboard. It's secret, so .gitignore keeps it out of git:
# put your copy in the hungry_shark folder. Without it, scores are saved in LEADERBOARD_FILE
CREDENTIALS_FILE = Path(__file__).resolve().parent.parent / "credentials.json"
LEADERBOARD_FILE = Path(__file__).resolve().parent.parent / "leaderboard.json"

# particle colors
EAT_COLOR = (200, 200, 200)
