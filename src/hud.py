"""
The heads-up display drawn over the game: health, speed and depth gauges, the score,
the controls strip, and the Timer behind the boost ring
"""

import math

import arcade

from constants import (BAR_COLOR, BAR_HEIGHT, BAR_LEFT, BAR_WIDTH, BOOST_COLOR, BOOST_SPEED,
                       CLOCK_POSITION_X, CLOCK_POSITION_Y, CONTROLS_HEIGHT, CONTROLS_TEXT,
                       DEPTH_GAUGE_BOTTOM, DEPTH_ICON, DEPTH_ICON_IMAGE_BOUNDS,
                       HEALTH_GAUGE_BOTTOM, HEALTH_ICON, HEALTH_ICON_IMAGE_BOUNDS, IMAGES,
                       MAX_HEALTH, PANEL_COLOR, PANEL_HEIGHT, PANEL_LEFT, PANEL_WIDTH,
                       PIXELS_PER_METER, SCORE_POSITION_X, SCORE_POSITION_Y, SCREEN_HEIGHT,
                       SCREEN_WIDTH, SMALL_PANEL_WIDTH, SPEED_COLOR, SPEED_GAUGE_BOTTOM,
                       SPEED_ICON, SPEED_ICON_IMAGE_BOUNDS, TEXT_COLOR, TIMER_THICKNESS)


class Hud:
    """The gauges, score and controls strip, drawn on top of the game every frame"""
    def __init__(self, shark):
        self.shark = shark
        # Controls text drawn at bottom of screen
        self.controls_text = arcade.Text(CONTROLS_TEXT, SCREEN_WIDTH / 2, CONTROLS_HEIGHT / 2,
                                         TEXT_COLOR, 12, anchor_x="center", anchor_y="center")

        # Icons are loaded once here
        # loading an image means reading the image file
        # which takes too much time to do per frame
        self.speed_icon = arcade.load_texture(IMAGES / SPEED_ICON)
        self.depth_icon = arcade.load_texture(IMAGES / DEPTH_ICON)
        self.health_icon = arcade.load_texture(IMAGES / HEALTH_ICON)

        # Text objects are also built once
        # each frame only the text changes
        speed_panel_top = SCREEN_HEIGHT - SPEED_GAUGE_BOTTOM + PANEL_HEIGHT
        self.speed_tracker = arcade.Text("", BAR_LEFT + BAR_WIDTH / 2,
                                         speed_panel_top - PANEL_HEIGHT / 2 + 1,
                                         TEXT_COLOR, 12, bold=True, anchor_x="center",
                                         anchor_y="center")
        self.depth_label = arcade.Text("", PANEL_LEFT + 30,
                                       SCREEN_HEIGHT - DEPTH_GAUGE_BOTTOM + PANEL_HEIGHT / 2 + 1,
                                       TEXT_COLOR, 12, bold=True, anchor_y="center")
        self.score_tracker = arcade.Text("", SCORE_POSITION_X, SCORE_POSITION_Y,
                                         TEXT_COLOR, 12, bold=True, anchor_x="right")
        self.game_clock = arcade.Text("", CLOCK_POSITION_X, CLOCK_POSITION_Y,
                                         TEXT_COLOR, 12, bold=True, anchor_x="right")

    def draw_hud(self):
        """Draw all elements of the hud"""
        self.draw_speed_gauge()
        self.draw_health_gauge()
        self.draw_depth_gauge()
        self.draw_score_tracker()
        self.draw_game_clock()
        self.draw_controls()
        self.shark.boost_timer.draw()

    def draw_score_tracker(self):
        """shark's score in the top right corner"""
        # Update the score tracker to reflect the shark's current score
        self.score_tracker.text = f"Score: {self.shark.score}"

        # Draw score tracker
        self.score_tracker.draw()

    def draw_game_clock(self):
        """draw a clock that indicates time alive"""
        # Update the game clock
        minutes, seconds = divmod(int(self.shark.time_alive), 60)
        self.game_clock.text = f"{minutes}:{seconds:02d}"

        # Draw the game clock
        self.game_clock.draw()

    @staticmethod
    def draw_panel(gauge_bottom, width):
        """
        See-through panel behind a gauge, so it's readable over the sky or water
        gauge_bottom is how far down from the top of the screen its bottom edge is
        Returns its bottom edge in screen pixels
        """
        bottom = SCREEN_HEIGHT - gauge_bottom
        arcade.draw_lrbt_rectangle_filled(PANEL_LEFT, PANEL_LEFT + width, bottom,
                                          bottom + PANEL_HEIGHT, PANEL_COLOR)
        return bottom

    def draw_bar(self, gauge_bottom, fraction, color):
        """A panel with a bar on it, filled fraction (0 to 1) of the way in color"""
        panel_bottom = self.draw_panel(gauge_bottom, PANEL_WIDTH)

        # bar centered vertically in the panel
        bar_bottom = panel_bottom + (PANEL_HEIGHT - BAR_HEIGHT) / 2
        bar_top = bar_bottom + BAR_HEIGHT

        # faint track showing the bar's full length
        arcade.draw_lrbt_rectangle_filled(BAR_LEFT, BAR_LEFT + BAR_WIDTH, bar_bottom, bar_top,
                                          BAR_COLOR)
        if fraction > 0:   # zero width rectangle has nothing to be drawn
            arcade.draw_lrbt_rectangle_filled(BAR_LEFT, BAR_LEFT + BAR_WIDTH * fraction,
                                              bar_bottom, bar_top, color)

    def draw_speed_gauge(self):
        """A bar in the top-left corner that fills up as the shark speeds up"""
        # empty when still, full at top boost speed, orange while boosting and blue otherwise
        fraction = min(1.0, self.shark.speed / BOOST_SPEED)
        color = BOOST_COLOR if self.shark.boosting else SPEED_COLOR
        self.draw_bar(SPEED_GAUGE_BOTTOM, fraction, color)

        # the speed in m/s written over the bar
        self.speed_tracker.text = f"{int(self.shark.speed / PIXELS_PER_METER)} m/s"
        self.speed_tracker.draw()
        arcade.draw_texture_rect(self.speed_icon, SPEED_ICON_IMAGE_BOUNDS)

    def draw_depth_gauge(self):
        """Displays the shark's depth in meters"""
        self.draw_panel(DEPTH_GAUGE_BOTTOM, SMALL_PANEL_WIDTH)
        self.depth_label.text = f"{int(self.shark.get_depth())} m"
        self.depth_label.draw()
        arcade.draw_texture_rect(self.depth_icon, DEPTH_ICON_IMAGE_BOUNDS)

    def draw_health_gauge(self):
        """A bar in the top-left corner that visualizes how much health the shark has"""
        # empty when dead (game ends), full at max health
        # never below 0: health can dip below 0 on the frame the shark dies,
        # and a rectangle with negative width would crash
        fraction = max(0.0, self.shark.health / MAX_HEALTH)
        self.draw_bar(HEALTH_GAUGE_BOTTOM, fraction, self.health_bar_color(fraction))
        arcade.draw_texture_rect(self.health_icon, HEALTH_ICON_IMAGE_BOUNDS)

    @staticmethod
    def health_bar_color(fraction):
        """Using the fraction of sharks health, changes the health bar color"""
        if fraction > 0.5:      # Full green, add red
            red = int(255 * (1 - fraction) * 2)
            green = 255
        else:
            red = 255           # Full red, remove green
            green = int(255 * fraction * 2)
        return (red, green, 0)

    def draw_controls(self):
        """A strip along the bottom of the screen listing the controls"""
        arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, CONTROLS_HEIGHT, PANEL_COLOR)
        self.controls_text.draw()


