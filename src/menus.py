"""
Screens around the game: main menu, game over and leaderboard

Each screen is an arcade.View
window shows one view at a time and switches between them with show_view()
so these screens and the game never need to import each other

Buttons come from arcade.gui: a UIManager holds them, handles their mouse clicks
and draws them
"""

from dataclasses import replace

import arcade
import arcade.gui

from tail_animation import make_swim_frames
from constants import (BACKGROUND_COLOR, BUTTON_SPACING, BUTTON_WIDTH, HIGHLIGHT_COLOR, IMAGES,
                       LEADERBOARD_SIZE, MENU_THEME_FILE, NAME_MAX_LENGTH, OVERLAY_COLOR,
                       PANEL_COLOR, PIXELS_PER_METER, SCREEN_HEIGHT, SCREEN_WIDTH, SHARK_IMAGE,
                       SHARK_IMAGE_FACES_LEFT, SHARK_TAIL_BEATS_IDLE, TEXT_COLOR, TITLE_COLOR)

CENTER_X = SCREEN_WIDTH / 2
ENTER_KEYS = {arcade.key.ENTER, arcade.key.NUM_ENTER}

# the normal button style with red text, for the Debug Mode button while debug mode is on
DEBUG_ON_STYLE = {state: replace(style, font_color=arcade.color.RED)
                  for state, style in arcade.gui.UIFlatButton.DEFAULT_STYLE.items()}
MENU_THEME = arcade.load_sound(str(MENU_THEME_FILE))


def centered_text(text, y, color=TEXT_COLOR, size=14, bold=False):
    """A line of text centered across the screen at height y"""
    return arcade.Text(text, CENTER_X, y, color, size, bold=bold, anchor_x="center",
                       anchor_y="center")


class Screen(arcade.View):
    """What every menu screen shares: the ocean color background and a column or row of buttons"""
    def __init__(self, buttons_bottom, vertical=True):
        super().__init__(background_color=BACKGROUND_COLOR)
        # screens are laid out for SCREEN_WIDTH x SCREEN_HEIGHT and this camera
        # scales them up to fill the window (see SharkWindow.make_camera in main.py)
        self.camera = self.window.make_camera()
        self.ui = arcade.gui.UIManager()
        # the buttons and their mouse clicks are scaled the same way
        self.ui.camera = self.window.make_camera()
        # The buttons sit in a box centered across the screen
        # buttons_bottom pixels up from the bottom
        # vertical=True stacks them in a column False puts them side by side
        self.buttons = arcade.gui.UIBoxLayout(vertical=vertical, space_between=BUTTON_SPACING)
        # the layout is SCREEN_WIDTH x SCREEN_HEIGHT too (size_hint=None: don't stretch it to the
        # window)
        anchor = self.ui.add(arcade.gui.UIAnchorLayout(width=SCREEN_WIDTH, height=SCREEN_HEIGHT,
                                                       size_hint=None))
        anchor.add(self.buttons, anchor_x="center", anchor_y="bottom", align_y=buttons_bottom)

    def add_button(self, label, action):
        """Add a button that calls action() when it's clicked"""
        button = arcade.gui.UIFlatButton(text=label, width=BUTTON_WIDTH)
        button.on_click = lambda event: action()
        self.buttons.add(button)
        return button

    # arcade calls these when the window switches to or away from this screen
    # buttons only react to the mouse while their screen is showing
    def on_show_view(self):
        self.ui.enable()

    def on_hide_view(self):
        self.ui.disable()

    def on_resize(self, width, height):
        # When the window changes size (like when maximized) the UIManager
        # sets its camera back to the plain window size so scale everything again
        self.window.fit_camera(self.camera)
        self.ui.camera = self.window.make_camera()


