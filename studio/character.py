"""One character: character.json beside its .pas documents inside the PAS-Studio project."""
import json
from pathlib import Path

from studio import bodies


class Character:
    def __init__(self, folder, project):
        self.folder, self.project = Path(folder), Path(project)
        m = json.loads((self.folder / "character.json").read_text())
        self.name = m["name"]
        self.directions = dict(m["directions"])
        self.stage = m.get("stage", "polish")
        self.bones = dict(m.get("bones", {}))       # {child layer name: parent layer name}; else the layer tree
        self.template = m.get("template", "biped")
        self.views_dir = self.folder / "views"
        self.skeleton_path = self.folder / "skeleton.json"
        self.review_path = self.folder / "review.json"
        self.cels_path = self.folder / "cels.json"
        self.render_dir = self.project / "StudioRenders" / self.name
        self.render_dir.mkdir(parents=True, exist_ok=True)

    @property
    def body(self):
        """The character's body with its brief's extras (lids, gears, panels)."""
        p = self.folder / "brief.json"
        extras = json.loads(p.read_text()).get("extras", []) if p.exists() else []
        return bodies.with_extras(bodies.get(self.template), extras)
