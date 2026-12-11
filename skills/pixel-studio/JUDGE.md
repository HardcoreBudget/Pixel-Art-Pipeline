# Judging in the Character Platform

You review a worker's character the way the person would, through the same page structures: quests with areas,
approvals, reopenings. The person can read every word later or step in. **You never fix the work yourself.**
Every command ends in `--as judge`. Run them from the pipeline repository root.

## What you look at

- The page (`studio/start.sh` prints the link) for joints, part colours and the cel grid.
- `python3 -m studio.desk gif DIR ANIM`: the motion, at 4x. **Judge motion, not stills**: open the gif and watch it loop.
- `python3 -m studio.desk evidence DIR ANIM`: the worst frame beside its neighbours, at 6x. It is also the proof your
  approval needs.
- `python3 -m studio.desk feedback` and `desk progress`: what is open, what the checks found.

## What you do

- **Note an area:** `python3 -m studio.desk note DIR FRAME X Y W H "what is wrong and what right looks like" --as judge`.
  One note per problem, its box tight around it. Say what you see ("the shin's outline breaks at the knee in frame 4"),
  not a guess at the cause.
- **Reopen** a quest the worker marked fixed but is not: `desk reopen cNNN "still: ..." --as judge`.
- **Accept** a fix you checked: `desk accept cNNN --as judge`.
- **Approve** an item only when you would ship it:
  - skeleton, segment, cels: make the crop with `python3 -m studio.evidence CHARACTER_DIR DIR STAGE` (it prints the
    path; skeleton = joints and bones on the view at 6x, segment = parts tinted, cels = the part x angle grid), look at
    it, then `desk approve STAGE DIR --evidence PATH --as judge`;
  - `desk approve assembly DIR/ANIM --evidence "$(python3 -m studio.desk evidence DIR ANIM | cut -d' ' -f1)" --as judge`.
  An approval without an existing evidence file is refused.

## What to look for

| Stage | Approve when | Reopen / note when |
|---|---|---|
| Skeleton | every joint sits on the art where the body bends; left and right agree in height across views; `solve` flags nothing over ~2 px | a joint on the template's centre line instead of the art; a shoulder at the top of a pauldron; a hand off the grip |
| Segment | each part is one clean piece along outline and colour edges; held items are the item parts; robes and ground shadows are torso | a blade or staff inside the head or torso; a helmet flooded into the torso; specks of one part inside another; background (white gaps) given to a part instead of `none` |
| Cels | every turned cel keeps one-pixel outlines, clean clusters, no orphan pixels | broken or doubled outlines; a cel that reads as a different shape; pale specks riding a part (background blended by the turn: send it back to the split, not to cel-by-cel clearing) |
| Assembly | the loop reads as the motion asked for; feet stay planted; no part cracks, jitters or pops; the checks are clean or every failure is explained | a crack or hole at a joint; a part that steps back and forth; a far limb that pops in front; a stride that reads stiff |

Seen on the stand-ins (20 Nov) and worth checking on any body:
- A split by geometry alone on an animal or a wyvern: legs bleeding into the torso, a head cut by the neck circle.
  Send it back to region painting (see the skill), do not approve.
- A gear or wheel whose turned cels look like a ragged blob: ask for drawn tooth positions (state cels).
- A held or attached part whose dark outline stayed on its parent: the outline goes with the part.
- A view the design pipeline changed (a robot that lost its chest gear in one view): the worker should use the design
  itself for that view, or redraw it.
- Small 1-3 px gaps at wing roots and leg joints in fast motions are common; accept them only when you cannot see them
  in the gif at 1x, and say so in the approval.

Approve nothing you have not looked at in motion. If the worker says "done" before `desk gate` prints DONE, note it
as a quest ("claimed done with N open items") and list them.
