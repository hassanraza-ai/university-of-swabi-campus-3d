# University of Swabi · New Campus in Blender

A **procedural architectural visualization** of the University of Swabi's new campus in Khyber Pakhtunkhwa, Pakistan. The saved scene pairs footprint tracing from satellite imagery with OpenStreetMap road geometry.

![Rendered aerial view of the University of Swabi new campus](hero_final.png)

**[Open the Blender project](campus_real.blend)** · **[Read the scene generator](build_campus_real.py)** · **[See the rendering workflow](#rebuild-or-render)**

## Explore the scene

Open [`campus_real.blend`](campus_real.blend) in Blender. The project was built with **Blender 4.3**, and the saved model can be viewed without downloading separate textures.

- **Architecture:** courtyard academic blocks, the examination hall, and the main entrance complex.
- **Landscape:** a central park, connecting paths, road geometry, and trees.
- **Presentation:** aerial and ground-level camera work, with scripts for stills and a walkthrough.

This is an imagery-based reconstruction for visualization, not an official campus survey or navigation map.

## Rebuild or render

Run the commands from the repository root.

```bash
# Open the saved scene
blender campus_real.blend

# Rebuild the scene and request final stills with the top view
blender --background --python-exit-code 1 --python build_campus_real.py -- final top

# Render the walkthrough with EEVEE inside Blender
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
| [`render_finals.py`](render_finals.py) | Re-renders the hero and wide stills from the saved scene. |

## How it was made

The generator works in a local metric frame: `x` is east and `y` is north. Building footprints and site features were traced against georeferenced imagery. OpenStreetMap provides road geometry, and Blender's data API and bmesh generate the scene.

## Credits and license

- Imagery used for tracing: Esri World Imagery.
- Vector data: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL).
- Tools: [Blender](https://www.blender.org/).

Model and scripts: MIT (adjust to your needs). OSM-derived geometry remains under ODbL.
