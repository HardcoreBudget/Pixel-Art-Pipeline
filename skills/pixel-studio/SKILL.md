---
name: pixel-studio
description: Use to make or animate a pixel-art character in Pixel Art Studio through the local studio platform - from a brief and 8 (or fewer) direction views to a skeleton, part layers, angle cels, motions (walk, run, idle, custom keyframes) and frames saved in the character's .pas documents, reviewed stage by stage by the person on a web page or by a judge agent. Also when asked to "start the studio", "show me the page", or to answer quests from the studio page.
---

# Character Platform

The studio is a web page plus a Unity editor running Pixel Art Studio. The person watches and steers every stage on
the page; you (the worker) do the work with `desk` commands; every change lands in the character's `.pas` files.
A judge agent may review instead of the person: then read `JUDGE.md` if you are the judge.

Run every command from the pipeline repository root (`cd <pipeline-root>`).

## 1. Start and give the link

```bash
python3 -m studio.make_character NAME VIEWS_DIR --brief BRIEF.json     # once per character; VIEWS_DIR holds S.png ... SW.png
                                                                       # the brief's "body" (or --body) picks the rig
bash studio/start.sh "${PAS_STUDIO_PROJECT:-./PAS-Studio}/Assets/Characters/NAME"
```

`start.sh` prints `STUDIO_PAGE http://127.0.0.1:8780 (NAME)`. **Give that link to the person** and tell them the page
shows every stage. Views (stages 1-2) come from the person or the design pipeline; the studio starts at stage 3.

## 2. The brief

`python3 -m studio.desk brief` prints it; `python3 -m studio.desk brief @file.json` replaces it. Fields: `prompt`,
`size` (16-64 px), `directions`, `animations` (`[{"name", "template": walk|run|idle, "settings", "fps"}]`, or
`"keyframes"` instead of a template, or only a `"prompt"`: then you write its keyframes with `desk motion`),
`review` (per stage: `person`, `judge`, or `auto`: the studio approves the item itself once its rule holds - a
skeleton view with no flagged joint after `desk solve`, a split, built cels, an assembly with clean checks),
`body` and `extras` (below).

**Bodies.** Pick the one the character is built like; anything else it has comes as extras.

| `body` | Parts | Templates |
|---|---|---|
| `biped` | head, torso, upper_arm/forearm, thigh/shin per side, item_l/item_r (held) | walk, run, idle |
| `quadruped` | head, torso, fleg_upper/fleg_lower and hleg_upper/hleg_lower per side, tail, tail_tip | walk, run (gallop), idle |
| `winged` (a wyvern: the wings are its arms) | head, torso, wing/wingtip and thigh/shin per side, tail, tail_tip | fly, idle, walk |
| `object` | body | idle |

`_l`/`_r` are the character's own left and right (in the S view its left is on screen right).

**Extras** are parts the body does not have: a lid, a door, a gear, a hatch, a coin, a mimic's tongue.
`"extras": [{"name": "lid", "parent": "body"}, {"name": "gear", "parent": "torso", "kind": "spin"}]`.
Each extra gets two joints, `NAME_pivot` (where it hinges or spins) and `NAME_tip`, that you place on every view with
`desk joint DIR lid_pivot X Y` before the split; it moves rigidly with its parent until a keyframe moves it. In the
split an extra claims the pixels around its own bone; paint the rest to it. A `spin` extra gets cels all the way
round and turns by the `spin` channel.

- **Size 32 px and up: the cel path** (this skill, stages 3-7).
- **Size 16-24 px: the pose-drawing path.** Stages 4-5 do not apply: solve the skeleton (stage 3), set the motion, then
  `desk pose DIR ANIM` lays the animation's frames into `<DIR>.pas`: an `art` layer holding the design picture in each
  frame (redraw it there) and a hidden `guide` layer with the posed skeleton; it prints a zoomed guide PNG per frame.
  Redraw every frame on `art` in its guide's pose with the making-pixel-art skill (`desk ops` on that layer and frame).
  To put a whole picture into a frame, clear it first (`pas.pixels.clear` with the layer and frame, then
  `pas.layer.importPng`): an import adds on top of the design picture already there.
  `desk assemble DIR ANIM` then checks what you drew (undrawn frames, strays, off-palette colours, the figure's height
  jumping) and makes quests. Re-running `desk pose` keeps what you drew. The finish gate counts skeleton and assembly.

## 3. The loop at every stage

1. Run the stage's command (below).
2. Look at the result (a render, the gif, the evidence crop: `desk gif DIR ANIM`, `desk evidence DIR ANIM`) and fix
   what is wrong. **Judge motion, not stills.**
