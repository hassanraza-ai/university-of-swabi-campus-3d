# University of Swabi — New Campus (Blender 3D Model)

An accurate, data-driven 3D model of the **University of Swabi new campus** (Khyber Pakhtunkhwa, Pakistan), built entirely from real-world data: Esri World Imagery satellite tiles and OpenStreetMap vectors.

![University of Swabi new campus — aerial render](hero_final.png)

## Features (all traced from satellite imagery)

- Two courtyard academic blocks with colonnades, window bands and roof parapets
- White examination/assembly hall (~50 x 50 m)
- The curvy loop road around the central park — kidney-shaped lawn, sandy plot, central H-block
- Ring-road roundabout (r 37 m) with radial footpaths, junction roundabout
- Two C-shaped east departmental blocks
- Main avenue with parking rows and cars, plaza markings
- Main gate complex (pylons, arched openings, "UNIVERSITY OF SWABI" sign, central pavilion + dome) on the Swabi–Mardan frontage road
- M1 motorway with grass median and service road (geometry from OSM), interchange ramps
- North boundary wall with back gate, streambed tree rows, ~300 trees, street lights

## Georeferencing

Origin = **34.0628 N, 72.3926 E**. Local metric frame: `x` = metres east, `y` = metres north
(x = (lon − lon0) · 111320 · cos(lat0), y = (lat − lat0) · 110574). The satellite mosaic
used for tracing was aligned to the same origin at 0.4947 m/px, so every footprint matches
the imagery within a few metres.

## Files

| File | Purpose |
|---|---|
| `campus_real.blend` | The model — open directly in Blender 3.x/4.x (no external textures needed) |
| `build_campus_real.py` | Procedural generator — rebuilds the whole scene from code + OSM data |
| `animate_campus.py` | Cinematic camera rig (drone + walk-through shots, 1392 keyframes) |
| `animate_gui.py` | Runs the EEVEE render inside the Blender GUI (GPU-accelerated) |
| `render_finals.py` | Re-renders the hero/wide stills from the saved .blend |

## Usage

```bash
# open the model
blender campus_real.blend

# rebuild the entire scene from the generator (~4 min, Cycles stills at 110 samples)
blender --background --python build_campus_real.py --python-exit-code 1 -- final top

# render the 58 s walk + drone film (EEVEE inside the GUI)
blender campus_real.blend --python animate_gui.py
# frames land in animation/ — encode:
ffmpeg -framerate 24 -i animation/frame_%04d.jpg -c:v libx264 -pix_fmt yuv420p campus_walk_drone.mp4
```

## Credits

- Imagery tracing: Esri World Imagery (ArcGIS World_Imagery tiles)
- Vector data: © [OpenStreetMap](https://www.openstreetmap.org) contributors (ODbL)
- Built with [Blender](https://www.blender.org) 4.3 (pure data-API/bmesh procedural modelling)

## License

Model and scripts: MIT (adjust to your needs). OSM-derived geometry remains under ODbL.
