"""
tail beat swimming animation made from the shark's single still picture

the shark is one photo so instead of drawing every frame by hand this cuts the
back of the body into thin up and down strips, changes each strip a little,
then glues them back together side by side

real shark sweeps its tail side to side which from where we watch means toward
us and away from us
so in each frame every strip gets a swing: how far that bit of tail is swung
toward us up to 1 or away from us down to -1
- the more a strip is swung either way the narrower it gets (we see it more edge on)
  so the whole tail looks shorter and the tail fin looks thinner
- a strip swung toward us is a little taller and one swung away is a little shorter
- a strip swung away gets darker since it's behind the body

the swing is 0 where the bend starts and biggest at the tail tip, and the tip
moves a little after the rest so the tail ripples like a wave instead of flapping
like a board

frames are made once when the first game starts and reused after that
the fish are bent the same way, just from further forward and with a bigger fin turn
(the settings are passed in, see make_swim_frames)

references for bending a picture into a wave w/ Pillow:
- Pillow's Image docs for crop, resize and paste, the three steps used on every strip
  https://pillow.readthedocs.io/en/stable/reference/Image.html
- ImageOps.deform in the pc-pillow guide with a WaveDeformer example: the same idea
  of bending a picture along a sine wave, done with a mesh of little squares
  https://pc-pillow.readthedocs.io/en/latest/ImageOps/ImageOps_deform.html
"""

import functools
import math
from PIL import Image, ImageEnhance
import arcade
from constants import SHARK_TAIL_FRAMES, SHARK_TAIL_START, SHARK_TAIL_TURN

# how far behind the tail tip runs compared to where the bend starts
# a whole beat is 2 pi so 1.75 is about a third of a beat behind
TIP_DELAY = 1.75
# how much taller the tail tip looks when it's swung all the way toward us
# and shorter when swung all the way away: 0.15 = 15%
NEAR_SIZE = 0.15
# how much darker the tail tip gets when swung all the way away from us
# 0 = not at all 1 = black
SHADE = 0.35
# width of strips the tail gets cut into in pixels
# thinner strips bend more smoothly but take a little longer to make
STRIP_WIDTH = 2


@functools.cache
def make_swim_frames(picture, faces_left, tail_start=SHARK_TAIL_START, tail_turn=SHARK_TAIL_TURN):
    """
    one whole tail beat made from a still picture of a shark or fish (an arcade texture)
    returns (frames facing right, frames facing left) like the shark two pictures
    tail_start: where the body starts bending (fraction of its length from the nose)
    tail_turn: degrees the tail fin turns toward or away from us at each end of a sweep
    functools.cache means the first game makes them and every game after reuses them
    player's shark and the enemy shark share the same ones
    """
    image = picture.image.convert("RGBA")
    hit_box = picture.hit_box_points

    # work on a copy facing left so the nose is always on the left and the tail on the right
    # flipping the picture flips its hit box too, so flip that the same way
    if not faces_left:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        hit_box = [(-x, y) for x, y in hit_box]

    # swung toward us the tail looks taller than in the still picture, so add some
    # see through room above and below so it doesn't get cut off
    # same room on top and bottom so the middle of the picture (and the hit box) stays put
    room = math.ceil(NEAR_SIZE * image.height / 2) + 2
    padded = Image.new("RGBA", (image.width, image.height + 2 * room))
    padded.paste(image, (0, room))

    # where the shark is inside the picture, skipping the see through border around it
    nose, top, tail_tip, bottom = padded.getbbox()
    # where the body starts to bend, and the line running down the middle of the body
    bend_start = round(nose + tail_start * (tail_tip - nose))
    middle_y = (top + bottom) / 2

    frames = []
    for number in range(SHARK_TAIL_FRAMES):
        # how far through the tail beat this frame is: 0 up to almost a full circle (2 pi)
        beat = math.tau * number / SHARK_TAIL_FRAMES
        bent = bend_tail(padded, beat, bend_start, tail_tip, middle_y, tail_turn)
        # every frame keeps the still picture's hit box so bumping into things doesn't wiggle
        # the hash is just a name for the frame in arcade's texture atlas
        frames.append(arcade.Texture(
            bent, hit_box_points=hit_box,
            hash=f"{picture.image_data.hash}-tail-{tail_start}-{tail_turn}-{number}"))

    # the frames face left so mirror them to face right like the still picture in shark.py
    facing_right = tuple(frame.flip_left_right() for frame in frames)
    # then flip those top to bottom for swimming left (see Shark.__init__ for why)
    facing_left = tuple(frame.flip_top_bottom() for frame in facing_right)
    return facing_right, facing_left


