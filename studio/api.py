"""What the platform's routes do, testable without HTTP. The bridge is the only way to the .pas."""
import json
import os
import queue
import sys
import threading
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from studio import bodies
from studio import assemble as asm
from studio.approvals import ApprovalStore
from studio import brief as br
from studio import cels as ce
from studio import checks as ck
from studio import fills as fl
from studio import fx as fxl
from studio import motion as mo
from studio import pose as ps
from studio import segment as sg
from studio import skeleton as sk
from studio import stages as st

_COLOURS = [(255, 84, 112), (62, 224, 143), (255, 207, 63), (79, 180, 255), (255, 156, 43), (180, 108, 255),
            (70, 240, 240), (255, 106, 213), (188, 246, 12), (255, 179, 179), (22, 197, 176), (230, 190, 255)]


FILL_BY = 6                 # how far each part grows under its covers (pivot reach x sin of a walk's turn, plus one)


def has_motion(spec):
    """An animation the brief gives only as a prompt has no motion until the worker writes its keyframes."""
    return bool(spec) and ("keyframes" in spec or "template" in spec)


class StudioRefused(RuntimeError):
    pass


class StudioApi:
    def __init__(self, character, bridge, locks, review):
        self.ch, self.bridge, self.locks, self.review = character, bridge, locks, review
        self._docs = {}
        # Mark writes go through one background worker, in order: a save can take 10+ s in the editor, and a note
        # never changes pixels, so the person should not wait for it.
        self._writes = queue.Queue()
        self._pending = 0
        self._pending_mu = threading.Lock()
        threading.Thread(target=self._writer, daemon=True, name="mark-writer").start()
        self.skel = st.SkeletonStore(self.ch.skeleton_path)
        self.cels = ce.CelStore(self.ch.cels_path)
        self.approvals = ApprovalStore(self.ch.folder / "approvals.json")
        self.body = self.ch.body

    def _writer(self):
        while True:
            ops = self._writes.get()
            try:
                if callable(ops):                   # built when it runs: layer indices as they are now
                    ops = ops()
                self.bridge.ops(ops)
            except Exception as e:                  # the thread stays in review.json; the mark is re-sent by the agent
                print(f"[studio] mark write failed: {e}", file=sys.stderr, flush=True)
            finally:
                with self._pending_mu:
                    self._pending -= 1
                self._writes.task_done()

    def pending_writes(self):
        with self._pending_mu:
            return self._pending

    def flush(self):
        """Waits until every queued mark write has reached the bridge."""
        self._writes.join()

    def _path(self, direction):
        return self.ch.directions[direction]

    def _doc(self, direction):
        res = self.bridge.ops([{"open": self._path(direction)}, {"query": "pas.read.document"}])
        d = res["ops"][1]["data"]
        self._docs[direction] = d
        return d

    def info(self):
        """Name, stage and whether the studio answers: never fails when the studio is down (desk relies on it)."""
        try:
            online = bool(self.bridge.health().get("ok"))
        except Exception:
            online = False
        return {"name": self.ch.name, "stage": self.progress()["stage"], "studio": online, "review": self.review.version(),
                "writes": self.pending_writes()}

    def summary(self):
        out = {}
        for d in self.ch.directions:
            doc = self._doc(d)
            out[d] = {"path": self._path(d), "width": doc["width"], "height": doc["height"], "frames": len(doc["frames"]),
                      "revision": doc["revision"], "tags": [{k: g[k] for k in ("name", "from", "to")} for g in doc.get("tags", [])],
                      "layers": [{k: l[k] for k in ("index", "name", "parent", "group", "visible")} for l in doc["layers"]]}
        return {"name": self.ch.name, "stage": self.progress()["stage"], "directions": out, "template": self.ch.template,
                "parents": self.body.parents, "parts": list(self.body.parts), "body": self.body.name}

    def render(self, direction, frame, kind, layer=None):
        rev = (self._docs.get(direction) or self._doc(direction))["revision"]
        suffix = "" if kind == "composite" else f"_l{int(layer)}"
        out = self.ch.render_dir / f"{direction}_f{int(frame)}_r{rev}{suffix}.png"
        if out.exists():
            return out
        if kind == "composite":
            q = {"query": "pas.render.frame", "args": {"frame": int(frame), "scale": 1, "out": str(out), "overwrite": True}}
        else:
            q = {"query": "pas.layer.exportPng", "args": {"layer": int(layer), "frame": int(frame), "out": str(out), "overwrite": True}}
        self.bridge.ops([{"open": self._path(direction)}, q])
        return out

    def bones(self, direction, frame):
        doc = self._docs.get(direction) or self._doc(direction)
        names = {l["index"]: l for l in doc["layers"]}
        index_of = {l["name"]: l["index"] for l in doc["layers"]}
        parent_of = lambda i: index_of.get(self.ch.bones.get(names[i]["name"]), names[i]["parent"])
        res = self.bridge.ops([{"open": self._path(direction)}, {"query": "pas.read.poses", "args": {"frame": int(frame)}}])
        out = []
        for p in res["ops"][1]["data"]["poses"]:
            if p.get("pivot") is None or p["frame"] != int(frame):
                continue
            e = p["effective"]
            out.append({"layer": p["layer"], "name": names[p["layer"]]["name"], "parent": parent_of(p["layer"]),
                        "x": float(p["pivot"][0] + e["x"]), "y": float(p["pivot"][1] + e["y"])})
        return out

    def comment(self, direction, frame, areas, author):
        threads = [self.review.new_thread(direction, frame, a["rect"], a["text"], author) for a in areas]
        ops = [{"open": self._path(direction)}]
        for t in threads:
            x, y, w, h = t["rect"]
            ops.append({"do": "pas.marks.box", "args": {"frame": int(frame), "name": t["name"], "kind": "Custom",
                                                         "x": x, "y": y, "width": w, "height": h}})
        ops.append({"save": True})
        self._queue(ops)
        return threads

    def message(self, text, author):
        """An instruction for the agent with no area: a thread like a note, nothing written to the .pas."""
        return self.review.new_thread(None, None, None, text, author, kind="message")

    def reply(self, name, text, author):
        return self.review.reply(name, text, author)

    def set_state(self, name, state, author):
        return self.review.set_state(name, state, author)

    def ops(self, ops, holder, items):
        busy = self.locks.busy(items, holder)
        if busy:
            return {"exit": 1, "busy": busy, "ops": []}
        for i in items:
            self.locks.acquire(i, holder)
        if not ops or "open" not in ops[0]:
            direction = (items[0].split("/")[0] if items else next(iter(self.ch.directions)))
            ops = [{"open": self._path(direction)}] + list(ops)
        res = self.bridge.ops(ops)
        self._docs.clear()
        if res.get("exit") == 0:                                  # a cel cleaned or a state drawn: its PNG follows
            for o in ops:
                p = str(o.get("open", ""))
                d = Path(p).name[:-len("_cels.pas")] if p.endswith("_cels.pas") else None
                if d and d in self.cels.data and self.cels.data[d]:
                    e = self.cels.data[d]
                    self._export_cels(d, e["parts"], e["angles"])
        return res

    # --- stage 3: skeleton
    def _queue(self, ops):
        with self._pending_mu:
            self._pending += 1
        self._writes.put(ops)

    def skeleton(self):
        return self.skel.data

    def set_joint(self, direction, joint, x, y):
        self.skel.set_joint(direction, joint, x, y)
        self._queue(st.joint_mark_ops(self._path(direction), {joint: (x, y)}))
        return self.skel.data["views"][direction]

    def solve(self):
        """Every view shapes the 3D skeleton until two are approved; from then on only the approved ones do, so the
        drafts still waiting for the person cannot pull it off."""
        mirrored = self.brief().get("mirror", {})
        views = {d: v for d, v in self.skel.data["views"].items() if d not in mirrored}   # a mirror is drawn by flipping
        approved = [d for d in self.skel.data.get("approved", []) if d in views]
        use = approved if len(approved) >= 2 else list(views)
        res = sk.solve({d: {j: tuple(p) for j, p in views[d].items()} for d in use}, body=self.body)
        self.skel.set_solved(res)
        self._auto("skeleton", [d for d in views if d in self.brief()["directions"] and not any(f[0] == d for f in res["flagged"])])
        return res

    def _auto_assembly(self, direction, name, failures):
        """Auto review of an assembly: clean checks leave an approval record (a mirror flips approved frames only);
        failing ones take it away."""
        if self.brief()["review"].get("assembly") != "auto":
            return
        if failures:
            self.approvals.unapprove("assembly", f"{direction}/{name}")
        else:
            self._auto("assembly", [f"{direction}/{name}"])

    def _auto(self, stage, items):
        """Auto review (the benchmark's alone mode): the studio approves an item of an `auto` stage once that stage's
        rule holds - skeleton: the view has no flagged joint after a solve; segment: a split or paint ran; cels: built."""
        if self.brief()["review"].get(stage) != "auto":
            return
        for item in items:
            self.approvals.approve(stage, item, "auto", None)
            if stage == "skeleton":
                self.skel.approve(item)
            elif stage == "cels":
                self.cels.approve_all(item)

    def approve_view(self, direction):
        self.skel.approve(direction)

    def unapprove_view(self, direction):
        self.skel.unapprove(direction)

    # --- stage 4: segmentation
    def _view_rgba(self, direction):
        return np.asarray(Image.open(self.ch.views_dir / f"{direction}.png").convert("RGBA"))

    def _write_parts(self, direction, rgba, labels, changed=None):
        st.save_labels(st.labels_path(self.ch, direction), labels)
        extra = sg.standins(rgba, labels, sk.YAW[direction], body=self.body)
        pngs = st.write_part_pngs(rgba, labels, self.ch.render_dir / "parts", direction, extra=extra, body=self.body)
        return pngs, sorted(extra)

    def segment(self, direction):
        rgba = self._view_rgba(direction)
        ys = np.nonzero(rgba[..., 3])[0]
        joints = {j: tuple(p) for j, p in self.skel.data["views"][direction].items()}
        labels = sg.label_map(rgba, joints, height=float(ys.max() + 1 - ys.min()), bias=sg.side_bias(sk.YAW[direction], self.body), body=self.body)
        pngs, standins = self._write_parts(direction, rgba, labels)
        self.approvals.unapprove("segment", direction)             # a new split needs a new look
        self._queue_part_layers(direction, pngs)
        self._auto("segment", [direction])
        names = list(self.body.parts)
        return {"parts": [n for n in names if n in pngs], "standins": standins,
                "pixels": {n: int((labels == i).sum()) for i, n in enumerate(names) if n in pngs}}

    def _queue_part_layers(self, direction, pngs):
        """Writes the part images into the direction's part layers. The ops are built when the write runs, from the
        document as it is then: indices worked out when queued go stale behind a reorder or another write."""
        path = self._path(direction)
        self._queue(lambda: st.part_layer_ops(path, pngs, existing=[l["name"] for l in self._doc(direction)["layers"]], body=self.body))

    def _layer_index(self, direction):
        doc = self._doc(direction)
        return {l["name"]: l["index"] for l in doc["layers"]}

    def paint(self, direction, part, pixels):
        rgba = self._view_rgba(direction)
        labels = st.load_labels(st.labels_path(self.ch, direction))
        k = -1 if part == "none" else list(self.body.parts).index(part)      # "none": a pixel no part shows (background)
        changed = 0
        for x, y in pixels:
            if 0 <= y < labels.shape[0] and 0 <= x < labels.shape[1] and rgba[y, x, 3] > 0 and labels[y, x] != k:
                labels[y, x] = k
                changed += 1
        if not changed:
            return {"changed": 0}
        pngs, _ = self._write_parts(direction, rgba, labels)
        self.approvals.unapprove("segment", direction)
        self._queue_part_layers(direction, pngs)
        self._auto("segment", [direction])
        return {"changed": changed}

    def fill_check(self, direction):
        index = self._layer_index(direction)
        pivots = {}
        joints = self.skel.data["views"][direction]
        for part, p in self.body.parts.items():
            a = p["bones"][0][0] if p["bones"] else p.get("hand")      # an item turns about its hand
            if a in joints:
                pivots[part] = tuple(joints[a])
        out_dir = self.ch.render_dir / "checks"
        out_dir.mkdir(parents=True, exist_ok=True)
        limbs = [p for p, q in self.body.part_parent.items() if q and self.body.parts[p]["bones"]]
        res = self.bridge.ops(st.fill_check_ops(self._path(direction), index, pivots, out_dir, limbs=limbs))
        report = {}
        for op in res["ops"][1:]:
            data = op.get("data") or {}
            path = op.get("path") or data.get("path")
            name = Path(path).stem if path else ""
            if not name.startswith("fill_"):
                continue
            part, sign = name[5:].rsplit("_", 1)
            holes = int(data.get("pinholes", 0)) + int(data.get("islands", 0))
            report.setdefault(part, {})["plus" if sign.startswith("p") else "minus"] = holes
        return report

    def labels(self, direction):
        labels = st.load_labels(st.labels_path(self.ch, direction))
        img = np.zeros(labels.shape + (4,), np.uint8)
        for i in range(len(self.body.parts)):
            r, g, b = _COLOURS[i % len(_COLOURS)]
            img[labels == i] = (r, g, b, 255)
        out = self.ch.render_dir / "labels" / f"{direction}_overlay.png"
        Image.fromarray(img, "RGBA").save(out)
        return out

    # --- stage 0: brief
    def brief(self):
        return br.load(self.ch.folder)

    def set_brief(self, b):
        br.validate({**br.DEFAULT, **b})
        body = bodies.with_extras(bodies.get(self.ch.template), b.get("extras", []))
        rest = {j: tuple(p) for j, p in sk.complete(self._rig()[0], body).items()}
        for spec in b.get("animations", []):
            if has_motion(spec):                                  # a prompt-only animation waits for its keyframes
                mo.motion_frames(spec, rest, body.parents, body=body)  # a bad one is refused before anything is written
        out = br.save(self.ch.folder, b)
        self.body = self.ch.body                                  # extras may have changed
        return out

    # --- stage 6: motion
    def motion(self, name=None):
        anims = self.brief()["animations"]
        return next((a for a in anims if a["name"] == name), None) if name else anims[0]

    def set_motion(self, spec):
        """Replaces the animation with spec's name in the brief, or adds it."""
        rest, parents, _ = self._rig()
        mo.motion_frames(spec, rest, parents, body=self.body)     # raises on a bad spec before anything is written
        b = self.brief()
        anims = [a for a in b["animations"] if a["name"] != spec["name"]]
        i = next((k for k, a in enumerate(b["animations"]) if a["name"] == spec["name"]), len(anims))
        anims.insert(i, spec)
        br.save(self.ch.folder, {**b, "animations": anims})
        return spec

    def _rig(self):
        if not self.skel.data.get("solved"):
            self.solve()
        sol = self.skel.data["solved"]
        joints = sk.complete(sol["joints"], self.body)
        return ({j: tuple(p) for j, p in joints.items()}, self.body.parents, sol["views"])

    def _screen(self, direction, joints3d):
        v = self._rig()[2][direction]
        return {j: asm.to_screen(p, sk.YAW[direction], v["offset"], v["scale"]) for j, p in joints3d.items()}

    def _rest_projected(self, direction):
        """The rest pose as the 3D skeleton draws it in this view: motion frames are compared with this, so the
        solve's small per-view errors cancel instead of shifting every frame."""
        return self._screen(direction, self._rig()[0])

    def _posed3d(self, name=None):
        if not has_motion(self.motion(name)):
            return []                                             # a prompt the worker has not turned into motion yet
        rest, parents, _ = self._rig()
        return mo.motion_frames(self.motion(name), rest, parents, body=self.body)

    def _posed2d(self, direction, name=None):
        return [self._screen(direction, f) for f in self._posed3d(name)]

    # --- stage 5: cels
    def _cels_asset(self, direction):
        return f"Assets/Characters/{self.ch.name}/{direction}_cels.pas"

    def _part_pngs(self, direction):
        d = self.ch.render_dir / "parts"
        return {p: str(d / f"{direction}_{p}.png") for p in self.body.order if (d / f"{direction}_{p}.png").exists()}

    def build_cels(self, direction):
        self.flush()                                              # part layers queued by SPLIT land first
        rgba = self._view_rgba(direction)
        ys = np.nonzero(rgba[..., 3])[0]
        step = ce.step_for(int(ys.max() + 1 - ys.min()))
        pngs = self._part_pngs(direction)
        parts = [p for p in self.body.order if p in pngs]
        posed, moves = [], {}
        for a in self.brief()["animations"]:                      # every animation, and the turns its moves give
            fr = self._posed2d(direction, a["name"])
            posed += fr
            for ch in mo.frame_channels(a, len(fr)) if fr else []:
                for part, mv in ch.get("move", {}).items():
                    if len(mv) > 2:
                        moves.setdefault(part, []).append(mv[2])
        own = ce.needed_by_part(posed, self._rest_projected(direction), step, parts, body=self.body, extra=moves)
        angles = sorted(set().union(*own.values()))
        art = self.skel.data["views"][direction]                  # cels turn about the joints placed on the art
        pivots = {p: tuple(art[self.body.rig[p][0]]) for p in parts}
        pngs = self._fill_parts(direction, pngs, parts)
        asset = self._cels_asset(direction)
        ops = ce.cel_ops(asset, pngs, angles, pivots, rgba.shape[1], rgba.shape[0], body=self.body, part_angles=own)
        keep = {}
        old = self.cels.data.get(direction) or {}
        if old.get("states"):                                     # states are recorded only once the document exists
            kdir = self.ch.render_dir / "cels" / f"{direction}_states_kept"
            self._export_cels(direction, old["parts"], old["angles"], out=kdir, part_angles=old.get("part_angles"))  # drawn states survive a rebuild
            keep = {p: {n: kdir / ce.cel_png(p, ce.state_key(n)) for n in ns} for p, ns in old["states"].items() if p in parts}
        if (self.ch.folder / f"{direction}_cels.pas").exists():
            doc = self.bridge.ops([{"open": asset}, {"query": "pas.read.document"}])["ops"][1]["data"]
            wipe = [{"do": "pas.frame.remove", "args": {"frame": f}} for f in range(len(doc["frames"]) - 1, 0, -1)]
            wipe += [{"do": "pas.layer.remove", "args": {"layer": i}} for i in range(len(doc["layers"]) - 1, 0, -1)]
            wipe += [{"do": "pas.pixels.clear", "args": {"layer": 0, "frame": 0}}]
            ops = [{"open": asset}] + wipe + ops[1:]
        self._run(ops)
        states, frame = {}, len(angles)
        for p, ns in keep.items():
            for n, png in ns.items():
                self._run(ce.state_ops(asset, parts.index(p), frame, png))
                states.setdefault(p, {})[n] = frame; frame += 1
        self.cels.set_built(direction, parts, angles, states, part_angles=own)
        self._export_cels(direction, parts, angles, part_angles=own)
        self._auto("cels", [direction])
        return {"parts": parts, "angles": angles, "part_angles": own, "cels": sum(len(v) for v in own.values()),
                "states": {p: sorted(ns) for p, ns in states.items()}}

    def _run(self, ops):
        res = self.bridge.ops(ops)
        bad = [(i, o.get("message")) for i, o in enumerate(res.get("ops", [])) if o.get("ok") is False]
        if bad:
            raise StudioRefused(f"op {bad[0][0]} refused: {bad[0][1]}")
        return res

    def _fill_parts(self, direction, pngs, parts):
        """Hidden fills under each part's covers, in the view's depth order; written into the direction's part
        layers (reordered to that depth order, so frame 0 still shows exactly the view) and used for the cels."""
        order = asm.draw_order(self._rig()[0], sk.YAW[direction], parts, body=self.body)
        arrays = {p: np.asarray(Image.open(pngs[p]).convert("RGBA")) for p in parts}
        filled = fl.extend_under(arrays, order, by=FILL_BY, covers=ce.hinges(self.body))
        fdir = self.ch.render_dir / "parts" / "filled"
        fdir.mkdir(parents=True, exist_ok=True)
        out = {}
        for p in parts:
            out[p] = str(fdir / f"{direction}_{p}.png")
            Image.fromarray(filled[p], "RGBA").save(out[p])
        doc = self._doc(direction)
        names = [l["name"] for l in doc["layers"]]
        reorder = asm.reorder_ops(names, [p for p in order if p in names])
        sim = names[:]
        for o in reorder:
            sim.insert(o["args"]["to"], sim.pop(o["args"]["layer"]))
        ops = [{"open": self._path(direction)}] + reorder
        for p in parts:
            if p in sim:
                i = sim.index(p)
                ops += [{"do": "pas.pixels.clear", "args": {"layer": i, "frame": 0}},
                        {"do": "pas.layer.importPng", "args": {"path": out[p], "layer": i, "frame": 0}}]
        self._run(ops + [{"save": True}])
        self._docs.pop(direction, None)
        return out

    def _export_cels(self, direction, parts, angles, out=None, part_angles="stored"):
        """Every cel to a PNG: the turned ones by angle (each part's own angles), the drawn states by name."""
        if part_angles == "stored":
            part_angles = (self.cels.data.get(direction) or {}).get("part_angles")
        out = out or self.ch.render_dir / "cels" / direction
        out.mkdir(parents=True, exist_ok=True)
        ops = ce.export_ops(self._cels_asset(direction), parts, angles, out, part_angles=part_angles)
        for part, names in (self.cels.data.get(direction, {}).get("states") or {}).items():
            for n, frame in names.items():
                ops.append({"query": "pas.layer.exportPng", "args": {"layer": parts.index(part), "frame": frame,
                            "out": str(out / ce.cel_png(part, ce.state_key(n))), "overwrite": True}})
        self._run(ops)
        return out

    # --- the pose-drawing path (16-24 px)
    def pose_path(self):
        return br.path_for(self.brief()["size"]) == "pose-drawing"

    def pose(self, direction, name):
        """Lays out an animation to draw: per frame the design picture on "art" (what was drawn there before is
        kept, by its place in the animation) and the posed skeleton on a hidden "guide" layer; a zoomed guide PNG
        per frame for the worker to look at."""
        spec = self.motion(name)
        if spec is None:
            raise StudioRefused(f"no animation {name!r}; the brief has: {', '.join(a['name'] for a in self.brief()['animations'])}")
        name = spec["name"]
        self.flush()
        path = self._path(direction)
        doc = self._doc(direction)
        names = [l["name"] for l in doc["layers"]]
        for layer in ("art", "guide"):
            if layer not in names:
                self._run([{"open": path}, {"do": "pas.layer.add", "args": {"name": layer, "index": len(names)}}, {"save": True}])
                names.append(layer)
        self._docs.pop(direction, None)                           # added at the end: names holds their indices
        index = {n: names.index(n) for n in ("art", "guide")}
        tags = doc.get("tags", [])
        own = next((t for t in tags if t["name"] == name), None)
        pdir = self.ch.render_dir / "pose" / direction / name
        pdir.mkdir(parents=True, exist_ok=True)
        keep = {}
        if own:
            kdir = pdir / "kept"
            for old in kdir.glob("art_*.png"):
                old.unlink()
            self._run(fxl.export_ops(path, index["art"], range(own["from"], own["to"] + 1), kdir, "art"))
        posed = self._posed2d(direction, name)
        if own:
            keep, _ = fxl.kept(pdir / "kept", "art", len(posed))
        design = Image.open(self.ch.views_dir / f"{direction}.png").convert("RGBA")
        rest2d = self._rest_projected(direction)
        frame_pngs, guides = [], []
        for k, p2 in enumerate(posed):
            gpath, zpath = pdir / f"guide_{k}.png", pdir / f"{direction}_{name}_f{k}.png"
            ps.guide_layer(design.size, p2, self.body.parents).save(gpath)
            ps.guide_image(design, rest2d, p2, self.body.parents).save(zpath)
            guides.append(str(zpath))
            frame_pngs.append({"art": keep.get(k, str(self.ch.views_dir / f"{direction}.png")), "guide": str(gpath)})
        start = asm.first_frame(tags, name, len(doc["frames"]))
        ops = asm.assembly_ops(path, frame_pngs, index, tags, name, spec.get("fps", 8), len(doc["frames"]))
        ops = ops[:-1] + [{"do": "pas.layer.properties", "args": {"layer": index["guide"], "visible": False}}] + ops[-1:]
        self._run(ops)
        self._docs.pop(direction, None)
        self.approvals.unapprove("assembly", f"{direction}/{name}")
        return {"tag": name, "frames": [start, start + len(posed) - 1], "art_layer": index["art"], "guides": guides,
                "kept": sorted(keep)}

    def _pose_checks(self, direction, name):
        """desk assemble on the pose path: checks the drawn frames (it does not redraw them)."""
        spec = self.motion(name)
        name = spec["name"]
        doc = self._doc(direction)
        own = next((t for t in doc.get("tags", []) if t["name"] == name), None)
        if own is None:
            return {"error": f"lay the frames out first: desk pose {direction} {name}", "missing": []}
        names = [l["name"] for l in doc["layers"]]
        cdir = self.ch.render_dir / "pose" / direction / name / "check"
        self._run(fxl.export_ops(self._path(direction), names.index("art"), range(own["from"], own["to"] + 1), cdir, "art"))
        frames = [np.asarray(Image.open(cdir / f"art_{k}.png").convert("RGBA")) for k in range(own["to"] + 1 - own["from"])]
        design = self._view_rgba(direction)
        rest2d = self._rest_projected(direction)
        posed = self._posed2d(direction, name)
        moved = [max(abs(p[j][0] - rest2d[j][0]) + abs(p[j][1] - rest2d[j][1]) for j in rest2d) > 1 for p in posed]
        heights = [max(v[1] for v in p.values()) - min(v[1] for v in p.values()) for p in posed]
        failures = ps.checks(frames, design, moved, heights)
        d = self.ch.render_dir / "checks"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{direction}_{name}.json").write_text(json.dumps({"failures": failures}, indent=0))
        self._check_quests(direction, name, own["from"], failures)
        self._auto_assembly(direction, name, failures)
        return {"frames": len(frames), "tag": name, "first": own["from"], "failures": failures, "path": "pose-drawing"}

    def add_fx(self, direction, name, behind=False):
        """An fx layer (above the body, or behind it) for the effects of an animation, drawn frame by frame."""
        spec = self.motion(name)
        if spec is None:
            raise StudioRefused(f"no animation {name!r}; the brief has: {', '.join(a['name'] for a in self.brief()['animations'])}")
        doc = self._doc(direction)
        names = [l["name"] for l in doc["layers"]]
        ops, index = fxl.ensure_ops(self._path(direction), names, behind)
        if ops:
            self.flush()
            self._run(ops)
            self._docs.pop(direction, None)
        own = next((t for t in self._doc(direction).get("tags", []) if t["name"] == spec["name"]), None)
        frames = [own["from"], own["to"]] if own else None
        return {"layer": index, "name": fxl.layer_name(behind), "frames": frames,
                "note": None if own else f"assemble {direction} {spec['name']} first: the fx layer is drawn on its frames",
                "draw": f'desk ops \'[{{"open": "{self._path(direction)}"}}, {{"do": "pas.pixels.set", "args": '
                        f'{{"layer": {index}, "frame": F, "x": X, "y": Y, "width": 1, "height": 1, "r": R, "g": G, "b": B, "a": 255}}}}, '
                        f'{{"save": true}}]\' {direction}/layer:{index}'}

    def add_cel_state(self, direction, part, name):
        """A drawn state of a part (a lid half open, a mimic's teeth, a popped panel): a new frame of the cels
        document starting from the part's angle-0 cel, for the worker to redraw. Keyframes pick it with
        "cels": {part: name}."""
        e = self.cels.data.get(direction)
        if not e or part not in e["parts"]:
            raise StudioRefused(f"{part!r} has no cel layer in {direction}; parts: {', '.join(e['parts'])}" if e
                                else f"no cels for {direction} yet: build them first (desk cels {direction})")
        if not __import__("re").match(r"^[a-z0-9_]{1,24}$", name):
            raise StudioRefused(f"a state name needs lowercase letters, digits or _: {name!r}")
        states = e.get("states") or {}
        known = states.get(part, {})
        out = self.ch.render_dir / "cels" / direction
        if name in known:
            frame, new = known[name], False
        else:
            frame, new = len(e["angles"]) + sum(len(v) for v in states.values()), True
        layer = e["parts"].index(part)
        self._run(ce.state_ops(self._cels_asset(direction), layer, frame, out / ce.cel_png(part, 0), new=new))
        self.cels.add_state(direction, part, name, frame)
        self._export_cels(direction, e["parts"], e["angles"])
        return {"part": part, "state": name, "layer": layer, "frame": frame, "asset": self._cels_asset(direction),
                "draw": f'desk ops \'[{{"open": "{self._cels_asset(direction)}"}}, {{"do": "pas.pixels.set", "args": '
                        f'{{"layer": {layer}, "frame": {frame}, "x": X, "y": Y, "width": 1, "height": 1, "r": R, "g": G, "b": B, "a": 255}}}}, '
                        f'{{"save": true}}]\' {direction}_cels/layer:{layer}'}

    def cels_entry(self, direction):
        e = self.cels.data.get(direction)
        if not e:
            return {"parts": [], "angles": [], "approved": []}
        return e

    def cel_image(self, direction, part, angle):
        """The exported cel cropped to the part's box over all its angles (1 px margin), so a grid lines up."""
        d = self.ch.render_dir / "cels" / direction
        e = self.cels.data[direction]
        keys = [a for p, a in self.cels.keys(direction) if p == part]
        imgs = [np.asarray(Image.open(d / ce.cel_png(part, a)).convert("RGBA")) for a in keys if (d / ce.cel_png(part, a)).exists()]
        m = np.any([i[..., 3] > 0 for i in imgs], axis=0)
        out = self.ch.render_dir / "cels" / f"{direction}_{ce.cel_png(part, angle)[:-4]}_crop.png"
        img = Image.open(d / ce.cel_png(part, angle))
        if m.any():
            ys, xs = np.nonzero(m)
            img = img.crop((max(0, xs.min() - 1), max(0, ys.min() - 1), xs.max() + 2, ys.max() + 2))
        img.save(out)
        return out

    def toggle_cel(self, direction, part, angle):
        return self.cels.toggle(direction, part, angle)

    def approve_cels(self, direction):
        self.cels.approve_all(direction)

    # --- stage 7: assembly
    def assemble(self, direction, name=None):
        spec = self.motion(name)
        if spec is None:
            return {"error": "no such animation", "missing": [name]}
        if not has_motion(spec):
            raise StudioRefused(f"write its motion first: desk motion '{{\"name\": \"{spec['name']}\", \"keyframes\": [...]}}'"
                                f" (the brief says: {spec.get('prompt', '')!r})")
        if self.pose_path():
            return self._pose_checks(direction, spec["name"])
        name = spec["name"]
        e = self.cels.data.get(direction)
        if not e:
            return {"error": "no cels", "missing": []}
        missing = [f"{p}|{a}" for p, a in self.cels.keys(direction) if not self.cels.approved(direction, p, a)]
        used = {(p, s) for k in spec.get("keyframes", []) for p, s in k.get("cels", {}).items()}
        absent = sorted(f"{p}|state:{s}" for p, s in used if s not in (e.get("states") or {}).get(p, {}))
        if absent:
            return {"error": "no such state cel (desk celstate DIR PART NAME)", "missing": absent}
        if missing:
            return {"error": "unapproved", "missing": missing}
        self.flush()
        out = self._export_cels(direction, e["parts"], e["angles"])     # the agent may have cleaned them since
        rest2d = self._rest_projected(direction)
        rest3d = self._rig()[0]
        placer = asm.Placer()
        frames_dir = self.ch.render_dir / "frames" / direction / name
        frames_dir.mkdir(parents=True, exist_ok=True)
        frame_pngs, placements = [], []
        posed_all = self._posed2d(direction, name)
        channels = mo.frame_channels(spec, len(posed_all))
        for i, posed in enumerate(posed_all):
            placed = asm.place_frame(rest2d, posed, e["parts"], ce.angles_of(e), placer, body=self.body, channels=channels[i],
                                     all_angles=e["angles"])
            pngs = {}
            for p, pl in placed.items():
                cel = np.asarray(Image.open(out / ce.cel_png(p, ce.state_key(pl["state"]) if pl.get("state") else pl["angle"])).convert("RGBA"))
                path = frames_dir / f"f{i}_{p}.png"
                Image.fromarray(asm.compose_part(cel, pl["dx"], pl["dy"]), "RGBA").save(path)
                pngs[p] = str(path)
            frame_pngs.append(pngs)
            placements.append(placed)
        doc = self._doc(direction)
        names = [l["name"] for l in doc["layers"]]
        order = asm.draw_order(rest3d, sk.YAW[direction], [p for p in e["parts"] if p in names], body=self.body)
        fxs = [n for n in fxl.FX_LAYERS if n in names]
        managed = (["fx_back"] if "fx_back" in fxs else []) + order + (["fx"] if "fx" in fxs else [])
        reorder = asm.reorder_ops(names, managed)
        sim = names[:]
        for o in reorder:
            sim.insert(o["args"]["to"], sim.pop(o["args"]["layer"]))
        index = {n: i for i, n in enumerate(sim)}
        tags = doc.get("tags", [])
        start = asm.first_frame(tags, name, len(doc["frames"]))
        ops = asm.assembly_ops(self._path(direction), frame_pngs, index, tags, name, spec.get("fps", 10), len(doc["frames"]))
        own = next((t for t in tags if t["name"] == name), None)
        fx_back, fx_dropped = [], {}
        if own and fxs:                                            # what was drawn on the fx layers survives
            for n in fxs:
                kdir = self.ch.render_dir / "fx" / direction / name
                for old in kdir.glob(f"{n}_*.png"):
                    old.unlink()
                self._run(fxl.export_ops(self._path(direction), names.index(n), range(own["from"], own["to"] + 1), kdir, n))
                keep, dropped = fxl.kept(kdir, n, len(frame_pngs))
                fx_back += fxl.reimport_ops(index[n], keep, start)
                if dropped:
                    fx_dropped[n] = dropped
        self._run(ops[:1] + reorder + ops[1:-1] + fx_back + ops[-1:])
        self._docs.pop(direction, None)
        self.approvals.unapprove("assembly", f"{direction}/{name}")      # new frames need a new look
        (self.ch.render_dir / "frames" / f"{direction}_{name}_placements.json").write_text(json.dumps(placements, indent=0))
        tag_index = len(tags) - (1 if any(t["name"] == name for t in tags) else 0)    # the re-added tag is last
        hide = [{"do": "pas.layer.properties", "args": {"layer": index[n], "visible": v}} for n in fxs for v in (False,)]
        show = [{"do": "pas.layer.properties", "args": {"layer": index[n], "visible": True}} for n in fxs]
        res = self.bridge.ops([{"open": self._path(direction)}] + hide +          # effects are not the body's holes
                              [{"query": "pas.check.tears", "args": {"tag": tag_index, "pocketPixels": True}}] + show
                              + ([{"save": True}] if fxs else []))
        rows = (res["ops"][1 + len(hide)].get("data") or {}).get("frames", [])
        failures = self._frame_checks(direction, name, start, order, sim, frame_pngs, placements, rows, e["parts"])
        self._check_quests(direction, name, start, failures)
        self._auto_assembly(direction, name, failures)
        return {"frames": len(frame_pngs), "tag": name, "first": start, "failures": failures, "fx_dropped": fx_dropped,
                "checks": [{"frame": r.get("frame"), "pinholes": r.get("pinholes", 0), "islands": r.get("islands", 0),
                            "other": sum(f["frame"] == r.get("frame", 0) - start and f["check"] not in ("pinholes", "strays")
                                         for f in failures)} for r in rows]}

    def _frame_checks(self, direction, name, start, order, layer_names, frame_pngs, placements, rows, parts):
        """Every frame check of one assembled animation, as failures {check, frame (0-based), rect, text}."""
        hinge_pairs = {(q, p) for p, q in self.body.part_parent.items() if q}
        art = self.skel.data["views"][direction]
        imgs = [{p: np.asarray(Image.open(fp).convert("RGBA")) for p, fp in f.items()} for f in frame_pngs]
        masks = [{p: im[..., 3] > 0 for p, im in f.items()} for f in imgs]
        comps = []
        for f in imgs:
            c = np.zeros_like(next(iter(f.values())))
            for p in order:
                if p in f:
                    m = f[p][..., 3] > 0; c[m] = f[p][m]
            comps.append(c)
        pdir = self.ch.render_dir / "parts"
        palette = set()
        for p in parts:
            for src in (pdir / "filled" / f"{direction}_{p}.png", pdir / f"{direction}_{p}.png"):
                if src.exists():
                    im = np.asarray(Image.open(src).convert("RGBA")); palette |= {tuple(int(v) for v in c[:3]) for c in im[im[..., 3] > 0]}
        fills = {}
        for p in parts:
            o, f = pdir / f"{direction}_{p}.png", pdir / "filled" / f"{direction}_{p}.png"
            if o.exists() and f.exists():
                fills[p] = (np.asarray(Image.open(f))[..., 3] > 0) & ~(np.asarray(Image.open(o))[..., 3] > 0)
        design = {p: np.asarray(Image.open(pdir / f"{direction}_{p}.png"))[..., 3] > 0 for p in parts
                  if (pdir / f"{direction}_{p}.png").exists()}
        fill_frames, covered, outlines = [], [], []
        for i, pl in enumerate(placements):
            fm, cov = {}, {}
            sil = np.zeros(next(iter(design.values())).shape, bool) if design else None
            for p, m in design.items():
                if p in pl and pl[p].get("state"):
                    sil |= masks[i][p]                    # a drawn state is its own outline
                elif p in pl:
                    sil |= ck.shift_mask(ck.turn_mask(m, pl[p]["angle"], art[self.body.rig[p][0]]), pl[p]["dx"], pl[p]["dy"])
            outlines.append(sil)
            for k, p in enumerate(order):
                if p in fills and p in pl and fills[p].any() and not pl[p].get("state"):
                    piv = art[self.body.rig[p][0]]
                    fm[p] = ck.shift_mask(ck.turn_mask(fills[p], pl[p]["angle"], piv), pl[p]["dx"], pl[p]["dy"])
                    above = np.zeros(fills[p].shape, bool)
                    for q in order[k + 1:]:
                        if q in masks[i]:
                            above |= masks[i][q]
                    cov[p] = above
            fill_frames.append(fm); covered.append(cov)
        yaw = sk.YAW[direction]
        depths = []
        for f3 in self._posed3d(name):
            d = {}
            for p in parts:
                _, (ja, jb) = self.body.rig[p]
                if ja in f3 and jb in f3:
                    d[p] = asm.depth(np.add(f3[ja], f3[jb]) / 2, yaw)
            depths.append(d)
        rect = lambda b: [b[0], b[1], b[2] - b[0], b[3] - b[1]]
        out = []
        owned = ck.hole_owners(design) if design else []          # gaps the art itself has (background through them)
        pivots = {p: art[self.body.rig[p][0]] for p in design}
        for r in rows:
            i = r.get("frame", start) - start
            pockets = r.get("pockets", [])
            if owned and 0 <= i < len(placements):
                drawn = {p: v for p, v in placements[i].items() if not v.get("state")}
                pockets = ck.real_pockets(pockets, ck.holes_in_frame([o for o in owned if o[0] in drawn], drawn, pivots))
            for pocket in pockets:
                out.append({"check": "pinholes", "frame": i, "rect": [pocket[0] - 1, pocket[1] - 1, 3, 3],
                            "text": f"a hole of {pocket[2]} px in frame {i + start}"})
            if r.get("islands") and not any(v.get("loose") for v in (placements[i] if 0 <= i < len(placements) else {}).values()):
                out.append({"check": "strays", "frame": i, "rect": None, "text": f"{r['islands']} stray island(s) in frame {i + start}"})
        rows0 = [{**r, "frame": r.get("frame", start) - start} for r in rows]
        names = {k: n for k, n in enumerate(layer_names)}
        loose = [{p for p, v in pl.items() if v.get("loose")} for pl in placements]
        for i, x, y, pa, pb in ck.cracks(rows0, names, hinge_pairs):
            if 0 <= i < len(loose) and ({pa, pb} & loose[i]):
                continue                                  # a part that came loose is meant to leave its joint
            out.append({"check": "cracks", "frame": i, "rect": [x - 1, y - 1, 3, 3], "text": f"the joint between {pa} and {pb} opens in frame {i + start}"})
        for i, p in ck.jitter(placements, self.body.part_parent):
            if any(loose[k] for k in range(max(0, i - 2), i + 1)):
                continue                                  # a loose part's steps are the keyframes' own
            out.append({"check": "jitter", "frame": i, "rect": None, "text": f"{p} steps back and forth around frame {i + start} with no motion to show for it"})
        for i, n, b in ck.off_palette(comps, palette):
            out.append({"check": "palette", "frame": i, "rect": rect(b), "text": f"{n} pixel(s) in colours the design does not use, frame {i + start}"})
        for i, back, front, b in ck.order_flips(depths, order, masks, ignore=hinge_pairs):
            out.append({"check": "order", "frame": i, "rect": rect(b), "text": f"{back} should be in front of {front} in frame {i + start}"})
        for i, p, n, b in ck.fill_on_show(fill_frames, covered, outlines if design else None):
            out.append({"check": "fill", "frame": i, "rect": rect(b), "text": f"{n} px of {p}'s hidden fill show in frame {i + start}"})
        d = self.ch.render_dir / "checks"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{direction}_{name}.json").write_text(json.dumps({"failures": out}, indent=0))
        return out

    def threads(self, state=None):
        """The quests, a check quest's frame worked out from where its animation's frames are now: a re-assembly
        moves an animation to the end of the document, so the frame stored when the quest was made goes stale."""
        out, tags = [], {}
        for t in self.review.threads(state):
            parts = (t.get("key") or "").split("/")
            if t["comments"] and t["comments"][0]["author"] == "check" and len(parts) == 4 and parts[3].isdigit():
                d, anim = parts[0], parts[1]
                if d not in tags:
                    try:
                        tags[d] = {g["name"]: g["from"] for g in (self._docs.get(d) or self._doc(d)).get("tags", [])}
                    except Exception:
                        tags[d] = {}
                if anim in tags[d]:
                    t = {**t, "frame": tags[d][anim] + int(parts[3])}
            out.append(t)
        return out

    def _check_quests(self, direction, name, start, failures):
        """One quest (author check) per check and frame that fails; a quest whose check passes now closes (accepted)."""
        prefix = f"{direction}/{name}/"
        grouped = {}
        for f in failures:
            k = f"{prefix}{f['check']}/{f['frame']}"
            g = grouped.setdefault(k, {**f, "texts": []})
            g["texts"].append(f["text"])
            if f["rect"] and g["rect"]:
                x0, y0 = min(g["rect"][0], f["rect"][0]), min(g["rect"][1], f["rect"][1])
                x1 = max(g["rect"][0] + g["rect"][2], f["rect"][0] + f["rect"][2])
                y1 = max(g["rect"][1] + g["rect"][3], f["rect"][1] + f["rect"][3])
                g["rect"] = [x0, y0, x1 - x0, y1 - y0]
        existing = {t["key"]: t for t in self.review.by_key(prefix)}
        marks = [{"open": self._path(direction)}]
        for k, g in grouped.items():
            text = "; ".join(g["texts"][:4]) + (f" (+{len(g['texts']) - 4} more)" if len(g["texts"]) > 4 else "")
            t = existing.get(k)
            if t is None:
                rect = g["rect"] or [0, 0, 1, 1]
                t = self.review.new_thread(direction, start + g["frame"], rect, text, "check", key=k)
                marks.append({"do": "pas.marks.box", "args": {"frame": start + g["frame"], "name": t["name"], "kind": "Custom",
                                                              "x": rect[0], "y": rect[1], "width": max(1, rect[2]), "height": max(1, rect[3])}})
            elif t["state"] in ("fixed", "accepted"):
                self.review.reply(t["name"], "fails again: " + text, "check")
                self.review.set_state(t["name"], "reopened", "check")
            elif t["comments"][-1]["text"] not in (text, "still failing: " + text):
                self.review.reply(t["name"], "still failing: " + text, "check")   # the finding changed: say what it is now
        for k, t in existing.items():
            if k not in grouped and t["state"] in ("open", "reopened"):
                self.review.reply(t["name"], "passes now", "check")
                self.review.set_state(t["name"], "accepted", "check")        # a passing check closes itself
        if len(marks) > 1:
            self._queue(marks + [{"save": True}])

    # --- review: approvals and progress
    def approve(self, stage, item, author, evidence=None, approved=True):
        """skeleton: item = direction; segment: direction; cels: direction (every cel) or dir/part/angle;
        assembly: dir/animation. A judge's approval needs an evidence crop (checked by the approval store)."""
        if stage not in br.REVIEW_STAGES:
            raise ValueError(f"stage must be one of {br.REVIEW_STAGES}, not {stage!r}")
        b = self.brief()
        d, *rest = item.split("/")
        known = d in b["directions"] and (
            (stage == "assembly" and len(rest) == 1 and rest[0] in [a["name"] for a in b["animations"]])
            or (stage == "cels" and len(rest) in (0, 2)) or (stage in ("skeleton", "segment") and not rest))
        if not known:                         # a misspelt item would be stored and never counted: say so instead
            raise StudioRefused(f"no such item {item!r} for {stage}: use DIR (skeleton, segment, cels), DIR/PART/ANGLE"
                                f" (cels) or DIR/ANIMATION (assembly); directions {', '.join(b['directions'])},"
                                f" animations {', '.join(a['name'] for a in b['animations'])}")
        if not approved:
            self.approvals.unapprove(stage, item)
            if stage == "skeleton":
                self.skel.unapprove(item)
            return self.progress()
        self.approvals.approve(stage, item, author, evidence)        # validates the evidence rule, keeps who and when
        if stage == "skeleton":
            self.skel.approve(item)
        elif stage == "cels":
            d, *rest = item.split("/")
            if rest:
                if not self.cels.approved(d, rest[0], rest[1]):
                    self.cels.toggle(d, rest[0], rest[1])
            else:
                self.cels.approve_all(d)
        return self.progress()

    def last_checks(self, direction, name):
        p = self.ch.render_dir / "checks" / f"{direction}_{name}.json"
        return json.loads(p.read_text()) if p.exists() else None

    def progress(self):
        if not self.ch.views_dir.exists():                         # an imported character (no views): its stored stage
            return {"stage": self.ch.stage, "stages": {}}
        b = self.brief()
        alldirs, anims, mode = b["directions"], [a["name"] for a in b["animations"]], b["review"]
        dirs = [d for d in alldirs if d not in b.get("mirror", {})]            # mirrored ones only flip their source
        st_ = {}
        st_["skeleton"] = (len(dirs), sum(d in self.skel.data.get("approved", []) for d in dirs))
        pose = br.path_for(b["size"]) == "pose-drawing"           # drawn frame by frame: no split, no cels
        st_["segment"] = (0, 0) if pose else (len(dirs), sum(self.approvals.approved("segment", d) for d in dirs))
        n = k = 0
        for d in ([] if pose else dirs):
            e = self.cels.data.get(d)
            if not e:
                n += 1; continue                                     # not built yet: one item waiting
            keys = self.cels.keys(d)
            n += len(keys)
            k += sum(self.cels.approved(d, p, a) for p, a in keys)
        st_["cels"] = (n, k)
        n = k = 0
        for d in alldirs:
            for a in anims:
                n += 1
                if d in b.get("mirror", {}):
                    k += self.mirror_current(d, a); continue
                ok = self.approvals.approved("assembly", f"{d}/{a}")
                if not ok and mode["assembly"] == "auto":
                    c = self.last_checks(d, a)
                    ok = c is not None and not c.get("failures")
                k += ok
        st_["assembly"] = (n, k)
        stage = next((s for s in br.REVIEW_STAGES if st_[s][1] < st_[s][0]), "polish")
        done = {"skeleton": [d for d in dirs if d in self.skel.data.get("approved", [])],
                "segment": [d for d in dirs if self.approvals.approved("segment", d)],
                "assembly": [f"{d}/{a}" for d in alldirs for a in anims if self.approvals.approved("assembly", f"{d}/{a}")
                             or (d in b.get("mirror", {}) and self.mirror_current(d, a))]}
        return {"stage": stage, "stages": {s: {"items": v[0], "approved": v[1], "mode": mode[s]} for s, v in st_.items()},
                "approved": done}

    # --- review: evidence for approvals
    def _anim_frames(self, direction, name):
        doc = self._doc(direction)
        tag = next((t for t in doc.get("tags", []) if t["name"] == name), None)
        if tag is None:
            raise ValueError(f"{direction} has no animation called {name!r}: assemble it first")
        return list(range(tag["from"], tag["to"] + 1))

    def _render_frames(self, direction, frames, sub):
        out = self.ch.render_dir / sub
        out.mkdir(parents=True, exist_ok=True)
        paths = [out / f"{direction}_{f}.png" for f in frames]
        self._run([{"open": self._path(direction)}] + [{"query": "pas.render.frame", "args": {"frame": f, "out": str(p), "overwrite": True}}
                                                      for f, p in zip(frames, paths)])
        return [Image.open(p).convert("RGBA") for p in paths]

    def evidence(self, direction, name, zoom=6):
        """The animation's worst frame (most check failures; then the biggest jump from the frame before) beside its
        two neighbours, cropped to the figure plus 2 px, at 6x on a neutral grey: the crop a judge's approval needs."""
        frames = self._anim_frames(direction, name)
        n = len(frames)
        fails = [0] * n
        for f in (self.last_checks(direction, name) or {}).get("failures", []):
            if 0 <= f["frame"] < n:
                fails[f["frame"]] += 1
        pp = self.ch.render_dir / "frames" / f"{direction}_{name}_placements.json"
        pl = json.loads(pp.read_text()) if pp.exists() else [{}] * n
        def jump(i):
            a, b = pl[i - 1] if i else pl[-1], pl[i]
            return sum(abs(b[p]["dx"] - a[p]["dx"]) + abs(b[p]["dy"] - a[p]["dy"]) + (b[p]["angle"] != a[p]["angle"])
                       for p in b if p in a)
        worst = max(range(n), key=lambda i: (fails[i], jump(i) if len(pl) == n else 0, -i))
        pick = [(worst - 1) % n, worst, (worst + 1) % n] if n > 2 else list(range(n))
        imgs = self._render_frames(direction, [frames[i] for i in pick], "evidence")
        alpha = np.any([np.asarray(im)[..., 3] > 0 for im in imgs], axis=0)
        ys, xs = np.nonzero(alpha)
        box = (max(0, xs.min() - 2), max(0, ys.min() - 2), min(alpha.shape[1], xs.max() + 3), min(alpha.shape[0], ys.max() + 3))
        w, h = (box[2] - box[0]) * zoom, (box[3] - box[1]) * zoom
        sheet = Image.new("RGBA", (w * len(imgs) + 8 * (len(imgs) - 1), h), (40, 40, 60, 255))
        for k, im in enumerate(imgs):
            tile = Image.new("RGBA", im.size, (186, 190, 204, 255)); tile.alpha_composite(im)
            sheet.paste(tile.crop(box).resize((w, h), Image.NEAREST), (k * (w + 8), 0))
        out = self.ch.render_dir / "evidence" / f"{direction}_{name}.png"
        sheet.save(out)
        return {"path": str(out), "frame": frames[worst], "failures": fails[worst], "shown": [frames[i] for i in pick]}

    def gif(self, direction, name, zoom=4):
        frames = self._anim_frames(direction, name)
        imgs = self._render_frames(direction, frames, "gif")
        alpha = np.any([np.asarray(im)[..., 3] > 0 for im in imgs], axis=0)
        ys, xs = np.nonzero(alpha)
        box = (max(0, xs.min() - 4), max(0, ys.min() - 4), min(alpha.shape[1], xs.max() + 5), min(alpha.shape[0], ys.max() + 5))
        tiles = []
        for im in imgs:
            tile = Image.new("RGBA", im.size, (186, 190, 204, 255)); tile.alpha_composite(im)
            c = tile.crop(box)
            tiles.append(c.resize((c.width * zoom, c.height * zoom), Image.NEAREST).convert("RGB"))
        spec = self.motion(name) or {}
        out = self.ch.render_dir / "gif" / f"{direction}_{name}.gif"
        tiles[0].save(out, save_all=True, append_images=tiles[1:], duration=int(1000 / spec.get("fps", 10)), loop=0)
        return {"path": str(out), "frames": len(frames)}

    # --- mirrored directions
    def _mirror_store(self):
        p = self.ch.folder / "mirror.json"
        return json.loads(p.read_text()) if p.exists() else {}

    def mirror_current(self, target, name):
        """A mirrored animation counts once it was flipped from its source's current approval."""
        src = self.brief().get("mirror", {}).get(target)
        rec = self.approvals.record("assembly", f"{src}/{name}") if src else None
        return bool(rec) and self._mirror_store().get(f"{target}/{name}") == rec["time"]

    def mirror(self, target, name):
        """A mirrored direction: the source's approved frames of an animation, flipped, on <target>.pas's art layer."""
        src = self.brief().get("mirror", {}).get(target)
        if src is None:
            raise StudioRefused(f"{target} is not a mirrored direction (the brief's mirror: {self.brief().get('mirror', {})})")
        spec = self.motion(name)
        if spec is None:
            raise StudioRefused(f"no animation {name!r}; the brief has: {', '.join(a['name'] for a in self.brief()['animations'])}")
        name = spec["name"]
        rec = self.approvals.record("assembly", f"{src}/{name}")
        if not rec:
            raise StudioRefused(f"{src}/{name} is not approved yet: a mirror flips approved frames only")
        self.flush()
        imgs = self._render_frames(src, self._anim_frames(src, name), "mirror_src")
        mdir = self.ch.render_dir / "mirror" / target / name
        mdir.mkdir(parents=True, exist_ok=True)
        frame_pngs = []
        for k, im in enumerate(imgs):
            p = mdir / f"m_{k}.png"
            ImageOps.mirror(im).save(p)
            frame_pngs.append({"art": str(p)})
        path = self._path(target)
        doc = self._doc(target)
        names = [l["name"] for l in doc["layers"]]
        if "art" not in names:
            self._run([{"open": path}, {"do": "pas.layer.add", "args": {"name": "art", "index": len(names)}}, {"save": True}])
            names.append("art")
        self._run(asm.assembly_ops(path, frame_pngs, {"art": names.index("art")}, doc.get("tags", []), name,
                                   spec.get("fps", 8), len(doc["frames"])))
        self._docs.pop(target, None)
        store = self._mirror_store()
        store[f"{target}/{name}"] = rec["time"]
        tmp = self.ch.folder / "mirror.tmp"
        tmp.write_text(json.dumps(store, indent=1)); os.replace(tmp, self.ch.folder / "mirror.json")
        return {"frames": len(imgs), "source": src, "tag": name}

    def gate(self):
        from studio import gate as gt
        return gt.open_items(self)
