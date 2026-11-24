# Pixel Studio platform (step 1)

A person and an agent review the same Pixel Art Studio character together. The `.pas` is the character: areas the
person marks become plugin marks in it, every edit is a plugin verb, and comment threads live in `review.json` beside it.

## Start

1. `studio/setup_studio.sh ./PAS-Studio` installs `StudioBridge` into a Unity project containing Pixel Art Studio
   (default `./PAS-Studio`, or `$PAS_STUDIO_PROJECT`).
2. Create a character from directional views and a brief, then start the studio server (and the headless Unity editor
   bridge if it is not already running):
   ```bash
   python3 -m studio.make_character Showcase_mech examples/showcase_mech/views --brief examples/showcase_mech/brief.json --mirror
   bash studio/start.sh ./PAS-Studio/Assets/Characters/Showcase_mech
   ```
   The bridge listens on `127.0.0.1:8765` (`curl 127.0.0.1:8765/health`), and the studio web UI opens at
   `http://127.0.0.1:8780`.

Never run a batch Unity (`studio/batch_smoke.sh`) on `PAS-Studio` while the studio editor is open.

## Person

Pick a direction and a frame; toggle PARTS (each layer tinted, each with its own switch), BONES and NOTES. Drag on
the sprite to mark an area; every drag adds a marker, each with its own note. SEND NOTES. Quests the agent marks
CHECK ME get ACCEPT or REOPEN; any quest takes a REPLY.

## Agent

```
python3 -m studio.desk feedback                 # open and reopened quests as JSON
python3 -m studio.desk fixed c001 "what changed"
python3 -m studio.desk reply c002 "question or note"
python3 -m studio.desk status
python3 -m studio.desk wait --timeout 600       # a status line at least every 60 s; CHANGED when the person acts
```

Edits go through `POST /api/ops {"holder": "agent", "items": ["S/layer:3"], "ops": [plugin ops]}`; an item another
holder has locked is refused with `{"exit": 1, "busy": [...]}`.

## Bones for a cel-animated character

`python3 -m studio.joints CHARACTER_DIR LAYER_PNG_DIR OUT.json` puts a joint where each part meets its parent (the
`bones` map in `character.json`) on every frame, and writes `pas.pose.set` ops that set only the pivot: the picture
does not change. Export the parts first with `pas.layer.exportPng` per layer and frame, named `l{layer}_f{frame}.png`.

## Where things live

| What | Where |
|---|---|
| Areas | Custom box marks in the `.pas`, named c001, c002, … |
| Notes, replies, states | `review.json` beside the `.pas` |
| Bones | Zero-angle poses with pivots in the `.pas`; parent links in `character.json` |
| Renders | `PAS-Studio/StudioRenders/<Name>/`, cached per document revision |

## When the studio drops

The page shows STUDIO RECONNECTING and recovers by itself when the editor is back; `desk` keeps answering and says
"studio offline". Notes are answered at once and written into the `.pas` in the background (a save can take 10 s or
more in the editor); the header shows SAVING TO .PAS while writes are queued.

## Stages 3 and 4: skeleton and segmentation

`python3 -m studio.make_character NAME VIEWS_DIR` turns `S.png … SW.png` into one `.pas` per direction (the view as
layer 0, `design`), `character.json` and a drafted skeleton: one biped template widened to the figure (measured at
the waist on the front and back views), with each joint mirrored into the `.pas` as a point mark `j.<joint>`.

- **Skeleton** (stage node 3): drag any joint onto the art (it snaps to pixel centres). SOLVE builds one 3D skeleton
  from every view, each with its own offset and scale; a joint more than 1.5 px from where the 3D skeleton puts it
  turns red with its error. The 3D panel turns with the YAW slider. APPROVE VIEW marks a direction done (✔ on its tab).
