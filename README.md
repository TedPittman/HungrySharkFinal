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

The caves, rocks, sand, seaweed, volcanic vents, the water line, the clouds and the seagulls
come from maps/ocean.tmj, and so does the size of the world (Map > Resize Map in Tiled;
give it an offset to add room on the left or top). Open it in Tiled
(https://www.mapeditor.org), change it, save, and run the game

The map, west to east: a beach and pier with seagrass shallows, the cave, the stone arch,
the reef, the volcano, the grotto (now a tunnel under a headland), a shipwreck and the outer
reef wall. Under the sea floor is the abyss, a small cave system: a shaft down from the
cave floor and one from the reef, a narrow tunnel, a pocket, a chamber, and an updraft
shaft beside the east boulder that blows the shark back up (boost to swim down it).

layers:

  rock     outlines that become solid rock. Draw new ones with the polygon tool, or double-click a shape to drag its points.
           Custom property (optional): material, "sand" or "wood" to color it like sand or
           wood instead of rock (the beach, the pier, the shipwreck)
  sand     rectangles that get filled with sand tiles: the sea floor. Snap them to the
           128 pixel grid (View > Snapping). Leave a gap between two to make a hole in the
           sea floor. Sand is only a picture; the rock under it is what's solid
  props    seaweed, coral, rocks and other decoration. Pick one from the "props"
           tileset in the Tilesets panel and use "Insert Tile" to place it.
           Decoration only.
  vents    rectangles that blow bubbles, push the shark up and burn it. Custom
           properties: push (pixels/second), damage (health/second),
           bubbles_per_second
  spawns   points; "shark_start" is where the shark begins
  sky      one rectangle named "sky": its bottom edge is the water's surface (where the
           waves roll and the shark jumps out) and its top edge is the top of the world
  clouds   cloud pictures from the "sky" tileset, placed with "Insert Tile". They drift
           right and come back around. Custom property: speed (pixels/second)
  seagulls seagull pictures from the "sky" tileset, for the shark to catch by jumping.
           Each flies back and forth around where it's placed. Custom properties:
           speed (pixels/second), distance (how far it flies to either side)
  guides   notes while editing; ignored by the game

The "sky" tileset (maps/sky.tsj) is the cloud and seagull pictures, and the "props"
tileset (maps/props.tsj) is every decoration picture, each shown on its own: the Kenney
rocks, seaweed, background pieces and bubbles, plus coral, kelp, starfish, rocks and sand
from images/props/. To add a picture to either,
open the tileset in Tiled and use "Add Tiles". (The older "kenney_fish_pack" tileset, the
whole Fish Pack sheet in one grid, is still listed in the map but nothing uses it any more.)

## Image credits

Sand tiles and fish sprites (images/fish/, images/spritesheet-double.*): Fish Pack by
Kenney (https://kenney.nl/assets/fish-pack), CC0. See images/KENNEY_LICENSE.txt.

Clouds (images/clouds/): Background Elements by Kenney
(https://kenney.nl/assets/background-elements), CC0. See images/clouds/KENNEY_LICENSE.txt.

Props (images/props/):
- kenney/: the rocks, seaweed, background pieces and bubbles from Kenney's Fish Pack, CC0
- undersea/: coral, kelp, starfish, rocks and sand cut from "A few undersea assets" by
  AdebGameSoft (https://opengameart.org/content/a-few-undersea-assets), CC0

Each folder has a license note with its source.