# NOEMA — procedural anime character in Blender (bpy)

> **A note on the character.** The brief asked for a lore-accurate *Nous Girl*. Nous Girl is the
> proprietary mascot of Nous Research, so this project does **not** replicate her design. **Noema**
> (Greek *nóēma*, "a thought") is an **original** character built for the same niche, an
> anime-style mascot for an AI research lab. Every design decision below (silhouette, palette,
> emblem, halo motif, outfit) is original to this project.

Every mesh in the scene is generated from Python: lofted cross-sections, surface-projected
decals and collision-relaxed hair ribbons. Nothing is a raw primitive. The whole scene can be
rebuilt with one command, and an automated geometry audit checks layering and clipping.

![hero](renders/final/hero.png)

| Front | 3/4 | Side | Back |
|---|---|---|---|
| ![](renders/final/front.png) | ![](renders/final/three_quarter.png) | ![](renders/final/side.png) | ![](renders/final/back.png) |

| Face close-up | Upper-body 3/4 |
|---|---|
| ![](renders/final/face.png) | ![](renders/final/upper_34.png) |

---

## Phase 1: Design bible (original character)

### Concept & vibe
A quiet, curious "research-lab familiar": soft, cosy and approachable, with a small amount of
sci-fi signal (a floating "thought ring", glowing headphone rings and a node-graph emblem). Cel-shaded
anime look with clean ink outlines.

### Proportions (metres, Z-up, character faces −Y, her left = +X)
| Landmark | Value |
|---|---|
| Total height (crown) | 1.607 m (1.678 with ahoge) |
| Head height (crown → chin) | 0.245 m → **≈ 6.6 heads tall** (stylised anime) |
| Eye line | z = 1.462 (head mid-line, anime placement) |
| Chin | z = 1.362, small V-taper |
| Shoulder joint | x = ±0.160, z = 1.282 |
| Waist / hip widest | z = 1.04 (rx 0.106) / z = 0.89 (rx 0.150) |
| Knee / ankle | z = 0.46 / 0.06 |
| Arms | relaxed A-pose, about 20° from vertical, sweater-paw cuffs |

### Face & eyes
* Large, tall eyes (0.046 × 0.043 m) with a flat top lid and an outer lash flick.
* **Iris**: vertical gradient, deep navy-teal at the top → teal → mint at the bottom, with a darker limbal ring.
* Vertical-oval pupil, two specular highlights (large upper-outer, small lower-inner).
* Thin lavender brows, a one-stroke nose, a small soft smile, and blush ovals with three hatch strokes.
* Face shading uses ellipsoid-transferred normals so the cel terminator is one clean shape (standard anime-shading trick).

### Hair
* Silver-lavender, hip-length straight hair. The **"data-dye" tips** fade to teal over the last ~30 % of the long strands.
* Wispy two-layer bangs: the centre strands stop between the eyes, the strands over the eyes stop above the lashes, and the side strands lengthen toward the cheeks.
* Two face-framing side locks per side, resting over the headphones and collar onto the chest.
* An ahoge (antenna strand) and a crown whorl set slightly behind the top of the skull.
* A two-bar hair clip (teal + lavender) on her left bangs.

### Outfit layers (inside → out)
1. Body (skin).
2. Thigh-high socks (black, lavender top band) leaving visible thigh between sock and skirt.
3. Navy **knife-pleated** skirt (28 pleats) with a teal hem stripe.
4. Oversized cream **funnel-neck pullover**: drop shoulders, drape folds, ribbed hem/collar/cuffs, a kangaroo pocket, teal drawstrings with metal aglets, and the chest emblem.
5. Chunky white sneakers: navy outsole, white midsole, navy padded collar, teal laces and a side accent.

### Accessories & motifs
* **Neck headphones**: white cups, navy cushions, emissive teal rings, metal yokes; the band runs behind the neck under the hair.
* **Thought ring (halo)**: a floating pale-gold ring behind the head with 7 nodes, an inner ring and synapse spokes.
* **Emblem, the "neural triad"**: a ring around three linked nodes and a core. This is an original glyph.