def beat_tail(tail_beat, speed, cruise_speed, beats, delta_time):
    """
    how far through its tail beat (0 to 1) a shark or fish is after this frame
    beats is (beats per second while drifting, beats per second at cruise_speed):
    the tail beats faster the faster it swims, but never slower than the drifting rate
    """
    idle_beats, cruise_beats = beats
    beats_per_second = max(idle_beats, cruise_beats * speed / cruise_speed)
    # % 1.0 starts the next beat once this one is finished
    return (tail_beat + beats_per_second * delta_time) % 1.0


def swim_frame(swim_frames, tail_beat):
    """
    the (facing right, facing left) pair of pictures for how far through its tail beat
    a shark or fish is, for point_along_heading in shark.py
    """
    frame = int(tail_beat * len(swim_frames[0]))
    return swim_frames[0][frame], swim_frames[1][frame]


def tail_swing(along, beat):
    """
    how far a bit of the tail is swung toward us up to 1 or away from us down to -1
    along: how far along the tail it is, 0 where the bend starts and 1 at the tail tip
    beat: how far through the tail beat it is 0 to a full circle at 2 pi
    """
    # sin goes toward us, back through the middle, away from us and back again in one beat
    # bits further down the tail run a little behind (TIP_DELAY) so tail ripples like a wave
    # along * along somehow keeps front of the tail almost still and lets the tip swing the most
    return along * along * math.sin(beat - TIP_DELAY * along)


# pylint: disable-next=too-many-arguments, too-many-positional-arguments
def bend_tail(picture, beat, bend_start, tail_tip, middle_y, tail_turn):
    """
    one frame of the tail beat: the picture with its tail cut into strips and
    each strip swung toward or away from us
    picture faces left (tail on the right) and bend_start to tail_tip is the part that bends
    tail_turn is how many degrees the tail turns at a full swing
    """
    frame = picture.copy()
    # wipe the tail off the copy, swung strips get glued back in its place
    frame.paste((0, 0, 0, 0), (bend_start, 0, picture.width, picture.height))

    tail_length = tail_tip - bend_start
    # where the next strip gets glued, it falls behind as strips get narrower
    # so tail looks shorter
    next_x = bend_start
    for x in range(bend_start, tail_tip, STRIP_WIDTH):
        # cut this strip out of the still picture top to bottom
        strip = picture.crop((x, 0, min(x + STRIP_WIDTH, tail_tip), picture.height))

        # how far along the tail this strip is: 0 where the bend starts 1 at the tail tip
        along = (x - bend_start) / tail_length
        swing = tail_swing(along, beat)

        # narrower the more it's swung either way
        # at a full swing it's turned tail_turn degrees
        # cos of the turn is how much of its width we still see
        width = strip.width * math.cos(math.radians(tail_turn) * abs(swing))
        # taller when swung toward us (swing above 0) shorter when away
        height_scale = 1 + NEAR_SIZE * swing

        # glue spot is kept as a decimal so the small width changes add up properly
        # then rounded to whole pixels
        left = round(next_x)
        next_x += width
        right = max(round(next_x), left + 1)
        strip = strip.resize((right - left, round(picture.height * height_scale)))

        # darker when swung away from us (swing below 0), same otherwise
        strip = ImageEnhance.Brightness(strip).enhance(1 - SHADE * max(0.0, -swing))
        # glue it back so the middle line of the body stays where it was
        # a taller strip starts above the top of the picture and paste just cuts that bit off
        frame.paste(strip, (left, round(middle_y - middle_y * height_scale)))
    return frame
