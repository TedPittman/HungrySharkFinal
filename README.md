# Hungry Shark (Python Arcade)

A Hungry Shark style game written with Python Arcade

  images/          PNG / WebP pictures used by the game
  maps/            the ocean map made in the Tiled map editor
  src/             the game's code (run main.py)

## Running

uv sync
uv run src/main.py

or

pip install -r requirements.txt
cd src && python main.py

## Leaderboard

After a game ends, type a name to save the score. Scores go to the team's online
Firestore database when credentials.json (the Firebase key) is in the hungry_shark
folder. Without it, or offline, they're saved in leaderboard.json on this computer.
Both files are kept out of git.

## Editing the map

The caves, rocks, seaweed and volcanic vents come from maps/ocean.tmj. Open it in
Tiled (https://www.mapeditor.org), change it, save, and run the game

layers:

  rock     outlines that become solid rock. Draw new ones with the polygon tool, or double-click a shape to drag its points
  props    seaweed and rocks from the Kenney tileset. Pick one in the Tilesets
           panel and use "Insert Tile" to place it. Decoration only.
  vents    rectangles that blow bubbles, push the shark up and burn it. Custom
           properties: push (pixels/second), damage (health/second),
           bubbles_per_second
  spawns   points; "shark_start" is where the shark begins
  guides   marks the sand, the sky and area names while editing; ignored by the game

## Image credits

Sand tiles and fish sprites (images/fish/, images/spritesheet-double.*): Fish Pack by
Kenney (https://kenney.nl/assets/fish-pack), CC0. See images/KENNEY_LICENSE.txt.