3. Ask for review, by the brief's mode for that stage:
   - `person` or `judge`: `python3 -m studio.desk ask "ready for review: STAGE DIRS - what to look at"`, then
     `python3 -m studio.desk wait --timeout 1800` until something changes (it prints a line at least every 60 s).
     When it says CHANGED, run `desk feedback` and `desk progress`; repeat the wait until the stage is approved.
   - `auto`: nobody reviews. The studio approves the item itself once its rule holds (skeleton: no flagged joint
     after `desk solve`; segment: the split ran; cels: built; assembly: the checks are clean). Do not ask and do not
     wait: look at the work yourself (judge motion, not stills), fix what is wrong, and go on; `desk progress` shows
     what is approved.
4. `python3 -m studio.desk feedback` lists open quests. Fix each one's area, then
   `python3 -m studio.desk fixed cNNN "what you changed"`. Never mark a quest fixed without changing the work.
5. `python3 -m studio.desk progress` shows each stage's approved/total.

## 4. Stages

**3 Skeleton.** `make_character` drafted joints for every view. Check each view's joints on the page (Skeleton node).
- Move a joint: `desk joint DIR JOINT X Y` (pixel-edge coordinates: the middle of column 21 is 21.5).
- `desk solve` builds one 3D skeleton and lists joints that disagree (`flagged`: view, joint, pixels).
- **Side views (E, W, and the 3/4 views) need your hand:** drafted joints sit on the template's centre line, not on
  the art. Make a zoomed grid of the view (Pillow, 9x, a line every 5 px) and place every joint on the art:
  shoulders at shoulder height (not the top of a pauldron), the hand where it grips, hips and knees inside the legs.
  Where the art draws both legs as one column, give left and right the same leg joints.
- Joints of all views must agree in height; a moved joint un-approves its view (ask for its review again).
- **Animals, wyverns and objects:** every drafted joint is a template guess. Print the view's silhouette (one text row
  per pixel row, `#` for opaque) or make the zoomed grid, and place each joint on the art: the paws at the bottom of
  their leg columns, the shoulder and hip where each leg leaves the body, the tail joints along the tail. A side view
  often draws both legs of a pair as one column: give left and right the same joints there.

**4 Segment.** `desk split DIR` gives every pixel to a part (head, torso, upper arm, forearm, thigh, shin per side,
`item_l`/`item_r` for held things). Look at the Segment view and repaint mistakes: `desk paint DIR PART X,Y X,Y ...` (`none` for a pixel no part should show).
- A blade or staff lying over the head or body goes to the head or torso: paint it to the item of the hand that holds it.
  Its dark outline on both sides goes with it: check the columns beside the item along its whole length (above and
  below the hand); an outline left in the torso or forearm stays behind as loose strokes when the item turns.
- Dark helmets next to dark armour can flood into the torso: paint the helmet back to `head`.
- Stray specks in an item or a far limb: paint them into the part they belong to.
- Robes, long skirts and cloaks below the belt go to `torso`; only the boots are `shin_l`/`shin_r`. A skirt split
  into thighs tears apart when the legs swing.
- A ground shadow under the feet goes to `torso` (it should not walk with one foot).
- Background showing through a gap (near-white or flat matte pixels between a staff and the body, between the legs):
  `desk paint DIR none X,Y ...` erases them from every part. Never give them to a part: they ride along with it.
- In a side view where the art draws the legs as one column, paint the boots to the near side (`shin_r` in E, `shin_l`
  in W); the far one gets a stand-in.
- A far limb the view all but hides gets a darkened copy of the near limb (a stand-in). Keep it unless it reads wrong.
- **Animals and wyverns split poorly by themselves** (wide wings, long bodies): paint by region instead of pixel by
  pixel. Paint everything `torso` first, then the head (everything above the neck line), then each leg column split at
  the knee or hock height, the wings (each side of the body's outline), the tail. A part a view does not show (the
  tail or hind legs from the front) simply gets no pixels there.
- An extra's own outline goes with it, as an item's does (a gear's dark rim, a lid's edge).

