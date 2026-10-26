# Hungry Shark (Python Arcade)

A Hungry Shark style game written with Python Arcade

  images/          PNG / WebP pictures used by the game
  maps/            the ocean map made in the Tiled map editor
  stage1/          a shark swimming above the sea floor

## Running

uv sync
uv run stage1/main.py

or

pip install -r requirements.txt
cd stage1 && python main.py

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