### Palette (sRGB)
| Role | Hex | | Role | Hex |
|---|---|---|---|---|
| Skin / shade | `#FCE6DC` / `#EDB4AA` | | Hair / shade | `#D7D2F0` / `#9C93D1` |
| Hair tip | `#5ED6C8` | | Iris top/mid/bottom | `#1C3F5C` / `#1F8F9A` / `#7FF0DC` |
| Pullover / shade | `#F1EBDD` / `#C9BFAE` | | Skirt | `#232846` |
| Accent teal | `#3CCFC0` | | Sock band | `#B6AEE3` |
| Halo | `#FFE3A3` | | Ink outline | `#2A2238` |

---

## Phase 2: Construction

### Scene collections
```
NOEMA/
  Body/          Head, Ears, Neck, Torso, Arms, Palms, Fingers, Thumbs, Legs
  Face/          Sclera, Iris, Pupil, Highlights, Lashes, Creases, Brows, Blush, Nose, Mouth
  Hair/          Hair_Cap + 96 ribbon strands (Bangs A/B, SideLocks, EarCovers, BackInner/Outer, Ahoge), HairClips
  Outfit_Top/    Pullover body, hem rib, collar rib, sleeves, pocket, seams, emblem, eyelets, drawstrings, aglets
  Outfit_Bottom/ Pleated skirt, socks
  Footwear/      Upper, midsole, outsole, collar, laces, accents (L/R)
  Accessories/   Headphones (cups, cushions, glow rings, yokes, band), Halo (ring, nodes, inner ring, spokes)
Lights/          Key, Fill, Rim L (teal), Rim R (lavender), Hair-top
Cameras/         CAM_front, CAM_three_quarter, CAM_side, CAM_back, CAM_face, CAM_upper_34, CAM_hero
Stage/           Stage disc + emissive ring
```

### Techniques
| Technique | Where | Module |
|---|---|---|
| **Parametric loft** along a parallel-transported path, with per-ring superellipse cross-sections and monotone-cubic (PCHIP) profiles | head, torso, limbs, fingers, garments, shoes, headphone band, halo | `noema_lib.loft` |
| **Subdivision Surface** on every loft (render level 2–3) | all organic/garment meshes | `add_subsurf` |
| **Solidify** for cloth thickness (open edges get real thickness) | pullover, ribs, sleeves, pocket, skirt, socks | `build_outfit.solidify` |
| **Surface-projected decals** (ray-cast onto the subdivided surface with layered offsets) | all face features, emblem, pocket, laces, shoe accents | `noema_lib.Projector` |
| **Hair ribbons**: lens-shaped, cupped, tapered cross-sections, oriented to the surface they rest on | 96 strands | `build_hair.ribbon` |
| **Collision relaxation** (per-collider push-out + Laplacian smoothing, then per-vertex push) | hair vs head/collar/pullover/headphones/sleeves | `build_hair.relax / push_out` |
| Knife pleats from a sawtooth radius modulation ramped in below the hip | skirt | `build_skirt` |
| Drape folds / sleeve bunching from harmonic radius modulation | pullover, sleeves | `fold`, `build_sleeves` |
| **Cel shader**: Diffuse → Shader-to-RGB → threshold → lit/shade mix, plus lit-side fresnel rim and toon specular | all materials | `noema_materials.toon` |
| **Inverted-hull ink outlines** (flipped solidify + backface-culled ink material) | every solid object | `add_outline` |

### Lighting & camera
Warm key (upper-left front), cool fill, **teal and lavender rim lights** behind each side, a top
light for the hair, and a dark indigo studio world. EEVEE renders with the *Standard* view
transform so palette values stay exact. The hero camera is a 62 mm low 3/4 shot.

---

## Phase 3: Inspect → critique → rebuild log

Each iteration was rendered from several angles, and the geometry audit (`audit.py`) was run after it.