class MenuView(Screen):
    """First screen: title, the shark, and Play / Leaderboard / Quit"""
    def __init__(self):
        super().__init__(buttons_bottom=60)
        self.theme_player = None
        self.add_button("Play", self.window.start_game)
        self.add_button("Leaderboard", self.show_leaderboard)
        self.add_button("Quit", self.window.close)
        self.debug_button = self.add_button("Debug Mode", self.toggle_debug)
        self.update_debug_button()   # red right away if debug mode was already on

        self.title = centered_text("Hungry Shark", 600, TITLE_COLOR, 64, bold=True)
        self.hint = centered_text("Enter: play      L: leaderboard      Esc: quit", 35, size=12)

        # the shark picture facing right and beating its tail like in the game
        # loaded the same way as the games shark so the menu and
        # the game share one set of swim frames made the first time menu opens
        picture = arcade.texture.default_texture_cache.load_or_get_texture(
            IMAGES / SHARK_IMAGE, hit_box_algorithm=arcade.hitbox.algo_detailed)
        # index 0: the right facing ones
        self.swim_frames = make_swim_frames(picture, SHARK_IMAGE_FACES_LEFT)[0]
        self.tail_beat = 0.0   # how far through a tail beat the shark is:
        # 0 to 1 then starts over
        # the shark is 420 pixels long
        # the frames have a see through margin around the shark
        # so the box theyre drawn in is bigger than the shark by that margin
        scale = 420 / picture.width
        frame = self.swim_frames[0]
        # centered at height 430, where the menu has had the shark since the Debug Mode button
        self.picture_area = arcade.XYWH(CENTER_X, 430, frame.width * scale, frame.height * scale)

    def on_show_view(self):
        super().on_show_view()
        self.theme_player = arcade.play_sound(MENU_THEME, volume=0.75, loop=True)

    def on_hide_view(self):
        super().on_hide_view()
        if self.theme_player is not None:
            arcade.stop_sound(self.theme_player)
            self.theme_player = None

    def show_leaderboard(self):
        """Start loading the scores and switch to the leaderboard screen"""
        self.window.show_leaderboard(self.window.leaderboard.load())

    def toggle_debug(self):
        """Turn debugging mode (lines and hitboxes drawn in the game) on or off"""
        self.window.debugging = not self.window.debugging
        self.update_debug_button()

    def update_debug_button(self):
        """Red text on the Debug Mode button while debug mode is on"""
        if self.window.debugging:
            self.debug_button.style = DEBUG_ON_STYLE
        else:
            self.debug_button.style = arcade.gui.UIFlatButton.DEFAULT_STYLE
        self.debug_button.trigger_render()   # redraw the button with the new style

    # symbol is the key that was pressed (arcade's name for it)
    def on_key_press(self, symbol, modifiers):
        # keyboard shortcuts for the buttons
        if symbol in ENTER_KEYS:
            self.window.start_game()
        elif symbol == arcade.key.L:
            self.show_leaderboard()
        elif symbol == arcade.key.ESCAPE:
            self.window.close()

    def on_update(self, delta_time):
        # beat the tail at the same pace as the games shark when drifting
        # % 1.0 starts the next beat once this one is finished
        self.tail_beat = (self.tail_beat + SHARK_TAIL_BEATS_IDLE * delta_time) % 1.0

    def on_draw(self):
        self.clear()
        self.camera.use()
        self.title.draw()
        # frame for how far through the tail beat the shark is
        frame = self.swim_frames[int(self.tail_beat * len(self.swim_frames))]
        arcade.draw_texture_rect(frame, self.picture_area)
        self.hint.draw()
        self.ui.draw()


class GameOverView(Screen):
    """
    Shown when the shark runs out of health: the score and stats
    plus a box to type a name for the leaderboard
    """
    def __init__(self, game):
        super().__init__(buttons_bottom=170, vertical=False)
        self.game = game   # the finished game drawn frozen behind this screen

        # this game's results in the units the leaderboard database stores
        shark = game.shark
        self.score = shark.score
        self.time_alive = int(shark.time_alive)                             # seconds
        self.distance = int(shark.distance_traveled / PIXELS_PER_METER)     # meters
        self.fish_eaten = shark.fish_eaten

        self.add_button("Save score", self.save_score)
        self.add_button("Play again", self.window.start_game)
        self.add_button("Main menu", self.window.show_menu)

        minutes, seconds = divmod(self.time_alive, 60)
        stats = (f"Survived {minutes}:{seconds:02d}      Fish eaten: {self.fish_eaten}      "
                 f"Swam {self.distance} m")
        self.texts = [
            centered_text("Game Over", 590, TITLE_COLOR, 56, bold=True),
            centered_text(f"Score: {self.score}", 505, HIGHLIGHT_COLOR, 36, bold=True),
            centered_text(stats, 450),
            centered_text("Type your name for the leaderboard", 385),
        ]

        # the box the name is typed into
        self.name = ""
        self.name_box = arcade.XYWH(CENTER_X, 340, 420, 48)
        # left-aligned so the text doesn't shift when the blinking cursor appears
        self.name_text = arcade.Text("", self.name_box.left + 14, self.name_box.y, TITLE_COLOR, 20,
                                     anchor_y="center")
        self.message = centered_text("Press Enter to save", 290, size=12)

        self.cursor_time = 0.0    # seconds on this screen makes the cursor blink
        self.fresh_key = False    # True right after a key is pressed on this screen (see on_text)

    def save_score(self):
        """Save this game under the typed name and switch to the leaderboard"""
        name = self.name.strip()
        if not name:
            self.message.text = "Type a name first"
            self.message.color = HIGHLIGHT_COLOR
            return
        request = self.window.leaderboard.save(name, self.score, self.time_alive, self.distance,
                                               self.fish_eaten)
        self.window.show_leaderboard(request, highlight=name)

    # symbol is the key that was pressed (arcade's name for it)
    def on_key_press(self, symbol, modifiers):
        self.fresh_key = True
        if symbol == arcade.key.BACKSPACE:
            self.name = self.name[:-1]
        elif symbol in ENTER_KEYS:
            self.save_score()
        elif symbol == arcade.key.ESCAPE:
            self.window.show_menu()

    def on_text(self, text):
        """arcade calls this with each typed letter already capitalized when Shift is held"""
        # Holding a key down repeats its letter here without another key press.
        # Only take a letter that comes right after a key press on this screen,
        # or a key still held from steering the shark
        if not self.fresh_key:
            return
        self.fresh_key = False
        # isprintable skips Enter and other keys that aren't letters
        if text.isprintable() and len(self.name) < NAME_MAX_LENGTH:
            self.name = (self.name + text).lstrip()   # lstrip: no spaces before the name
            # typing clears the "Type a name first" warning
            self.message.text = "Press Enter to save"
            self.message.color = TEXT_COLOR

    def on_update(self, delta_time):
        self.cursor_time += delta_time

    def on_resize(self, width, height):
        super().on_resize(width, height)
        # the frozen game behind this screen fits the window too
        self.game.on_resize(width, height)

    def on_draw(self):
        # the game's last frame frozen behind everything (it clears the screen first)
        self.game.on_draw()
        self.camera.use()
        # darken it so the text stands out
        arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, OVERLAY_COLOR)
        for text in self.texts:
            text.draw()

        arcade.draw_rect_filled(self.name_box, PANEL_COLOR)
        arcade.draw_rect_outline(self.name_box, TEXT_COLOR, 2)
        # cursor shows for half a second hides for half a second
        cursor = "|" if int(self.cursor_time * 2) % 2 == 0 else ""
        self.name_text.text = self.name + cursor
        self.name_text.draw()

        self.message.draw()
        self.ui.draw()


