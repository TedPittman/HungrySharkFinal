"""
Leaderboard: each player's best score saved after a game and listed from the menu

Scores go to the team's online Firestore database (database.py)
when credentials.json is in folder
Without that file or if the database can't be reached, scores are saved in
leaderboard.json locally

Talking to the database can take a few seconds which would freeze the window,
so saving and loading run on a background thread
"""

import json
import threading

from constants import CREDENTIALS_FILE, LEADERBOARD_FILE, LEADERBOARD_SIZE

# what leaderboard.json keeps for each name: best score, games played, and totals of
# meters swum, fish eaten and seconds played
PLAYER_FIELDS = ("best", "games", "distance", "fish", "time")

ONLINE_NOTE = "Online leaderboard"
NO_KEY_NOTE = "Scores saved on this computer (no credentials.json for the online leaderboard)"
OFFLINE_NOTE = "Scores saved on this computer (couldn't reach the online leaderboard)"


class Request:
    """
    One save or load running on a background thread
    The screen that started it checks `done` every frame then shows `rows` and `note`
    """
    def __init__(self, job, *args):
        self.done = False
        # [(name, best score, games played,
        #   total meters swum, total fish eaten, total seconds played), ...]
        # best score first
        self.rows = []
        self.note = ""      # where the scores came from, shown under the table
        # daemon=True: closing the game doesn't wait for a slow database to answer
        threading.Thread(target=self._run, args=(job, *args), daemon=True).start()

    def _run(self, job, *args):
        try:
            self.rows, self.note = job(*args)
        # any problem at all has to be caught, so done still gets set and the screen stops waiting
        except Exception as error:  # pylint: disable=broad-exception-caught
            self.note = f"Leaderboard problem: {error}"
        self.done = True    # set last so rows and note are ready when the screen sees it


class Leaderboard:
    """Saves and loads the best scores, online when it can and in leaderboard.json when not"""
    def __init__(self):
        self.database = None        # the online database once connected
        self.tried_online = False   # True once it's tried connecting, so a failure isn't retried
        # only one save or load at a time so loading right after saving always sees the new score
        self.lock = threading.Lock()

    def save(self, name, score, time_alive, distance, fish_eaten):
        """Start saving a finished game, Request ends with the updated top scores"""
        return Request(self._save, name, score, time_alive, distance, fish_eaten)

    def load(self):
        """Start loading top scores"""
        return Request(self._load)

    # the jobs below run on the background thread

    def _save(self, name, score, time_alive, distance, fish_eaten):
        with self.lock:
            database = self._connect()
            if database:
                try:
                    # database.py keeps one user per name with their best score
                    # and logs every game
                    user = database.get_or_create_user(name)
                    database.update_user_stats(user, score, time_alive, distance, fish_eaten)
                    database.record_game(user, score, time_alive, distance, fish_eaten)
                    return self._top_online(database), ONLINE_NOTE
                # no internet, permissions, or any other database error: fall back to the local file
                except Exception as error:  # pylint: disable=broad-exception-caught
                    print("Couldn't save to the online leaderboard:", error)

            # each name's best score, and its totals across every game
            players = self._read_file()
            player = players.setdefault(name, dict.fromkeys(PLAYER_FIELDS, 0))
            player["best"] = max(score, player["best"])
            player["games"] += 1
            player["distance"] += distance
            player["fish"] += fish_eaten
            player["time"] += time_alive
            LEADERBOARD_FILE.write_text(json.dumps(players, indent=2))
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
        return [(user.name, user.highscore, user.games_played,
                 int(user.total_distance_traveled), int(user.total_fish_eaten),
                 int(user.total_time_alive))
                for user in database.get_top_users(LEADERBOARD_SIZE)]

    @staticmethod
    def _top_local(players):
        rows = [(name, player["best"], player["games"], player["distance"], player["fish"],
                 player["time"])
                for name, player in players.items()]
        # highest best score first
        return sorted(rows, key=lambda row: row[1], reverse=True)[:LEADERBOARD_SIZE]

    @staticmethod
    def _read_file():
        """
        {name: {"best", "games", "distance", "fish", "time"}} from leaderboard.json, or empty
        if it's missing or unusable. Older files only kept {name: best score}, or fewer
        totals: anything missing starts at 0
        """
        try:
            saved = json.loads(LEADERBOARD_FILE.read_text())
        except (OSError, ValueError):
            return {}
        if not isinstance(saved, dict):
            return {}
        players = {}
        for name, player in saved.items():
            if not isinstance(player, dict):
                player = {"best": player}
            players[name] = {key: player.get(key, 0) for key in PLAYER_FIELDS}
        return players
