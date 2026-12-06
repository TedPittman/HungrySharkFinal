# Hungry Shark (Python Arcade)

A Hungry Shark style game written with Python Arcade.

```
images/    PNG / WebP pictures used by the game
maps/      the ocean map made in the Tiled map editor
sounds/    music and sound effects
src/       the game's code (run main.py)
```

## Running

Needs Python 3.13 or newer.

```
uv sync
uv run src/main.py
```

or

```
pip install -r requirements.txt
cd src
python main.py
```

The window opens maximized. Set `MAXIMIZED = False` in `src/constants.py` for a 1280 x 720 window.

## How to play

Swim around the ocean eating fish and staying alive as long as you can.

- Your health drains all the time, faster the faster you swim, and faster the longer the
  game goes on. Eating fish and seagulls gives health back. When health runs out the game
  is over.
- Fish: 100 points each. They scatter when you get close.
- Anglerfish: 400 points each. Three of them live down in the deep trench; look for their
  glowing lures. An eaten one is replaced once you swim away.
- Seagulls: 250 points each. Swim up fast to leap out of the water and catch them.
- The enemy shark patrols the caves and chases you when it sees you. Its bite takes 100
  health (a tenth of a full bar). Lure it into the mines: after 3 mine hits it dies and you
  get 500 points.
  A new one shows up 20 seconds later.
- Mines take 200 health if you touch one. Volcanic vents push you up and burn you a little.

## Controls

```
Mouse                 the shark swims toward the cursor (farther away = faster)
WASD / arrow keys     steer with the keyboard instead
Left click / Space    boost (Shift works too); the orange ring shows how much is left
Esc                   back to the main menu
```

On the main menu: Enter plays, L opens the leaderboard, Esc quits.

The **Debug Mode** button on the main menu (red while on) draws hit boxes, the enemy shark's
patrol routes, trail and state, and turns off hunger, vent burns and boost drain for testing
(mines and the enemy shark still hurt).

## Leaderboard

After a game ends, type a name to save the score. Scores go to the team's online
Firestore database when credentials.json (the Firebase key) is in the hungry_shark
folder. Without it, or offline, they're saved in leaderboard.json on this computer.
Both files are kept out of git. Click a player on the leaderboard to see all their games.

## Editing the map

The caves, rocks, sand, seaweed, volcanic vents, the water line, the clouds, the seagulls,
the mines and where fish and the enemy shark go all come from maps/ocean.tmj, and so does
the size of the world (Map > Resize Map in Tiled; give it an offset to add room on the left
or top). Open it in Tiled (https://www.mapeditor.org), change it, save, and run the game.

The map, west to east: a beach and pier with seagrass shallows, the cave, the stone arch,
the reef, the volcano, the grotto (now a tunnel under a headland), a shipwreck and the outer
reef wall. Under the sea floor is the abyss, a small cave system: a shaft down from the
cave floor and one from the reef, a narrow tunnel, a pocket, a chamber, and an updraft
shaft beside the east boulder that blows the shark back up, a quick way out (it's too strong
to swim down, even boosting).

Layers:

```
rock            outlines that become solid rock. Draw new ones with the polygon tool, or
                double-click a shape to drag its points. Custom property (optional):
                material, "sand" or "wood" to color it like sand or wood instead of rock
                (the beach, the pier, the shipwreck)
sand            rectangles that get filled with sand tiles: the sea floor. Snap them to the
                128 pixel grid (View > Snapping). Leave a gap between two to make a hole in
                the sea floor. Sand is only a picture; the rock under it is what's solid
props           seaweed, coral, rocks and other decoration. Pick one from the "props"
                tileset in the Tilesets panel and use "Insert Tile" to place it.
                Decoration only
vents           rectangles that blow bubbles, push the shark up and burn it. Custom
                properties: push (pixels/second), damage (health/second),
                bubbles_per_second
spawns          points; "shark_start" is where the shark begins
fish_schools    rectangles; a school of fish starts in each one, and new schools appear
                in them as fish get eaten
anglerfish      rectangles in the deep trench where anglerfish appear
mines           points; a mine sits at each one
patrol          polygons; each is a loop the enemy shark swims around, and its corners are
                where the enemy shark can appear
shark_keep_out  polygons; invisible walls only the enemy shark bumps into, drawn across the
                entrances of places it should stay out of
sky             one rectangle named "sky": its bottom edge is the water's surface (where the
                waves roll and the shark jumps out) and its top edge is the top of the world
clouds          cloud pictures from the "sky" tileset, placed with "Insert Tile". They drift
                right and come back around. Custom property: speed (pixels/second)
seagulls        seagull pictures from the "sky" tileset, for the shark to catch by jumping.
                Each flies back and forth around where it's placed. Custom properties:
                speed (pixels/second), distance (how far it flies to either side)
guides          notes while editing; ignored by the game
```

The "sky" tileset (maps/sky.tsj) is the cloud and seagull pictures, and the "props"
tileset (maps/props.tsj) is every decoration picture, each shown on its own: the Kenney
rocks, seaweed, background pieces and bubbles, plus coral, kelp, starfish, rocks and sand
from images/props/. To add a picture to either, open the tileset in Tiled and use
"Add Tiles".

## Credits

Sand tiles (images/terrain_sand_*.png): Fish Pack by Kenney
(https://kenney.nl/assets/fish-pack), CC0. See images/KENNEY_LICENSE.txt.

Clouds (images/clouds/): Background Elements by Kenney
(https://kenney.nl/assets/background-elements), CC0. See images/clouds/KENNEY_LICENSE.txt.

Props (images/props/):
- kenney/: the rocks, seaweed, background pieces and bubbles from Kenney's Fish Pack, CC0
- undersea/: coral, kelp, starfish, rocks and sand cut from "A few undersea assets" by
  AdebGameSoft (https://opengameart.org/content/a-few-undersea-assets), CC0

Each of those folders has a license note with its source.

Music: the theme song was made by Lucas Eggers.

Sound effects (sounds/): eating sound by freesound_community, water splash and cartoon
explosion by Universfield, from Pixabay (https://pixabay.com).