**5 Cels.** `desk cels DIR` gives every part hidden fills, then has the plugin turn each part to every angle the
animations need (RotSprite), into `<DIR>_cels.pas` (one layer per part in the order `desk` prints, one frame per angle).
Look at the Cels grid; clean what reads badly with plugin ops on that file (`desk ops '[{"open": "Assets/Characters/NAME/E_cels.pas"}, {"do": "pas.pixels.set", "args": {"layer": 3, "frame": 2, "x": 40, "y": 61, "width": 1, "height": 1, "r": 20, "g": 20, "b": 30, "a": 255}}, {"save": true}]' E_cels/layer:3`).
Rebuilding the cels throws your cleaning away, so clean after the split is final; whatever can be fixed in the
split (a wrong part, background pixels) fix there and rebuild, not cel by cel.
Each part is turned only to the angles its motion needs (`part_angles` in what `desk cels` prints); the grid leaves
the others empty. When you ask for review, quote the angles `desk cels` printed exactly.
A small spinning part (a gear under ~20 px) turns into noise when RotSprite turns it by 15 degrees: draw two or three
tooth positions as state cels instead and cycle them with the `cels` channel; keep `spin` for large wheels.

**6 Motion.** `desk motion '{"name": "walk", "template": "walk", "settings": {"stride": 26, "knee": 38, "arm": 7, "elbow": 4}, "fps": 10}'`.
- Walk and idle keep the lowest foot on the ground. A character holding a long item upright needs a small `arm` swing (5-8).
- Gears turning through a template motion: add `"spin": {"gear": 30}` to the animation (degrees per frame).
- A motion no template covers: write keyframes, one per frame: `{"name": "wave", "keyframes": [{"rots": {"shoulder_r": [0, -90]}, "root": [0, 0, 0]}, ...], "fps": 8}`.
  `rots` are degrees per joint: `[pitch, roll]`. Positive pitch swings a hanging limb forward; positive roll swings it toward the character's left
  (and lifts a wing on the left; the right wing lifts with negative roll).
- Keyframes have four more channels:
  - `"spin": {"gear": 90}`: a spinning extra's angle in that frame (on top of its parent's lean);
  - `"cels": {"lid": "open2"}`: the part shows a **state cel** you drew (below) instead of a turned one;
  - `"move": {"hatch": [3, -6]}` or `[dx, dy, angle]`: the part (and what hangs from it) comes loose by whole pixels;
    the joint to its parent is allowed to open in that frame;
  - `"hide": ["coin_3"]`: the part is not drawn in that frame (not there yet, picked up, broken off).
- **State cels** are shapes a turn cannot make: a lid seen half open from the front, teeth, a popped panel, a folded
  wing. After `desk cels DIR`, `desk celstate DIR PART NAME` adds a frame to `<DIR>_cels.pas` holding the part's
  angle-0 cel and prints the `desk ops` line to redraw it there; it needs approval like any cel and survives a
  rebuild. Draw it as the view shows it; it is placed at the part's pivot, unturned.
- **Effects** (a flash, sparks, steam, dust, fire, smoke): `desk fx DIR ANIM` (after the first assembly) adds an `fx`
  layer on top (`--behind` for `fx_back`) and prints its frame range; draw each frame on it with `desk ops`. It is kept
  when you re-assemble, shows in the gif, and the body checks ignore it.

**7 Assembly.** `desk assemble DIR ANIM` writes the frames and a tag into `<DIR>.pas` and runs every frame check.
Each failure becomes a quest (author `check`) that closes itself when a later assembly passes. What the checks mean:
- `pinholes`/`cracks`: a hole inside the figure / between two parts that hinge. Usually missing hidden fill: repaint the
  split or the cel so the part reaches under its neighbour.
- `strays`: detached pixels. `jitter`: a part steps back and forth with no motion to show for it.
- `palette`: colours the design does not use. `order`: a part drawn behind one it should be in front of.
- `fill`: a hidden fill sticks out of the figure (often fine as shadow; the reviewer decides).

**Mirrored directions** (brief `mirror`, e.g. `{"W": "E", "NW": "NE", "SW": "SE"}`): draw only the source
directions. Once a source animation is approved, `desk mirror W walk` writes its frames, flipped, into `W.pas` (and
the same for NW and SW). A mirrored view has no skeleton, split or cels of its own. The gate holds a mirror whose
source was re-approved since: run `desk mirror` again.

## 5. Finish

`python3 -m studio.desk gate` prints `DONE`, or every open item (unapproved items, quests waiting, failing checks).
**Never tell the person the character is done until the gate prints DONE.** If something cannot be fixed, say what
and why, and leave its quest open.

## Known failures

- An approval you cannot see on the page did not happen: approvals are made by the person or the judge, never by you.
- `REFUSED: ...` from `desk` is the studio refusing a step; read the message, fix the cause, do not retry blindly.
- `studio offline (reconnecting)`: the editor is reloading; wait and retry (or run `start.sh` again).
- Two agents on one item: the lock holder edits, the other gets `busy`.
