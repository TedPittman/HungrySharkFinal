import math
import arcade

from constants import TIMER_THICKNESS, BOOST_COLOR

class Timer:
    """Timer that tracks boost and cooldown"""
    def __init__(self, duration=0, remaining=0, x=0, y=0, radius=0):
        self.duration = duration        # Max duration
        self.remaining = remaining      # Remaning time
        self.x = x                      # Horiziontal position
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
        else:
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
        """Draws a circluar outline to act as a baground for the timer
           and an arc outline that shows the player how much boost they 
           have left in their tank"""
        
        # Unsure about this
        """ 
        # Background circle
        arcade.draw_circle_outline(
            self.x, self.y, self.radius,
            arcade.color.DARK_GRAY, border_width=TIMER_THICKNESS - 1
        )"""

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