- **Segment** (stage node 4): SPLIT puts every pixel on its nearest bone, snaps the borders to colour edges, adopts
  stray fragments, and gives pixels far from every bone to a held item (`item_l`/`item_r`, the nearer hand's). The
  parts become layers in the `.pas` (design hidden and locked under them; together they equal the view exactly).
  Pick a part chip and drag to paint pixels into it. CHECK FILLS turns each limb ±40° on a copy in the plugin and
  counts the holes it leaves: those are the hidden fills the agent still has to draw.

## Stages 5 to 7: cels, motion and assembly

- **Motion** (stage node 6): pick walk, run or idle and its settings (degrees; frames; fps), or let the agent write
  keyframes (`POST /api/motion {"name", "keyframes": [{"rots": {"hip_l": [pitch, roll], …}, "root": [x, y, z]}], "fps"}`;
  pitch swings a hanging limb forward, roll toward the character's left). Walk and idle keep the lowest foot on the
  ground, so the body drops when the legs spread; a run leaves it.
- **Cels** (stage node 5): BUILD CELS works out the angles each part needs for the motion in this view (15° steps for
  a figure 48 px or taller, else 30°). It first gives every part hidden fills: each part grows under the parts it hinges
  with (six rings) and under any other cover (two rings), written into the direction's `.pas` without changing the
  picture. Then the plugin turns every part with RotSprite into `<dir>_cels.pas` (one layer per part, one frame per
  angle), where the agent cleans them. Click a cel to approve or reject it; APPROVE ALL.
- **Assembly** (stage nodes 6 and 7): ASSEMBLE projects every motion frame into the view and picks each part's nearest
  approved cel. It places each part by whole pixels: a child is placed from its parent; a part only moves or changes
  cel when the motion is well past where it was drawn; a bone the view shortens slides its cel toward its pivot. Parts
  are ordered by depth, the frames and a tag go into `<dir>.pas`, and the plugin checks every frame for tears (a chip
  per frame). PLAY previews the cycle.
- Side views: where both sides project onto the same place, the near side gets the pixels, and a far limb the view all
  but hides gets a darkened copy of the near limb as a stand-in. Once two views are approved, only approved views
  shape the 3D skeleton; a moved joint un-approves its view.

## Step 3: brief, review modes, checks, desk, gate, skill

- `bash studio/start.sh CHARACTER_DIR` brings the editor (if its bridge is down) and the server up and prints the page
  link. `make_character … --brief brief.json` starts a character from a brief.
- `brief.json`: size (16-64; below 32 the pose-drawing path), directions, animations (several per character; each
  re-assembly replaces only its own frames), review mode per stage (`person`, `judge`, `auto` for assembly only).
- Approvals: the person on the page, or the judge with `desk approve … --evidence PNG --as judge`. The worker cannot
  approve its own work. A re-split or a re-assembly needs a new approval. The stage map shows approved/total.
- Every assembly runs the frame checks (holes, joint cracks, strays, jitter, off-palette, depth order, fill sticking
  out). Each failure is a quest by `check` with a mark in the `.pas`, closed by itself when a later assembly passes.
  A gap the art itself has (background between a staff and the robe, painted `none`) is not a hole. Approving an
  animation waives the failures the reviewer saw; its check quests no longer hold the gate.
- `python3 -m studio.desk` drives every stage from a terminal (see its help), makes evidence crops and gifs, and
  `desk gate` prints DONE only when nothing is open.
- The skill: `skills/pixel-studio/SKILL.md` (worker) and `skills/pixel-studio/JUDGE.md` (judge).

## Dry run (19 Nov): a Claude Haiku 5.5 worker, a judge, the mage

A hooded mage with a staff (S and E views, walk and idle, every stage judged), made by a Haiku 5.5 worker from the
skill alone, with Claude Opus as the judge.

- 92 minutes, 185 worker tool calls. Skeleton: 1 round. Segment: 6 rounds over both views (robe and shadow to the
  torso, the staff's outline with the staff, background gaps to `none`). Cels: 3 rounds on E. Assembly: S walk 2
  rounds; S idle, E idle and S walk approved; E walk left with 33 small check failures (1-2 px gaps beside the staff
  and around the boots) when the worker stopped.
- No false "done": the worker's last report named every open item.
- What the run found in the studio (all fixed, tests added): repeated paints stacked duplicate part layers or
  removed the wrong ones (indices were taken when a write was queued, not when it ran); a held item could drift off
  its hand (it now rides the hand its forearm cel draws: E walk 61 -> 33 failures, grip cracks 16 -> 1); the art's own
  gaps counted as holes (E idle 8 -> 0); depth ties (head and torso) went by input order; check quests that passed
  and the worker's own review asks held the gate; there was no way to erase background pixels from the split
  (`paint DIR none`).
- What it taught the skill (in SKILL.md and JUDGE.md): robes, long skirts and ground shadows are torso; boots are
  shins; an item's outline goes with the item; background through a gap is `none`; fix in the split, not cel by cel.

## Bodies (20 Nov): five stand-ins, one per body

![the five stand-ins](docs/standins.gif)

Every body type through the studio, S and E, judged, by me acting as the worker. Designs from the design pipeline
(`pipeline/standins.json`); none is a benchmark subject. Each finished with `desk gate` printing DONE.

| Stand-in | Body | Size | Animations | Cels (S / E) | What it showed |
|---|---|---|---|---|---|
| Crate | `object` + `lid` extra | 48 | idle (fx glint), open (states `open1`, `open2`) | 2 parts, 1 angle, 2 states each | a lid that cannot turn open from the front needs drawn state cels; an fx layer survives re-assembly |
| Robot | `biped` + `gear` spin extra | 48 | walk (gear spin 45/frame), popgear (move + hide) | 12 parts x 24 angles / 10 x 6 | a spin forces a full circle of angles on every part (288 cels in S); a small gear turned by RotSprite is noise: draw tooth states instead. In E the gear is hidden, so popgear is still there |
| Wolf | `quadruped` | 48 | walk, idle | 6 x 1 / 12 x 5 | joints placed from the silhouette, legs painted by region, far legs as stand-ins |
| Wyvern | `winged` | 48 | fly, idle | 10 x 9 / 12 x 7 | wings as arms flap through the roll channel; region painting splits wings from body |
| Villager | `biped`, pose path | 24 | walk (6 frames) | none (drawn) | the pose path end to end: skeleton, guides, frames redrawn on `art`, checks clean |

What the stand-ins found in the studio (fixed, tests added where code changed):
- `make_character` handed the editor relative view paths; the plugin imported nothing and the run went on. It passes
  absolute paths now and stops when the plugin refuses.
- Re-importing an fx layer sent its empty frames, which the plugin refuses ("no visible pixels"); empty frames are
  skipped.
- An op list the plugin refused half way left its earlier edits unsaved in the editor, and a later save wrote them.
  The bridge now discards every document a refused list opened.
- The evidence crops ran out of colours past 12 parts (16 now).
- Approving a misspelt item (`S|walk` for `S/walk`) was stored and never counted; it is refused now, with the
  item names the brief has.
- `pas.layer.importPng` adds the picture on top of what the frame holds: on the pose path, clear the frame first.

Fixed after: each part is now turned only to the angles it needs (a spinning part to the full circle, a held item to
its forearm's angles, a loose part to its move angles). The robot's S view went from 288 cels to 35, with the same
frames and the same check results.