class Timer:
    """Timer that tracks boost and cooldown"""
    def __init__(self, duration=0, remaining=0, x=0, y=0, radius=0):
        self.duration = duration        # Max duration
        self.remaining = remaining      # Remaining time
        self.x = x                      # Horizontal position
        self.y = y                      # Vertical position
        self.radius = radius            # Radius

    def update(self, delta_time):
        """Update the timer using elapsed frame time."""
        self.remaining = max(0, self.remaining - delta_time)

    def recharge(self, delta_time):
        """Recharge the timer using elapsed frame time"""
        self.remaining = min(self.duration, self.remaining + delta_time)

    @property
    def progress(self):
        """Progress is the fraction of time left on the timer"""
        if self.duration > 0:   # Avoid divide by 0
            return self.remaining / self.duration
        return 0

    @property
    def angle(self):
        """Returns the remaining angle in radians"""
        return 2 * math.pi * self.progress

    @property
    def is_finished(self):
        """Returns true if timer is finished"""
        return self.remaining <= 0

    def reset(self):
        """Resets the timer to its max duration"""
        self.remaining = self.duration

    def draw(self):
        """Draws an arc outline that shows the player how much boost they
           have left in their tank (a full ring when the tank is full)"""
        # Remaining timer arc
        if self.remaining > 0:
            start_angle = 90
            end_angle = start_angle - math.degrees(self.angle)

            arcade.draw_arc_outline(
                self.x, self.y,                 # Position
                # Arcs are drawn using width and height, not radius
                # Visually adjust size by subtracting the thickness of the border
                self.radius * 2 - TIMER_THICKNESS, self.radius * 2 - TIMER_THICKNESS,
                BOOST_COLOR,                    # Color
                end_angle, start_angle,         # Size of arc
                border_width=TIMER_THICKNESS    # Thickness
            )
