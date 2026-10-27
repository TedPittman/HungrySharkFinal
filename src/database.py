import firebase_admin 
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1.base_query import FieldFilter
import uuid

from constants import CREDENTIALS_FILE


class Firebase:
    """ This class establishes the connection to a google cloud firestore
    database. It uses the credentials file to initialize the app. Within 
    it is a reference to the collection as well as the database.

    Attributes:
        users_collection (string): user collection name
        users_ref: reference to the users collection

        games_collection (string): game collection name
        games_ref: reference to the games collection

        cred_path (string): path credentials json file
        cred: verifies credentials using the credentials 

        app: initializes the firebase app
        db: object that references the firestore

    Methods:
        find_user_by_name: queries the database for a document that matches
            the name given
        get_or_create_user: calls find_user_by_name. If the user does not exist,
            it creates an instance of the user object, then calls add_user
        add_user: adds user to the database
        update_user_stats: increments the user's counting stats after a game is played,
            check if a high score was achieved, and updates the database
        record_game: logs a game with all player stats into the database
        get_top_users: the users with the highest high scores, best first
    """

    users_collection = 'users'
    games_collection = 'game_log'
    cred_path = CREDENTIALS_FILE    # credentials.json

    def __init__(self):
        cred = credentials.Certificate(self.cred_path)

        self.app = firebase_admin.initialize_app(cred)
        self.db = firestore.client()

        self.users_ref = self.db.collection(self.users_collection)
        self.game_log_ref = self.db.collection(self.games_collection)

    def add_user(self, user):
        self.users_ref.document(user.id).set(user.to_dict())

    def get_or_create_user(self, name):
        user = self.find_user_by_name(name)
        if user is None:
            user = User(name)
            self.add_user(user)
        return user

    def find_user_by_name(self, name):
        query = self.users_ref.where(filter=FieldFilter('name', '==', name)).limit(1)
        for doc in query.stream():
            return User.from_dict(doc.to_dict())
        return None

    def update_user_stats(self, user, score, time_alive, distance_traveled, fish_eaten):
        updates = {
            "games_played": firestore.Increment(1),
            "total_distance_traveled": firestore.Increment(distance_traveled),
            "total_time_alive": firestore.Increment(time_alive),
            "total_fish_eaten": firestore.Increment(fish_eaten),
        }

        if score > user.highscore:
            updates["highscore"] = score

        self.users_ref.document(user.id).update(updates)

    def record_game(self, user, score, time_alive, distance_traveled, fish_eaten):
        self.game_log_ref.add({
            'userid': user.id,
            'username': user.name,
            'user_highscore': user.highscore,
            'round_score': score,
            'time_alive': time_alive,
            'distance_traveled': distance_traveled,
            'fish_eaten': fish_eaten
            }
        )

    def get_top_users(self, count):
        query = self.users_ref.order_by('highscore', direction=firestore.Query.DESCENDING).limit(count)
        return [User.from_dict(doc.to_dict()) for doc in query.stream()]


""" This class represents a user. A new instance will be created
    once a unique username is entered by someone playing the game.

Attributes:
    id (string):
    name (string): username entered by player
    games_played (int): number of games played by user
    highscore (int): user's highscore
    total_time_alive (int): cumulative time played
    total_distance_traveled (int): cumulative distance traveled
    total_fish_eaten (int): cumulative fish eaten

Methods:
    generate_user_id: Creates a user id of length 12 for a new user
    to_dict: from user object to dict
    from_dict: from database to user object
"""


class User:
    def __init__(self, name, userid = None):
        self.id = userid or self.generate_user_id()
        self.name = name

        self.games_played = 0
        self.highscore = 0
        self.total_time_alive = 0
        self.total_distance_traveled = 0
        self.total_fish_eaten = 0

    def generate_user_id(self):
        return str(uuid.uuid4().hex[:12])

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'games_played': self.games_played,
            'highscore': self.highscore,
            'total_time_alive': self.total_time_alive,
            'total_distance_traveled': self.total_distance_traveled,
            'total_fish_eaten': self.total_fish_eaten,
        }

    @classmethod
    def from_dict(cls, source):
        user = cls(source['name'], userid = source['id'])
        user.games_played = source.get('games_played', 0)
        user.highscore = source.get('highscore', 0)
        user.total_time_alive = source.get('total_time_alive', 0)
        user.total_distance_traveled = source.get('total_distance_traveled', 0)
        user.total_fish_eaten = source.get('total_fish_eaten', 0)
        return user
