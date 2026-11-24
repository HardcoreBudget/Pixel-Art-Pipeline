"""The fx layer: effects the worker draws frame by frame (a flash, steam, sparks, dust) on a layer of their own,
above the body (fx) or behind it (fx_back). Re-assembling an animation replaces its frames, so what was drawn on
these layers is exported first and imported back into the new frames, by its place within the animation."""
from pathlib import Path

FX_LAYERS = ("fx_back", "fx")


def layer_name(behind):
    return "fx_back" if behind else "fx"


def ensure_ops(asset, layer_names, behind=False):
    """(ops, index): the ops that add the fx layer (none if it is there) and its index once they ran."""
    name = layer_name(behind)
    if name in layer_names:
        return [], list(layer_names).index(name)
    index = 0 if behind else len(layer_names)
    return [{"open": asset}, {"do": "pas.layer.add", "args": {"name": name, "index": index}}, {"save": True}], index


def export_ops(asset, index, frames, out_dir, name):
    """Each frame of the animation on that layer, to <out_dir>/<name>_<offset>.png."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    ops = [{"open": asset}]
    for k, f in enumerate(frames):
        ops.append({"query": "pas.layer.exportPng", "args": {"layer": index, "frame": f,
                                                               "out": str(Path(out_dir) / f"{name}_{k}.png"), "overwrite": True}})
    return ops


def kept(out_dir, name, count):
    """The exported frames that still have a place in an animation of count frames, and the ones dropped."""
    pngs = sorted(Path(out_dir).glob(f"{name}_*.png"), key=lambda p: int(p.stem.rsplit("_", 1)[1]))
    keep = {int(p.stem.rsplit("_", 1)[1]): str(p) for p in pngs if _drawn(p)}   # the plugin refuses an empty import
    return {k: v for k, v in keep.items() if k < count}, sorted(k for k in keep if k >= count)


def _drawn(path):
    try:
        from PIL import Image
        return Image.open(path).convert("RGBA").getchannel("A").getbbox() is not None
    except Exception:
        return True                                  # not an image we can read: let the plugin decide


def reimport_ops(index, pngs_by_offset, start):
    return [{"do": "pas.layer.importPng", "args": {"path": p, "layer": index, "frame": start + k}}
            for k, p in sorted(pngs_by_offset.items())]
