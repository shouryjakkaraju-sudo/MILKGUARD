# MILKGUARD

**Pocket pH analyzer for dairy adulteration.**

One dip. Eight seconds. Know if the milk is pure.

A compact handheld pH analyzer concept for dairy collection centres, small dairies,
and field testing. It reads milk pH against the normal 6.6–6.8 range and flags
dilution, detergent/soap contamination, and other pH-shifting adulterants before the
milk enters the supply chain.

---

## The product

- **Format:** pH-pen proportions — 39 mm W × 25 mm D × 145 mm H including the probe.
  Small enough to live in a lab coat pocket, substantial enough to feel like an instrument.
- **Body:** soft-touch dairy-cream shell with a squircle cross-section, gentle barrel,
  and a rounded shoulder. Warm off-white signals milk without looking clinical.
- **Interface:** edge-to-edge smoked glass fascia with a deep-black circular display.
  Mint halo for the live reading, `6.72 pH`, `PURE MILK` status, etched wordmark.
- **Palette:** dairy cream + graphite + anodized teal + brushed stainless, with mint
  emissives as the single active accent.
- **Sensor:** stainless pH probe with a glass measurement bulb, protected by a clear
  smoked cap that doubles as a milk-sample tube.
- **Dock:** weighted dark-metal charging puck with a soft mint light ring and USB-C.
  The cap locates into the recess so the unit stands ready on a counter.

## Marketing angles

- **"From cow to counter, verified."** A purity check that fits in a pocket.
- **"No lab. No waiting."** Results in seconds at the point of collection.
- **"Small enough to carry. Serious enough to trust."** Instrument-grade pH sensing
  in a form people actually want to hold.
- **"The colour of milk, engineered."** Cream shell, glass sample cap, and a mint
  readout that turns a chemical test into a designed object.

---

## The cinematic film — `renders/MILKGUARD_cinematic.mp4`

A 12-second, five-shot product film. 288 frames, 24 fps, 2.39:1, H.264.

| Shot | Time | Action |
| --- | --- | --- |
| **01 Boot** | 0.0–2.3 s | Black. The display ignition flickers on inside a close macro, then the camera pulls back as the studio lights rise and the hero silhouette appears. |
| **02 Reveal** | 2.3–5.2 s | Macro on the sensor. The clear sample cap lifts and floats away with a twist; the focus racks down the stainless shaft to the glass pH bulb as it starts to glow. |
| **03 Milk** | 5.2–8.3 s | The set drops away to an endless milk surface in a dark void. A droplet forms at the probe, falls in slow motion, and rings out across the milk in mint light. |
| **04 Orbit** | 8.3–10.7 s | Hard cut to a low hero orbit. Key and rim lights sweep the glass and the cream shell; the dock ring and display breathe mint. |
| **05 Lockup** | 10.7–12.0 s | Slow drift back to the frontal hero, then a clean fade to black. |

Every shot is a real 3D camera move — no post pans. Motion blur is on, the display
boot is animated emissive flicker, and the milk is a lit surface with a procedural
droplet and three fading ripple crests.

### Loop version

The original 8-second seamless turntable loop (192 frames) still lives in
`MILKGUARD.blend`: camera orbit, cap levitation, probe glow, breathing emissives.
Frame 193 duplicates frame 1 so the loop joins perfectly. Re-render it any time with
`build_milkguard.py -- --anim` (this overwrites `renders/milkguard_loop.mp4`).

---

## Files

| File | Purpose |
| --- | --- |
| `MILKGUARD_FILM.blend` | Editable cinematic scene: film set, milk rig, 5 film cameras, markers, animation |
| `MILKGUARD.blend` | Original product scene: device, dock, studio, 5 still cameras, 8 s loop |
| `build_milkguard.py` | Procedural generator for the product and the loop |
| `film.py` | Builds the cinematic film on top of the product scene and renders it |
| `MILKGUARD.glb` | Web/AR-ready mesh (device + dock, materials, no animation) |
| `renders/MILKGUARD_cinematic.mp4` | **The 12-second cinematic film** |
| `renders/cinematic_poster.png` | 1800×760 hero poster frame |
| `renders/01_hero.png` | Hero 3/4 still |
| `renders/02_front.png` | Front beauty shot |
| `renders/03_display.png` | Display / glass macro |
| `renders/04_sensor.png` | pH sensor macro, cap removed |
| `renders/05_three_quarter.png` | Wide alternate angle |

---

## Editing the film

Open `MILKGUARD_FILM.blend`.

- **Timeline markers** `S1_BOOT`, `S2_REVEAL`, `S3_MILK`, `S4_ORBIT`, `S5_LOCK`
  bind the five cameras (`CAM_Cine_Open`, `CAM_Cine_Cap`, `CAM_Cine_Milk`,
  `CAM_Cine_Hero`, `CAM_Cine_End`). Move a marker to retime a cut.
- Each camera is parented to nothing; its move lives in location/rotation keys and
  its focus target is a separate `_Focus` empty.
- The milk set (`CINE_MilkPool`, `CINE_MilkDrop`, `CINE_Ripple1-3`) is scaled to zero
  outside shot 3, so it never leaks into other shots. The dock is scaled to zero
  during the milk shot the same way.
- `CINE_TipLight` is the mint practical at the probe; `CINE_BackGlow` paints the
  dark backdrop; `CINE_RimStreak` is the left-back kicker.
- Material animation: display boot flicker on `Emissive / Mint`, `Mint Dim`,
  `UI / Etched Light`, `Mint Ambient`; probe glow on `Emissive / Probe Tip`.
- Exposure fades are keyed on `Scene > Color Management > Exposure`.

Rebuild + re-render:

```bat
"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b -P film.py -- --test
"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b -P film.py -- --render
```

`--test` writes one framing still per shot to `renders/film_test_*.png`.

### Product scene

- Collections: `MILKGUARD / Device`, `MILKGUARD / Dock`, `Studio`, `Cinematic`.
- Parts are prefixed `MG_` (device) and `DK_` (dock).
- Cameras: `CAM_Hero`, `CAM_Front`, `CAM_Detail`, `CAM_Macro`, `CAM_Film`.
- Materials are Principled BSDF. The body uses a subtle noise bump; the UI uses
  emission. Nothing depends on external textures.
- `RIG_KeySweep` / `RIG_RimSweep` drive the moving studio highlights.

## Rebuild the product

```bat
"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b -P build_milkguard.py -- --all
```

Modes: `--preview`, `--stills`, `--anim`, `--all`.

## Technical notes

- Modelled at 1 unit = 1 cm (`unit_settings.scale_length = 0.01`).
- Cycles light power is multiplied by 250 because falloff is evaluated in metres
  while the scene is authored in centimetres.
- Rendered on an RTX 3050 with Cycles/OptiX. OptiX has to be enabled per session;
  the scripts do it explicitly.
- Text objects have ray-visible shadows disabled so engraving reads cleanly on the
  curved shell and glass.
- Film: 900×380, 10 samples + OIDN, adaptive sampling, 8 bounces, no caustics,
  motion blur 0.35 shutter.
