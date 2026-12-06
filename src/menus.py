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
                       PANEL_COLOR, PIXELS_PER_METER, ROW_HOVER_COLOR, SCREEN_HEIGHT,
                       SCREEN_WIDTH, SHARK_IMAGE, SHARK_IMAGE_FACES_LEFT, SHARK_TAIL_BEATS_IDLE,
                       TEXT_COLOR, TITLE_COLOR)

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
        # fit the window again, in case it changed size while another screen was showing
        # (going back from a player's games to the leaderboard)
        self.on_resize(self.window.width, self.window.height)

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
        # centered at height 430, between the title and the buttons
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

        stats = (f"Survived {play_time(self.time_alive)}      Fish eaten: {self.fish_eaten}      "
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


def row_texts(cells, columns, y, color, header=False):
    """
    arcade Text object for each cell of one table row at height y (header=True: smaller and bold)
    columns: (x, anchor) for each cell
    anchor "left" starts the text at x, "right" ends it there
    """
    return [arcade.Text(str(cell), x, y, color, 14 if header else 16, bold=header,
                        anchor_x=anchor, anchor_y="center")
            for cell, (x, anchor) in zip(cells, columns)]


def shorten(text, width):
    """text cut short with "..." if it's wider than width pixels in a table row"""
    measure = arcade.Text(text, 0, 0, font_size=16)   # the size row_texts uses
    while measure.content_width > width and len(measure.text) > 1:
        measure.text = measure.text[:-2] + "…"   # drop a letter (and old "...")
    return measure.text


def game_cells(game):
    """game's score, time survived, fish eaten and distance swum, as shown in the tables"""
    return [f"{game.score:,}", play_time(game.time), game.fish, f"{game.distance:,} m"]


ROW_HEIGHT = 36   # pixels from one table row to the next

# the leaderboard's columns, (x, anchor) for each:
# rank, name, then the player's best game
# (score, time, fish, distance), then all their games (how many, and time, fish and distance
# added up)
LEADERBOARD_COLUMNS = [(CENTER_X - 525, "right"), (CENTER_X - 505, "left"),
                       (CENTER_X - 235, "right"), (CENTER_X - 135, "right"),
                       (CENTER_X - 60, "right"), (CENTER_X + 70, "right"),
                       (CENTER_X + 195, "right"), (CENTER_X + 300, "right"),
                       (CENTER_X + 375, "right"), (CENTER_X + 520, "right")]
# widest a name can be in the leaderboard (longer ones are cut short with "...") so a name of
# NAME_MAX_LENGTH wide still leaves room for the score
NAME_COLUMN_WIDTH = 190

# the player screen's columns, (x, anchor) for each: the game's place in their list, score,
# time survived, fish eaten and distance swum
# all "right" aligned so the digits of every row line up under each other, and spread across the
# PlayerView panel, which is narrower than the leaderboard's
PLAYER_COLUMNS = [(CENTER_X - 300, "right"), (CENTER_X - 140, "right"), (CENTER_X - 10, "right"),
                  (CENTER_X + 110, "right"), (CENTER_X + 300, "right")]


class LeaderboardView(Screen):
    """
    players with the best games, one row each: their best game's score, time, fish and
    distance, then how many games they've played and those stats added up over all of them
    Clicking a row shows every game that player has played (PlayerView)
    request: the leaderboard save or load running in the background (see leaderboard.py)
    highlight: the name just saved, shown in a different color
    """
    def __init__(self, request, highlight=None):
        super().__init__(buttons_bottom=40, vertical=False)
        self.add_button("Play", self.window.start_game)
        self.add_button("Main menu", self.window.show_menu)

        self.request = request
        self.highlight = highlight
        self.table = None      # Text for every cell built once the request is done
        self.row_areas = []    # where each player's row is, to tell which one is clicked
        self.hovered = None    # number of the row under the mouse or None

        self.title = centered_text("Leaderboard", 660, TITLE_COLOR, 44, bold=True)
        self.status = centered_text("Saving your score..." if highlight else "Loading...", 135,
                                    size=12)
        # see through panel behind the table: room for two header lines and LEADERBOARD_SIZE rows
        self.panel = arcade.LRBT(CENTER_X - 560, CENTER_X + 560, 160, 615)

    def build_table(self):
        """one Text for every cell, the headers on top, and the area of each player's row"""
        header_y = 565
        # a heading over each group of columns then one over each column
        table = row_texts(["Best game", "All games"],
                          [(CENTER_X - 115, "center"), (CENTER_X + 345, "center")], 595,
                          HIGHLIGHT_COLOR, header=True)
        table += row_texts(["#", "Name", "Score", "Time", "Fish", "Distance",
                            "Games", "Time", "Fish", "Distance"],
                           LEADERBOARD_COLUMNS, header_y, TEXT_COLOR, header=True)

        for rank, player in enumerate(self.request.players, start=1):
            y = header_y - rank * ROW_HEIGHT
            color = HIGHLIGHT_COLOR if player.name == self.highlight else TITLE_COLOR
            cells = [rank, shorten(player.name, NAME_COLUMN_WIDTH), *game_cells(player.best),
                     len(player.games),
                     play_time(player.total("time")), player.total("fish"),
                     f"{player.total('distance'):,} m"]
            table += row_texts(cells, LEADERBOARD_COLUMNS, y, color)
            self.row_areas.append(arcade.LRBT(self.panel.left, self.panel.right,
                                              y - ROW_HEIGHT / 2, y + ROW_HEIGHT / 2))
        return table

    def row_at(self, x, y):
        """number of the player row at window pixel (x, y), or None"""
        # the window is scaled to fit (see SharkWindow.fit_camera)
        # find the spot on the screen layout that pixel shows
        x, y, _ = self.camera.unproject((x, y))
        for number, area in enumerate(self.row_areas):
            if area.point_in_rect((x, y)):
                return number
        return None

    def on_mouse_motion(self, x, y, dx, dy):
        # the mouse moved, see if it's over a player row and highlight it
        self.hovered = self.row_at(x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        # the mouse clicked, see if it's over a player row and switch to that player's games
        number = self.row_at(x, y)
        if number is not None:
            self.hovered = None
            self.window.show_view(PlayerView(self.request.players[number], back=self))

    def on_update(self, delta_time):
        # once the background save or load finishes build the table (only once)
        if self.request.done and self.table is None:
            self.table = self.build_table()
            note = self.request.note
            names = [player.name for player in self.request.players]
            if not names:
                note = "No scores yet. Play a game!      " + note
            elif self.highlight and self.highlight not in names:
                note = f"{self.highlight} isn't in the top {LEADERBOARD_SIZE} yet      " + note
            else:
                note = "Click a player to see all their games      " + note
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
        if self.hovered is not None:
            arcade.draw_rect_filled(self.row_areas[self.hovered], ROW_HOVER_COLOR)
        for text in self.table or []:
            text.draw()
        self.status.draw()
        self.ui.draw()


class PlayerView(Screen):
    """
    every game one player has played, highest score first, with their totals above
    Opened by clicking the player's row on the leaderboard (LeaderboardView.on_mouse_press)
    player: the Player whose games are shown (a name and a list of Games, see leaderboard.py)
    back: the leaderboard screen to go back to
    """
    ROWS = 10   # games that fit in the panel at once, scrolling shows the rest

    def __init__(self, player, back):
        super().__init__(buttons_bottom=40, vertical=False)
        # the leaderboard screen itself, not a new one:
        # table is already built, so going
        # back shows it right away without loading the scores from the database again
        self.back = back
        self.add_button("Back", lambda: self.window.show_view(self.back))
        self.add_button("Main menu", self.window.show_menu)

        # highest score first, so game 1 is always their best game
        # (the same one the leaderboard shows in its "Best game" columns)
        self.games = sorted(player.games, key=lambda game: game.score, reverse=True)
        self.first = 0   # place in self.games of the game at the top of the panel
        self.rows = []   # a Text for every cell of the games shown, rebuilt by scroll()
        self.scroll(0)   # scroll by nothing just to build the rows for the first ROWS games

        # the player's name as the title then a line with their totals over every game
        self.title = centered_text(player.name, 660, TITLE_COLOR, 44, bold=True)
        self.summary = centered_text(
            f"Games {len(self.games)}      Time {play_time(player.total('time'))}      "
            f"Fish {player.total('fish')}      Distance {player.total('distance'):,} m", 605)
        # see through panel behind the table: the header at 555 near its top, then ROWS rows
        # ROW_HEIGHT apart below it, and its bottom at 160 just above the scroll hint
        self.panel = arcade.LRBT(CENTER_X - 360, CENTER_X + 360, 160, 580)
        # the column names never change so unlike the rows they're built once here
        self.header = row_texts(["#", "Score", "Time", "Fish", "Distance"], PLAYER_COLUMNS, 555,
                                TEXT_COLOR, header=True)
        # only explain scrolling when there are more games than fit in the panel
        more = len(self.games) > self.ROWS
        self.status = centered_text("Scroll or press Up / Down to see more games" if more else "",
                                    135, size=12)

    def scroll(self, change):
        """
        Move the list change games down (or up when change < 0) and make the Texts for the
        games now shown, the best game highlighted
        """
        # first can go from 0 (the top of the list) to the last place that still fills the
        # panel with ROWS games
        self.first = max(0, min(len(self.games) - self.ROWS, self.first + change))
        # make the rows again from scratch for the new games
        self.rows = []
        # the games that fit in the panel from first on
        shown = self.games[self.first:self.first + self.ROWS]
        # line counts the rows on screen from 1 at the top, number is the game's place in the
        # whole list (what the # column shows)
        for line, game in enumerate(shown, start=1):
            number = self.first + line   # 1 is the best game
            # the best game stands out in the highlight color
            color = HIGHLIGHT_COLOR if number == 1 else TITLE_COLOR
            # each row sits ROW_HEIGHT below the one above it, the first one row under the header
            self.rows += row_texts([number, *game_cells(game)], PLAYER_COLUMNS,
                                   555 - line * ROW_HEIGHT, color)

    # override
    def on_mouse_scroll(self, x, y, scroll_x, scroll_y):
        # arcade calls this when the mouse wheel turns: scroll_y is up/down (positive when
        # rolled up), scroll_x isn't used
        # every turn of the wheel moves the list one game
        if scroll_y:
            self.scroll(-1 if scroll_y > 0 else 1)   # rolling the wheel up goes back up the list

    def on_key_press(self, symbol, modifiers):
        # the Down and Up arrows move the list one game at a time, like the mouse wheel
        if symbol == arcade.key.DOWN:
            self.scroll(1)
        elif symbol == arcade.key.UP:
            self.scroll(-1)
        # Esc or Backspace do the same as the Back button
        elif symbol in (arcade.key.ESCAPE, arcade.key.BACKSPACE):
            self.window.show_view(self.back)

    def on_draw(self):
        self.clear()        # fill the window with the ocean color background (set in Screen)
        self.camera.use()   # draw in this screen's layout, scaled up to fit the window
        self.title.draw()
        self.summary.draw()
        # the panel goes first so the table's text is drawn on top of it
        arcade.draw_rect_filled(self.panel, PANEL_COLOR)
        for text in self.header + self.rows:
            text.draw()
        self.status.draw()
        self.ui.draw()      # the Back and Main menu buttons
