# Pixel-Art-Pipeline

**[Get Pixel Art Studio on the Unity Asset Store][asset-store]** &middot; **[Showcase site][site]** &middot;
**[Trailer on YouTube](https://youtu.be/aBeEblpDx5o)**

This repository has two parts:

| | What it is | Price |
|---|---|---|
| **[Pixel Art Studio][asset-store]** | The Unity plugin: a pixel-art editor inside the Unity Editor (layers, palettes and ramps, animation, tiles, rigs, paper dolls, HD-2D, and a scripting surface agents drive). Every showcase below was drawn in it. | Paid, on the Unity Asset Store |
| **The pipeline** (this repository) | Character and prop **designs** from a text prompt, made locally with **Krea 2 Turbo** and e-n-v-y's **Krea-2-Pixel-Art LoRA** in ComfyUI, and the **[Character Platform](#the-character-platform-studio--implementer--judge-workflow)** that rigs and animates them in 8 directions inside Pixel Art Studio. | Free, MIT |

## Showcases

Games, multi-direction characters, trailers, and animated scenes built with this pipeline and **Pixel Art Studio for Unity**.

<table>
<tr>
<td width="33%" valign="top"><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/pan-demonium/"><img src="docs/pan-demonium/media/01_burners_and_oil.png" alt="PAN-DEMONIUM: HD-2D kitchen-tool boss brawler" width="100%"></a></td>
<td width="33%" valign="top"><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/studio/"><img src="docs/studio/media/S_overheat.gif" alt="Character Platform: Showcase_mech 8-direction clockwork robot" width="100%"></a></td>
<td width="33%" valign="top"><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/pixel-art-studio/"><img src="docs/pixel-art-studio/media/scenes/intro-x2.gif" alt="The Pixel Art Studio trailer's intro" width="100%"></a></td>
</tr>
<tr>
<td valign="top"><b>PAN-DEMONIUM</b><br>An arcade HD-2D kitchen-tool boss brawler for the Official Unity Game Jam 2026 (theme: <i>Lucky Number</i>): 9 playable kitchen-tool bosses, a 5&times;5 bingo card draft, a 9-key microwave perk pad, and destructible kitchen hazards.<br><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/pan-demonium/">Showcase</a> &middot; <a href="https://hardcore-budget.itch.io/pan-demonium">Play on itch.io</a> &middot; <a href="https://youtu.be/i9i3w96CdiM">Teaser</a></td>
<td valign="top"><b>Clockwork robot (Character Platform)</b><br>A 48 px, 8-direction clockwork robot built and reviewed stage by stage through the local <code>studio/</code> platform by two agents (Implementer + Judge): 18-joint 3D skeleton, part segmentation, 567 cels, and 15 animations (120 assemblies).<br><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/studio/">Showcase</a> &middot; <a href="studio/README.md">Platform guide</a> &middot; <a href="examples/showcase_mech">source</a></td>
<td valign="top"><b>Pixel Art Studio trailers (1.x&ndash;3.0)</b><br>130 s across the 1.x retro stages, 2.0 modular rigs, and 3.0 HD-2D village and boss fight, all built as <code>.pas</code> documents through the plugin's verbs.<br><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/pixel-art-studio/">Breakdown</a> &middot; <a href="https://youtu.be/aBeEblpDx5o">Watch 3.0 in 4K</a></td>
</tr>
<tr>
<td colspan="3" valign="top"><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/paper-dolls/"><img src="docs/paper-dolls/media/gallery.gif" alt="Paper Dolls: four characters, each item drawn once over an animated parts mask" width="100%"></a></td>
</tr>
<tr>
<td colspan="3" valign="top"><b>Paper Dolls (Pixel Art Studio 3.1)</b><br>Four paper dolls in four styles and sizes, a 16 px NES knight, a 32 px top-down gunner, a 64 px moth huntress and a 96 px dragon: 123 items, each knight, gunner and dragon item drawn once over an animated parts mask and filled onto every other frame. The page is interactive: pick a character, swap its items and dye them with per-item palette swaps.<br><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/paper-dolls/">Try it</a></td>
</tr>
<tr>
<td width="33%" valign="top"><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/office-chase/"><img src="docs/office-chase/media/overview.png" alt="Office Chase: top-down office breakdown" width="100%"></a></td>
<td width="33%" valign="top"><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/ashen-peak/"><img src="docs/ashen-peak/media/fight_x2.gif" alt="Ashen Peak: the full fight loop" width="100%"></a></td>
<td width="33%" valign="top"><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/drowned-shrine/"><img src="docs/drowned-shrine/media/shrine_x2.gif" alt="The Drowned Shrine: the full battle loop" width="100%"></a></td>
</tr>
<tr>
<td valign="top"><b>Office Chase</b><br>A 66 s, 60 fps top-down corporate pursuit through a cubicle floor with 6 multi-phase destructible props and 4 ambient office loops.<br><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/office-chase/">Page</a></td>
<td valign="top"><b>Ashen Peak</b><br>An arcade fight: two fighters, 28 moves, 137 frames, every frame at 0 pinholes.<br><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/ashen-peak/">Page</a> &middot; <a href="scenes/ashen_peak">source</a></td>
<td valign="top"><b>The Drowned Shrine</b><br>A turn-based battle: tiles, lighting, effects, UI and two fighters, a 336-tick loop.<br><a href="https://hardcorebudget.github.io/Pixel-Art-Pipeline/drowned-shrine/">Page</a> &middot; <a href="scenes/drowned_shrine">source</a></td>
</tr>
</table>

The scene showcases rebuild from [`scenes/`](scenes/README.md) with no GPU, identical frame for frame. There are also
behind-the-scenes videos for [3.0](https://youtu.be/tiVeYGVkB3s), [2.0](https://youtu.be/EIyiS7JrDjE), and
[1.x](https://youtu.be/r_fc4_3jlh4).

## Pixel Art Studio for Unity

The layering, rigging and animation happen in **Pixel Art Studio**, a pixel-art editor inside the Unity Editor:
**[get it on the Unity Asset Store][asset-store]**. Its user manual ships inside the package
(`Assets/PixelArtStudio/Documentation/PixelArtStudio-Manual.pdf`); chapter 25, "Designs from a prompt: the Krea 2
pipeline", walks through this pipeline.

## Install

Linux / macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/HardcoreBudget/Pixel-Art-Pipeline/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/HardcoreBudget/Pixel-Art-Pipeline/main/install.ps1 | iex
```

Or from a clone:

```bash
git clone https://github.com/HardcoreBudget/Pixel-Art-Pipeline.git
cd Pixel-Art-Pipeline
./install.sh            # Windows: .\install.ps1
```

The installer clones ComfyUI and the ComfyUI-GGUF node at the tested commits into `./ComfyUI` (or uses the one in
`$COMFYUI_DIR`, makes a Python venv with PyTorch and the requirements, downloads the six model files
(about 13 GB) and checks each one's SHA-256, asks before installing the three agent skills into
`$SKILLS_DIR` (or `.claude/skills`), and prints the next commands. It is safe to run again.

| Option (`install.sh` / `install.ps1`) | Does |
|---|---|
| `--dry-run` / `-DryRun` | prints every step, changes nothing, downloads nothing |
| `--yes` / `-Yes` | installs the skills without asking |
| `--no-models` / `-NoModels`, `--no-skills` / `-NoSkills` | skips that step |

Through a pipe, pass options as `curl ... | bash -s -- --yes`, or on Windows set `$env:PAS_YES = "1"` (or
`$env:PAS_DRY_RUN = "1"`) before `irm ... | iex`. If a model page asks you to log in or accept its licence, do that on
Hugging Face, set `HF_TOKEN`, and run the installer again. Read each model's licence before you download it (see
[Licences](#licences)).

### Platform support

| Platform | Status |
|---|---|
| Linux | Tested. The pipeline was built and run on Ubuntu Linux; the installer has been checked with `--dry-run`. |
| Windows | Untested (PowerShell scripts `install.ps1` and `scripts/start_comfy.ps1` are provided). |
| macOS | Untested. PyTorch on macOS uses MPS or the CPU. |

## Requirements

What the pipeline was built and tested on:

| | Tested |
|---|---|
| OS | Ubuntu Linux (kernel 6.8), systemd user session (for `start_comfy.sh`'s memory cap) |
| GPU | NVIDIA RTX A2000 Laptop, **4 GB VRAM**; driver 535 (CUDA 12.2) running PyTorch's `cu126` wheels |
| RAM | 32 GB; ComfyUI was run under a 10-16 GB cap |
| Disk | about 13.2 GB for the models, plus ComfyUI and its venv |
| Python | 3.12 for ComfyUI's venv (`krea.py` itself also runs on 3.10 with Pillow, numpy and SciPy) |
| ComfyUI | 0.37.0, commit `79be670` (39 commits after the `v0.37.0` tag; needs Krea 2 support: `CLIPLoader` type `krea2`) |
| Custom nodes | ComfyUI-GGUF, commit `6ea2651` (`UnetLoaderGGUF`). No background-removal node: `scripts/pixel_snap.py` does it. |
| PyTorch | 2.14.0+cu126 |

On that GPU a 1024 px design takes about **7 minutes** (8 steps at about 48 s each; 2.4 GB of the model in VRAM and
5.1 GB offloaded to RAM).

## Setup by hand

If you would rather not use the installer:

1. **ComfyUI** and the GGUF node:
   ```bash
   git clone https://github.com/comfyanonymous/ComfyUI.git ComfyUI && git -C ComfyUI checkout 79be670
   git clone https://github.com/city96/ComfyUI-GGUF.git ComfyUI/custom_nodes/ComfyUI-GGUF \
     && git -C ComfyUI/custom_nodes/ComfyUI-GGUF checkout 6ea2651
   ```
2. **Python venv** (Linux with an NVIDIA GPU shown; elsewhere install PyTorch the way pytorch.org says):
   ```bash
   python3.12 -m venv ComfyUI/venv
   ComfyUI/venv/bin/python -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu126
   ComfyUI/venv/bin/python -m pip install -r ComfyUI/requirements.txt \
     -r ComfyUI/custom_nodes/ComfyUI-GGUF/requirements.txt -r requirements.txt
   ```
3. **Models**, into `ComfyUI/models/<folder>/`:

   | File | Folder | Size (bytes) | Download | SHA-256 |
   |---|---|---|---|---|
   | `krea2_turbo-Q4_K_M.gguf` | `diffusion_models` | 7,486,289,184 | [vantagewithai/Krea-2-Turbo-GGUF](https://huggingface.co/vantagewithai/Krea-2-Turbo-GGUF/resolve/main/krea2_turbo-Q4_K_M.gguf) | `bc12f539…34b40` |
   | `qwen3vl_4b_fp8_scaled.safetensors` | `text_encoders` | 5,242,467,968 | [Comfy-Org/Krea-2, text_encoders/](https://huggingface.co/Comfy-Org/Krea-2/resolve/main/text_encoders/qwen3vl_4b_fp8_scaled.safetensors) | `54bd5144…87094` |
   | `qwen_image_vae.safetensors` | `vae` | 253,806,246 | [Comfy-Org/Qwen-Image_ComfyUI, split_files/vae/](https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors) | `a70580f0…23d1f` |
   | `k2-pixel32.safetensors` | `loras` | 74,406,744 | [e-n-v-y/Krea-2-Pixel-Art](https://huggingface.co/e-n-v-y/Krea-2-Pixel-Art/resolve/main/k2-pixel32.safetensors) | `35a79daf…14af0` |
   | `k2-pixel64.safetensors` | `loras` | 74,406,744 | [e-n-v-y/Krea-2-Pixel-Art](https://huggingface.co/e-n-v-y/Krea-2-Pixel-Art/resolve/main/k2-pixel64.safetensors) | `53f10337…47bf` |
   | `k2-pixel128.safetensors` | `loras` | 74,406,744 | [e-n-v-y/Krea-2-Pixel-Art](https://huggingface.co/e-n-v-y/Krea-2-Pixel-Art/resolve/main/k2-pixel128.safetensors) | `005cfe8e…a08` |

   The full SHA-256 values are in `install.sh`; check with `sha256sum <file>`.

The text encoder and the VAE are the ones Krea 2 itself uses. The pixel LoRAs are DoRA files in PEFT format: ComfyUI
skips their 120 `.magnitude` tensors ("lora key not loaded" in the log) and applies the plain LoRA part, which is how
every design here was made.

## Usage

Start ComfyUI, then generate:

```bash
scripts/start_comfy.sh                         # foreground; Ctrl+C stops it. Log: $COMFYUI_DIR/comfy.log
DETACH=1 MEMMAX=16G scripts/start_comfy.sh     # or as a background systemd user service "comfyui-pixel"
curl -s http://127.0.0.1:8188/system_stats     # ready when this answers

PY=ComfyUI/venv/bin/python                     # any Python with Pillow, numpy and SciPy works
$PY scripts/krea.py "a young farmer with a straw hat, a plaid shirt and a tin watering can" --name farmer --pixel 64
$PY scripts/krea.py "..." --name farmer_b --pixel 64 --seed 4102           # another seed
$PY scripts/krea.py "..." --name farmer_hi --pixel 128                     # hi-bit, 8 px cells
$PY scripts/krea.py --help                                                  # works without ComfyUI
```

On Windows, start ComfyUI with `scripts\start_comfy.ps1`.

Each run writes two files to `out/krea/` (or `--out`):

| File | What it is |
|---|---|
| `<name>_raw.png` | the 1024 px picture with the background removed (hard alpha) |
| `<name>_px.png` | snapped to the LoRA's grid (`--pixel 64`: 1024 / 64 = 16 px cells), cropped, `--colors` colours |

| Option | Default | Meaning |
|---|---|---|
| `--pixel 0\|32\|64\|128` | `64` | which pixel LoRA, and the grid the result is snapped to; `0` = no LoRA, grid detected |
| `--seed N` | `7101` | sampler seed; keep the prompt and change the seed to get variations |
| `--no-style` | off | don't append the built-in style suffix (a cozy-farming-game sprite, facing the camera) |
| `--colors N` | `32` | palette size of `_px.png` |
| `--lora X` | `1.0` | LoRA strength |
| `--size`, `--steps`, `--cfg` | `1024`, `8`, `1.0` | Turbo settings: 8 steps, CFG 1.0, `er_sde` + `simple` |
| `--out DIR` | `out/krea` | output folder |
| `--dump-workflow FILE` | | write the ComfyUI API workflow and exit (see [`workflows/`](workflows/README.md)) |

`--pixel 32` and `--pixel 128` add the LoRA's trigger words `pixel art,`; 64 works best without them. A warning is
printed when a design looks like a failed (noise) generation; rerun with the same seed. With one farmer prompt and
seed 7101, `--pixel 64` gave a 37 x 60 sprite on an exact 16 px grid with every prompt detail kept; `--pixel 32`
23 x 30; `--pixel 128` 87 x 122; `--pixel 0` 72 x 124 with mixed block sizes.

`COMFYUI_URL` points the scripts at another ComfyUI (default `http://127.0.0.1:8188`). `start_comfy.sh` reads
`COMFYUI_DIR`, `COMFYUI_PYTHON`, `COMFY_LOG`, `COMFY_LISTEN`, `COMFY_PORT`, `MEMMAX` and `DETACH` (see its header).

## How the trailer cast was made

The six characters of the Pixel Art Studio trailer (Sir Stacks, Pip, Glob, Brash, Bonk, Mira) are one Krea 2 design
each, made with `scripts/trailer_cast.sh`:

- `krea.py --pixel 64 --no-style --colors 14`, two seeds per character (4101/4102, or 4201/4202 for the two
  redesigns), and one seed picked.
- A character description, then this style text instead of the built-in one:
  > Full body, side view facing right, standing, limbs clearly separated from the body, flat colours, a limited
  > palette, a dark 1-pixel outline, chunky 16-bit game sprite, plain white background.
- The 64-grid LoRA draws one art pixel per 16 x 16 block of the 1024 px picture, so each design is a 64 x 64 grid of
  16 px cells.
- The `_raw.png` file went into the plugin, not `_px.png`: the 14-colour reduction drops small accents (a lime top,
  paint dots, amber eyes). Name accent colours in the prompt, or they get lost.
- Two designs were regenerated after review: a fighter that read too close to a famous game character, and a slime
  that had legs.

`examples/` holds three of the final designs as they stood after the import into the plugin (128 x 96 canvas):
Sir Stacks (`s4102`), Bonk (`s4102`) and Mira (`s4101`).

## Into Pixel Art Studio

Everything after the design happens through the plugin's commands (verbs), by hand in the Studio window or from an
agent. The manual covers each step, and the plugin's `SKILL.md` ("Building a character (start here)") is the agent's
version.

1. **Palette.** Create an Indexed document (the trailer used 128 x 96). `pas.palette.fromImage` with the raw design,
   `cell: 16` and a `count` proposes the palette (darkest first); add the entries, then tag each run of shades as a
   ramp, darkest first, with `pas.palette.ramp`. *Manual: Chapter 8 "Colour and palettes", 8.7 "Palette ramps".*
2. **Import on the grid.** `pas.layer.importPng` with `path` = the `_raw.png`, `cell: 16`, `match: "lab"`, the
   character's `ramps`, and `x`/`y` to stand the feet a few pixels above the canvas bottom (the trailer: `x 32, y 28`).
   Leave `phase` out: the import finds the grid offset. Then render the imported design once as the reference for
   later comparisons. *Manual: Chapter 13 "Importing", 13.3.2 "Image-generator designs: grid and phase".*
3. **Peel into pieces.** `pas.layer.peel` moves each piece (polygon plus colour rows) to its own layer in one call,
   front-most first; `pas.check.tears` with `pieces` finds stray specks; `pas.pixels.shadeFill` and
   `pas.pixels.extend` fill what each piece hides; `pas.layer.settle` proves the stack still equals the design.
   *Manual: Chapter 17 "Build a layered character: Sir Stacks" (17.3 "Peel the design into layers").*
4. **Rig.** Groups are bones; measure the joints on the design; pose with `pas.pose.set` and two-bone
   `pas.pose.reach`. *Manual: Chapter 12 "Rigs and poses".*
5. **Animate.** Each frame is the rest frame duplicated (`pas.frame.duplicate`) with its pieces turned; cloth is bent
   with `pas.transform.bend`; one tag per move (`pas.tag.add`); check every frame with `pas.check.tears`.
   *Manual: Chapter 10 "Animation", Chapter 19 "An animated fighter: Brash and Bonk", Chapter 22 "The agent scripting
   surface", Appendix C "Verb reference".*

## The Character Platform (`studio/`) & Implementer / Judge Workflow

In addition to direct verb scripting, the repository includes the served **Character Platform** ([`studio/`](studio/README.md))
and the **`pixel-studio`** skill ([`skills/pixel-studio/SKILL.md`](skills/pixel-studio/SKILL.md) and
[`skills/pixel-studio/JUDGE.md`](skills/pixel-studio/JUDGE.md)). It connects a local web server and CLI (`python3 -m studio.desk`)
to a Unity project running Pixel Art Studio (`StudioBridge` on `127.0.0.1:8765`), guiding a character from directional views
and a JSON brief through every stage with either a human reviewer on the web page or a second **Judge** agent (`--as judge`).

<table>
<tr>
<td width="25%" valign="top"><img src="docs/studio/media/S_skeleton.png" alt="Stage 3: 18-joint skeleton on S view" width="100%"><br><b>Stage 3: Skeleton</b><br>18 joints placed on the art across <code>S, SE, E, NE, N</code> and solved into a 3D rig (0 flagged joints).</td>
<td width="25%" valign="top"><img src="docs/studio/media/S_segment.png" alt="Stage 4: Segmented parts on S view" width="100%"><br><b>Stage 4: Segment</b><br>Clean part split (<code>head</code>, <code>torso</code>, <code>gear</code>, <code>upper_arm</code>, <code>forearm</code>, <code>thigh</code>, <code>shin</code>).</td>
<td width="25%" valign="top"><img src="docs/studio/media/S_run.gif" alt="Stage 7: Assembled run cycle" width="100%"><br><b>Stage 7: Bone + Spin Motion</b><br>8-frame <code>run</code> with shoulder pitch/roll swing and 4-phase drawn chest gear teeth.</td>
<td width="25%" valign="top"><img src="docs/studio/media/S_breakapart.gif" alt="Stage 7: Breakapart with detached parts and fx bolts" width="100%"><br><b>Stage 7: State Cels + FX</b><br><code>breakapart</code> combining detached <code>move</code> offsets, state cels, and <code>fx</code> bolts.</td>
</tr>
</table>

### 1. Prepare the Unity Studio project and start the server

```bash
# Install StudioBridge into a Unity project that has Pixel Art Studio installed (default: ./PAS-Studio or $PAS_STUDIO_PROJECT)
bash studio/setup_studio.sh ./PAS-Studio

# Create a character from directional views (S.png .. N.png) and a brief (with W, NW, SW mirrored from E, NE, SE)
python3 -m studio.make_character Showcase_mech examples/showcase_mech/views \
    --brief examples/showcase_mech/brief.json --mirror --project ./PAS-Studio

# Start the Unity bridge (if not running) and the local studio server (prints STUDIO_PAGE http://127.0.0.1:8780)
bash studio/start.sh ./PAS-Studio/Assets/Characters/Showcase_mech
```

### 2. Stage-by-stage commands (`python3 -m studio.desk`)

| Stage | Implementer commands | Judge commands (`--as judge`) |
|---|---|---|
| **3. Skeleton** | `python3 -m studio.desk joint DIR JOINT X Y`<br>`python3 -m studio.desk solve` | `python3 -m studio.evidence CHAR_DIR DIR skeleton`<br>`python3 -m studio.desk approve skeleton DIR --evidence PATH --as judge` |
| **4. Segment** | `python3 -m studio.desk split DIR`<br>`python3 -m studio.desk paint DIR PART\|none X,Y ...` | `python3 -m studio.evidence CHAR_DIR DIR segment`<br>`python3 -m studio.desk approve segment DIR --evidence PATH --as judge` |
| **5. Cels** | `python3 -m studio.desk cels DIR`<br>`python3 -m studio.desk celstate DIR PART STATE`<br>`python3 -m studio.desk ops '[...]' DIR_cels/layer:N` | `python3 -m studio.evidence CHAR_DIR DIR cels`<br>`python3 -m studio.desk approve cels DIR --evidence PATH --as judge` |
| **6. Motion** | `python3 -m studio.desk motion '{"name": ...}'` (templates or keyframes with `rots`, `root`, `spin`, `cels`, `move`, `hide`) | Reviewed in motion during Stage 7 (`assembly`) |
| **7. Assembly &amp; FX** | `python3 -m studio.desk assemble DIR ANIM`<br>`python3 -m studio.desk fx DIR ANIM`<br>`python3 -m studio.desk mirror W ANIM` | `python3 -m studio.desk gif DIR ANIM`<br>`python3 -m studio.desk note DIR FRAME X Y W H "..." --as judge`<br>`python3 -m studio.desk approve assembly DIR/ANIM --evidence PATH --as judge` |
| **Finish Gate** | `python3 -m studio.desk progress`<br>`python3 -m studio.desk feedback` | `python3 -m studio.desk gate` (prints `DONE` and exits `0` only when all items are approved and no quest waits) |

See [`studio/README.md`](studio/README.md), [`skills/pixel-studio/SKILL.md`](skills/pixel-studio/SKILL.md), and the
[Character Platform page](https://hardcorebudget.github.io/Pixel-Art-Pipeline/studio/) for the complete 8-direction,
15-animation `Showcase_mech` walkthrough.

## Agent skills

Three agent skills come with the pipeline, in `skills/`:

- **`pixel-studio`** ([`skills/pixel-studio/SKILL.md`](skills/pixel-studio/SKILL.md) and [`JUDGE.md`](skills/pixel-studio/JUDGE.md))
  drives the local **Character Platform** (`studio/`) from a brief and directional views to a 3D-solved skeleton,
  segmented part layers, RotSprite angle cels, custom state cels, keyframe motions, effect layers, and `.pas` assemblies,
  reviewed stage by stage by a person on the web page or by a second judge agent (`--as judge`).
- **`pixel-rig-keyframes`** ([`skills/pixel-rig-keyframes/SKILL.md`](skills/pixel-rig-keyframes/SKILL.md)) turns one
  Krea 2 design into a rig and key poses inside Pixel Art Studio: it decides the rig, peels the design into complete
  layers (drawing in what each part hides), measures the joints and poses the keyframes with the plugin's verbs. It
  includes part lists and peel orders for a knight, a dragon, a fox and a slime.
- **`pixel-scene`** ([`skills/pixel-scene/SKILL.md`](skills/pixel-scene/SKILL.md)) builds a whole animated scene
  (characters with full movesets, tiles, effects, lighting, UI) from Krea 2 designs, with every frame made at pixel
  level and brought into Pixel Art Studio. It holds the workflow, the rules learned from mistakes
  (`references/lessons.md`), a frame review checklist and four small review-sheet scripts. The two scenes in `scenes/`
  are its worked examples.

The installer offers to install them, or copy them yourself into your agent's skills directory (default `.claude/skills/`):

```bash
mkdir -p .claude/skills && cp -R skills/pixel-studio skills/pixel-scene skills/pixel-rig-keyframes .claude/skills/
```

## Limitations

- A seed reproduces a picture only on the same hardware, drivers and ComfyUI version.
- Rebuilding the scenes' `.pas` files or running the `studio/` bridge needs Unity with Pixel Art Studio installed
  (see [`studio/README.md`](studio/README.md) and [`scenes/README.md`](scenes/README.md)).

## Licences

- **Code: MIT** (`LICENSE`, "Copyright (c) 2026 Hazim Emad Ismail (HardcoreBudget)"): the scripts, the installers,
  the workflow file, the `studio/` platform, the three skills, the scene source code in `scenes/`, `unity/`, and the
  site's HTML, CSS and JavaScript.
- **Media: CC BY 4.0** (`LICENSE-MEDIA`): every image, GIF and video on the showcase site in `docs/` (the trailer and
  behind-the-scenes videos included; the YouTube uploads are the same videos), the example designs and briefs in
  `examples/`, and the designs, art and `.pas` files in `scenes/`. Use them for anything, commercially too; credit
  "Pixel Art Studio media by HardcoreBudget (CC BY 4.0)" with a link to this repository.

The site loads its web fonts from Google Fonts (SIL Open Font License; `studio/static/` bundles Silkscreen under the
SIL Open Font License). The behind-the-scenes video shows the Unity Editor, whose name, logo and interface belong to
Unity Technologies.

The software and models below are not included; the installer downloads them. **Read and accept each licence
yourself.** `THIRD_PARTY_NOTICES.md` has the full notices, where each licence was checked, and the Krea 2 terms that
matter.

| Component | Licence |
|---|---|
| ComfyUI | GPL-3.0 |
| ComfyUI-GGUF | Apache-2.0 |
| Krea 2 Turbo, `krea2_turbo-Q4_K_M.gguf` (a third-party quantisation by `vantagewithai`) | [Krea 2 Community License](https://www.krea.ai/krea-2-licensing) |
| Text encoder `qwen3vl_4b_fp8_scaled` (from `Comfy-Org/Krea-2`) | Krea 2 Community License, as that repo declares (the underlying Qwen3-VL-4B-Instruct is Apache-2.0) |
| Qwen-Image VAE `qwen_image_vae` (from `Comfy-Org/Qwen-Image_ComfyUI`) | Apache-2.0 |
| Krea-2-Pixel-Art LoRAs by e-n-v-y | MIT (as its model card declares); trained on Krea 2 Raw |
| PyTorch / torchvision / torchaudio | BSD-style (`torch`'s licence expression is in `THIRD_PARTY_NOTICES.md`) / BSD-3-Clause / BSD-2-Clause |
| Pillow / NumPy / SciPy | MIT-CMU / BSD-3-Clause / BSD-3-Clause |

The Krea 2 Community License in short (read the licence; this is not legal advice): commercial use of the model and
of what you generate is allowed only while you and your affiliates have under US$1,000,000 total annual revenue; you
own the pictures you generate; you must use reasonable content-filter measures (manual human review is one the
licence names; this pipeline has no automatic filter) and follow Krea's
[Acceptable Use Policy](https://www.krea.ai/krea-2-use-policy); Krea can end the licence for any reason with 30 days'
notice.

## Layout

```
install.sh, install.ps1        one-line installers (Linux/macOS, Windows)
requirements.txt               Pillow, numpy, SciPy for scripts/ and studio/
scripts/krea.py                generate a design (Krea 2 Turbo + pixel LoRA) through ComfyUI's HTTP API
scripts/comfy_client.py        the HTTP helper krea.py uses
scripts/pixel_snap.py          background removal and grid snapping
scripts/start_comfy.sh         start ComfyUI (memory-capped, localhost only); start_comfy.ps1 for Windows
scripts/trailer_cast.sh        the trailer cast's prompts and seeds
scripts/site_nav.py            writes the showcase site's shared tab bar (tools, showcases, Asset Store link) into every page
workflows/krea2_pixel_api.json the API workflow krea.py queues
studio/                        the local Character Platform: web server, desk CLI, 3D skeleton solver, cel builder, checks, and StudioBridge
skills/                        the three agent skills (pixel-studio, pixel-scene, pixel-rig-keyframes)
examples/                      three trailer cast designs + examples/showcase_mech (5 directional views and 15-animation brief)
scenes/                        Ashen Peak and The Drowned Shrine: source, designs, .pas files
unity/PasBuilder/              the headless .pas builder the scenes' export scripts drive
docs/                          the showcase site (home; tools: Pixel Art Studio, Character Platform; showcases: Paper Dolls, PAN-DEMONIUM, Office Chase, Ashen Peak, Drowned Shrine)
```

[asset-store]: https://assetstore.unity.com/packages/tools/painting/pixel-art-studio-415748
[site]: https://hardcorebudget.github.io/Pixel-Art-Pipeline/