| # | Finding | Action |
|---|---|---|
| 1 | Iris, pupils, highlights and lashes were invisible: projected decals were offset *into* the head because some ray-cast normals were inward | Rebuilt the projector so it always offsets toward the viewer, and added `fix_normals` to make every loft's winding consistent and outward (outlines depend on this) |
| 2 | Renders were black/flat and slow | Switched to Standard colour management and parameterised the sample count for fast previews |
| 3 | The camera framed the character at only 40 % of the frame | Rebuilt the camera set (72 mm full-body views) |
| 4 | Headphone cups floated at ear height: the rest-placement solver collided against the outline hulls | Made `bvh_of` exclude outline (and optionally solidify) shells; moved the cups outward so the cushions clear the collar |
| 5 | Halo chords formed a heptagram star that read as an occult symbol | Rebuilt it as a "thought ring" (nodes + inner ring + synapse spokes) |
| 6 | The pullover was too boxy (36 cm shoulders) and made the figure top-heavy | Rebuilt the pullover section table (narrower shoulders and body) and lowered the funnel collar so it no longer meets the chin |
| 7 | Sleeves exploded into 10 m spikes (Solidify *even offset* blew up at the cuff gather) | Turned off even offset, turned on quality normals, and added an "exploded geometry" guard to the audit |
| 8 | Leg tops poked out of the hips and skirt waist | Rebuilt the leg root lower and narrower inside the pelvis |
| 9 | Long back hair passed up to 6 cm through the shoulders: a union BVH is ambiguous where sleeve and pullover interpenetrate | Rebuilt collision as per-collider push-out; ribbons now orient to the resting surface, with a per-vertex final push |
| 10 | Hair passed through the headphone band | Tightened the band behind the neck under the hair |
| 11 | The face cel terminator traced jaw and cheek ridges | Transferred ellipsoid custom normals to the head (anime face shading) |
| 12 | Hair hugged the skull and looked thin; ear covers had stray teal tips | Increased the shell offsets for every layer; gave the ear covers the bang material |

### Final audit (`audit_report.json`)
All layering and penetration checks pass with **0 violations**:

* torso/arm/leg skin fully inside the pullover, sleeves and socks
* skirt top inside the pullover; hips and thigh roots inside the skirt
* sock feet inside the shoes; soles touch the ground (min z = 0.01 mm)
* **0** hair–body/garment/headphone penetrations across 96 strands
* **0** headphone–collar/pullover penetrations; halo clears the head; hands clear the skirt
* no runaway geometry; left/right pairs mirror exactly (0 mm; sleeves 1.2 mm from the fold noise)

Two items are deliberate and documented. The drop-shoulder armhole leaves a small amount of
pullover surface inside the upper arm. The skirt and pullover are intentionally asymmetric
(knife pleats all face one way; drape folds are irregular).

---

## Run it
```bash
pip install bpy==5.0.1 scipy            # Blender as a Python module (or use Blender 5.0's bundled python)
python3 build_noema.py --save noema.blend                       # build scene
NOEMA_SAMPLES=16 NOEMA_RES=1080x1350 python3 build_noema.py hero,front,face   # render views
python3 audit.py                                                # geometry audit -> audit_report.json
```
To use the saved scene instead: `bash blend/join_blend.sh` → open `noema.blend` in Blender 5.0 (cameras are `CAM_*`).

## Files
| File | Purpose |
|---|---|
| `build_noema.py` | Master build: collections, materials, all modules, lights, cameras, render/save CLI |
| `noema_lib.py` | Loft, PCHIP/Catmull-Rom curves, transport frames, projector decals, BVH helpers |
| `noema_materials.py` | Palette, cel shader, iris/gradient/stripe/rib shaders, inverted-hull outlines |
| `build_body.py` | Head (anime profile table + ellipsoid face normals), ears, neck, torso, arms, hands, legs, face decals |
| `build_outfit.py` | Pullover, sleeves, pocket/emblem/drawstrings, pleated skirt, socks, sneakers, headphones, halo |
| `build_hair.py` | Scalp cap, bangs, side locks, ear covers, back layers, ahoge, collision relax, hair clip |
| `scene_setup.py` | Lighting rig, world, stage, cameras, render helper |
| `audit.py` | Automated clipping/containment/symmetry/bounds audit |
| `audit_report.json` | Final audit output |
| `blend/noema.blend.part_*` | Saved Blender 5.0 scene, split into <2 MB parts for upload. Rebuild with `bash blend/join_blend.sh` (or just regenerate with `build_noema.py --save`) |
| `renders/final/*.png` | Final renders |
| `renders/iterations/*` | Selected inspection renders from the rebuild loop |
