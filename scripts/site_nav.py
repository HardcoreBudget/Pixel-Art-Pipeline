"""Write the shared tab bar into every page of the showcase site (docs/).

Each page carries the same <nav class="site-tabs"> block: the site name, the two tools (the Unity plugin and the
character platform), the showcases, and a pinned link to Pixel Art Studio on the Unity Asset Store. Edit PAGES or
STORE here and run `python3 scripts/site_nav.py`; it rewrites the block in place and touches nothing else.
"""
import pathlib
import re

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs"
STORE = "https://assetstore.unity.com/packages/tools/painting/pixel-art-studio-415748"

# (folder under docs/, tab label); "" is the home page
TOOLS = [("pixel-art-studio", "Pixel Art Studio"), ("studio", "Character Platform")]
SHOWCASES = [
    ("paper-dolls", "Paper Dolls"),
    ("pan-demonium", "PAN-DEMONIUM"),
    ("office-chase", "Office Chase"),
    ("ashen-peak", "Ashen Peak"),
    ("drowned-shrine", "Drowned Shrine"),
]


def nav(current):
    up = "" if current == "" else "../"

    def tab(folder, label):
        here = ' aria-current="page"' if folder == current else ""
        href = f"{up}{folder}/index.html" if folder else f"{up}index.html"
        return f'      <li><a href="{href}"{here}>{label}</a></li>'

    home = ' aria-current="page"' if current == "" else ""
    lines = [
        '<nav class="site-tabs" aria-label="Site">',
        '  <div class="site-tabs-in">',
        f'    <a class="site-brand" href="{up}index.html"{home}>Pixel-Art-Pipeline</a>',
        '    <ul class="site-group" aria-label="Tools">',
        '      <li class="site-group-label" aria-hidden="true">Tools</li>',
        *[tab(f, l) for f, l in TOOLS],
        "    </ul>",
        '    <ul class="site-group" aria-label="Showcases">',
        '      <li class="site-group-label" aria-hidden="true">Showcases</li>',
        *[tab(f, l) for f, l in SHOWCASES],
        "    </ul>",
        f'    <a class="site-buy" href="{STORE}">Get Pixel Art Studio <span>on the Asset Store</span></a>',
        "  </div>",
        "</nav>",
    ]
    return "\n".join(lines)


def main():
    block = re.compile(r'<nav class="site-tabs".*?</nav>', re.S)
    for folder in [""] + [f for f, _ in TOOLS + SHOWCASES]:
        page = DOCS / folder / "index.html"
        text = page.read_text(encoding="utf-8")
        new, n = block.subn(lambda _: nav(folder), text, count=1)
        if n != 1:
            raise SystemExit(f"{page}: no site-tabs block")
        page.write_text(new, encoding="utf-8")
        print("nav:", page.relative_to(DOCS.parent))


if __name__ == "__main__":
    main()
