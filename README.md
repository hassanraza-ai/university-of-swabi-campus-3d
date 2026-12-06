# University of Swabi · New Campus in Blender

A **procedural architectural visualization** of the University of Swabi's new campus in Khyber Pakhtunkhwa, Pakistan. The saved scene pairs footprint tracing from satellite imagery with OpenStreetMap road geometry.

![Rendered aerial view of the University of Swabi new campus](hero_final.png)

**[View or download the Blender file](campus_real.blend)** · **[Read the scene generator](build_campus_real.py)** · **[See the rendering workflow](#rebuild-or-render)**

## Explore the scene

Open [`campus_real.blend`](campus_real.blend) in Blender. The project was built with **Blender 4.3**, and the saved model can be viewed without downloading separate textures.

- **Architecture:** courtyard academic blocks, the examination hall, and the main entrance complex.
- **Landscape:** a central park, connecting paths, road geometry, and trees.
- **Presentation:** aerial and ground-level camera work, with scripts for stills and a walkthrough.

This is an imagery-based reconstruction for visualization, not an official campus survey or navigation map.

## Rebuild or render

The [published aerial still](hero_final.png) and [saved scene](campus_real.blend) are checked into the repository. Rendered walkthrough video and regenerated stills are local outputs, not downloads from this repository.

Run the commands from the repository root with Blender 4.3. FFmpeg is only needed if you want to encode the JPEG frames as a video.

```bash
# Open the saved scene
blender campus_real.blend

# Render fresh hero and wide stills from the saved scene into previews/
blender --background campus_real.blend --python-exit-code 1 --python render_finals.py

# Rebuild the model and render a top preview (overwrites campus_real.blend)
blender --background --python-exit-code 1 --python build_campus_real.py -- final top

# Render the walkthrough as JPEG frames in animation/ (EEVEE)
blender campus_real.blend --python animate_gui.py

# Encode the rendered image sequence into a video
ffmpeg -framerate 24 -i animation/frame_%04d.jpg -c:v libx264 -pix_fmt yuv420p campus_walk_drone.mp4
```

| File | Role |
| --- | --- |
| [`campus_real.blend`](campus_real.blend) | Saved model and ready-to-explore Blender scene. |
| [`build_campus_real.py`](build_campus_real.py) | Procedural scene construction with Blender's Python API. |
| [`animate_campus.py`](animate_campus.py) | Camera rig and keyframes for the aerial and walking shots. |
| [`animate_gui.py`](animate_gui.py) | EEVEE animation render into `animation/`. |
| [`render_finals.py`](render_finals.py) | Writes fresh hero and wide PNGs to `previews/`. The front-page render is a separate checked-in file. |

Before rebuilding, keep a copy of the supplied Blender file if you want to preserve it. For the still-render scripts’ output paths and failure behavior, see [the renderer tests](tests/test_render_finals.py).

## How it was made

The generator works in a local metric frame: `x` is east and `y` is north. Building footprints and site features were traced against georeferenced imagery. OpenStreetMap provides road geometry, and Blender's data API and bmesh generate the scene.

## Credits and license

- Imagery used for tracing: [Esri World Imagery](https://doc.arcgis.com/en/data-appliance/latest/imagery-elevation/world-imagery.htm). See Esri’s [basemap citation guidance](https://support.esri.com/en-us/knowledge-base/what-is-the-correct-way-to-cite-an-arcgis-online-basema-000012040) for third-party imagery credits.
- Vector data: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL).
- Tools: [Blender](https://www.blender.org/).

The project’s model and scripts are identified as MIT-licensed here. OpenStreetMap-derived geometry remains under ODbL. This statement does not relicense source imagery or other third-party material.