def play_time(seconds):
    """Seconds as m:ss, or h:mm:ss once it's an hour or more"""
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


class LeaderboardView(Screen):
    """
    The best scores one row per player
    request: the leaderboard save or load running in the background (see leaderboard.py)
    highlight: the name just saved, shown in a different color
    """
    def __init__(self, request, highlight=None):
        super().__init__(buttons_bottom=40, vertical=False)
        self.add_button("Play", self.window.start_game)
        self.add_button("Main menu", self.window.show_menu)

        self.request = request
        self.highlight = highlight
        self.table = None   # Text for every cell built once the request is done

        self.title = centered_text("Leaderboard", 650, TITLE_COLOR, 44, bold=True)
        self.status = centered_text("Saving your score..." if highlight else "Loading...", 135,
                                    size=12)
        # see-through panel behind the table: room for a header and LEADERBOARD_SIZE rows
        self.panel = arcade.LRBT(CENTER_X - 560, CENTER_X + 560, 160, 600)

    def build_table(self):
        """
        One Text for every cell, header on top: rank, name, best score, games played, and the
        player's totals over every game (distance swum, fish eaten, time played)
        """
        # x position of each column: the name is left-aligned, the rest line up on the right
        rank_x, name_x = CENTER_X - 525, CENTER_X - 505
        number_columns = [CENTER_X - 140, CENTER_X - 15, CENTER_X + 190, CENTER_X + 345,
                          CENTER_X + 520]
        headers = ["Best", "Games", "Total distance", "Total fish", "Total time"]

        table = [
            arcade.Text("#", rank_x, 575, TEXT_COLOR, 14, bold=True, anchor_x="right",
                        anchor_y="center"),
            arcade.Text("Name", name_x, 575, TEXT_COLOR, 14, bold=True, anchor_y="center"),
        ]
        for header, x in zip(headers, number_columns):
            table.append(arcade.Text(header, x, 575, TEXT_COLOR, 14, bold=True,
                                     anchor_x="right", anchor_y="center"))

        for rank, row in enumerate(self.request.rows, start=1):
            name, best, games, distance, fish, seconds = row
            y = 575 - rank * 38   # each row 38 pixels below the one above
            color = HIGHLIGHT_COLOR if name == self.highlight else TITLE_COLOR
            # long names are cut short so they don't run into the Best column
            shown_name = name if len(name) <= 16 else name[:15] + "…"
            cells = [str(best), str(games), f"{distance:,} m", str(fish), play_time(seconds)]
            table += [
                arcade.Text(str(rank), rank_x, y, color, 16, anchor_x="right", anchor_y="center"),
                arcade.Text(shown_name, name_x, y, color, 16, anchor_y="center"),
            ]
            for cell, x in zip(cells, number_columns):
                table.append(arcade.Text(cell, x, y, color, 16, anchor_x="right",
                                         anchor_y="center"))
        return table

    def on_update(self, delta_time):
        # once the background save or load finishes build the table (only once)
        if self.request.done and self.table is None:
            self.table = self.build_table()
            note = self.request.note
            if not self.request.rows:
                note = "No scores yet. Play a game!      " + note
            elif self.highlight and self.highlight not in [row[0] for row in self.request.rows]:
                note = f"{self.highlight} isn't in the top {LEADERBOARD_SIZE} yet      " + note
            self.status.text = note

    # symbol is the key that was pressed (arcade's name for it)
    def on_key_press(self, symbol, modifiers):
        if symbol in ENTER_KEYS:
            self.window.start_game()
        elif symbol == arcade.key.ESCAPE:
            self.window.show_menu()

    def on_draw(self):
        self.clear()
        self.camera.use()
        self.title.draw()
        arcade.draw_rect_filled(self.panel, PANEL_COLOR)
        for text in self.table or []:
            text.draw()
        self.status.draw()
        self.ui.draw()
