"""
Leaderboard: every finished game saved under the player's name, AND the players with the
best games listed from the menu

Games go to the team's online Firestore database (database.py)
when credentials.json is in folder
Without that file or if the database can't be reached, they're saved in
leaderboard.json locally

Talking to the database can take a few seconds which would freeze the window,
so saving and loading run on a background thread
"""

import json
import threading
from dataclasses import asdict, dataclass

from constants import CREDENTIALS_FILE, LEADERBOARD_FILE, LEADERBOARD_SIZE

ONLINE_NOTE = "Online leaderboard"
NO_KEY_NOTE = "Scores saved on this computer (no credentials.json for the online leaderboard)"
OFFLINE_NOTE = "Scores saved on this computer (couldn't reach the online leaderboard)"


@dataclass
class Game:
    """One finished game"""
    score: int
    time: int = 0       # seconds survived
    distance: int = 0   # meters swum
    fish: int = 0       # fish eaten


@dataclass
class Player:
    """name and every game played under it"""
    name: str
    games: list   # [Game, ...]

    # property methods let the leaderboard sort players by their best game
    @property
    def best(self):
        """highest scoring game"""
        return max(self.games, key=lambda game: game.score)

    def total(self, stat):
        """One stat added up over all their games, e.g. total("fish")"""
        return sum(getattr(game, stat) for game in self.games)


def top_players(players):
    """LEADERBOARD_SIZE players with the best games, best first"""
    return sorted(players, key=lambda player: player.best.score, reverse=True)[:LEADERBOARD_SIZE]


class Request:
    """
    One save or load running on a background thread
    The screen that started it checks `done` every frame then shows `players` and `note`
    """
    def __init__(self, job, *args):
        self.done = False
        self.players = []   # [Player, ...] the one with the best game first
        self.note = ""      # where the scores came from, shown under the table
        # daemon=True: closing the game doesn't wait for a slow database to answer
        threading.Thread(target=self._run, args=(job, *args), daemon=True).start()

    def _run(self, job, *args):
        try:
            self.players, self.note = job(*args)
        # any problem at all has to be caught, so done still gets set and the screen stops waiting
        except Exception as error:  # pylint: disable=broad-exception-caught
            self.note = f"Leaderboard problem: {error}"
        self.done = True    # set last so players and note are ready when the screen sees it


class Leaderboard:
    """Saves and loads games, online when it can and in leaderboard.json when not"""
    def __init__(self):
        self.database = None        # the online database once connected
        self.tried_online = False   # True once it's tried connecting, so a failure isn't retried
        # only one save or load at a time so loading right after saving always sees the new score
        self.lock = threading.Lock()

    def save(self, name, score, time_alive, distance, fish_eaten):
        """Start saving a finished game, Request ends with the updated top players"""
        return Request(self._save, name, score, time_alive, distance, fish_eaten)

    def load(self):
        """Start loading the top players"""
        return Request(self._load)

    # the jobs below run on the background thread

    def _save(self, name, score, time_alive, distance, fish_eaten):
        with self.lock:
            database = self._connect()
            if database:
                try:
                    # database.py keeps one user per name with their best score and totals,
                    # and logs every game
                    user = database.get_or_create_user(name)
                    database.update_user_stats(user, score, time_alive, distance, fish_eaten)
                    database.record_game(user, score, time_alive, distance, fish_eaten)
                    return self._top_online(database), ONLINE_NOTE
                # no internet, permissions, or any other database error: fall back to the local file
                except Exception as error:  # pylint: disable=broad-exception-caught
                    print("Couldn't save to the online leaderboard:", error)

            # every game, under each name
            players = self._read_file()
            players.setdefault(name, []).append(Game(score, time_alive, distance, fish_eaten))
            saved = {name: [asdict(game) for game in games] for name, games in players.items()}
            LEADERBOARD_FILE.write_text(json.dumps(saved, indent=2))
            return self._top_local(players), self._local_note()

    def _load(self):
        with self.lock:
            database = self._connect()
            if database:
                try:
                    return self._top_online(database), ONLINE_NOTE
                # any database error: fall back to the local file
                except Exception as error:  # pylint: disable=broad-exception-caught
                    print("Couldn't load the online leaderboard:", error)
            return self._top_local(self._read_file()), self._local_note()

    def _connect(self):
        """online database or None if this computer can't use it"""
        if not self.tried_online and CREDENTIALS_FILE.exists():
            self.tried_online = True
            try:
                # imported here instead of at the top because the Firebase libraries
                # take a few seconds to load and only games with the key need them
                from database import Firebase  # pylint: disable=import-outside-toplevel
                self.database = Firebase()
            # a bad key, no internet, or anything else: play on with the local file
            except Exception as error:  # pylint: disable=broad-exception-caught
                print("Couldn't connect to the online leaderboard:", error)
        return self.database

    def _local_note(self):
        return OFFLINE_NOTE if CREDENTIALS_FILE.exists() else NO_KEY_NOTE

    @staticmethod
    def _top_online(database):
        # the users with the highest high scores, then every game they've played (one query)
        users = database.get_top_users(LEADERBOARD_SIZE)
        games = {user.id: [] for user in users}
        for game in database.get_games(list(games)):
            games[game["userid"]].append(Game(game.get("round_score", 0),
                                              int(game.get("time_alive", 0)),
                                              int(game.get("distance_traveled", 0)),
                                              int(game.get("fish_eaten", 0))))
        # a user saved before games were logged has none: their high score is all there is
        return top_players([Player(user.name, games[user.id] or [Game(user.highscore)])
                            for user in users])

    @staticmethod
    def _top_local(players):
        return top_players([Player(name, games) for name, games in players.items() if games])

    @staticmethod
    def _read_file():
        """
        {name: [Game, ...]} from leaderboard.json, or empty if it's missing or unusable
        Older files kept only each name's best score (or the best and totals): that becomes
        one game with just the score
        """
        try:
            saved = json.loads(LEADERBOARD_FILE.read_text())
        except (OSError, ValueError):
            return {}
        if not isinstance(saved, dict):
            return {}
        players = {}
        for name, games in saved.items():
            if isinstance(games, list):
                players[name] = [Game(**game) for game in games]
            else:
                best = games.get("best", 0) if isinstance(games, dict) else games
                players[name] = [Game(best)]
        return players
