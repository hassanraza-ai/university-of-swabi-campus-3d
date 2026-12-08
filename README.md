# University of Swabi 3D campus model for Blender

Download an editable Blender model of the University of Swabi main campus in Anbar, Khyber Pakhtunkhwa, Pakistan. Explore the main gate, Academic Block II, the multipurpose hall and the campus road loop at ground level or from the air.

**[Explore in 3D](https://hassanraza-ai.github.io/university-of-swabi-campus-3d/)** · [Download the Blender scene (.zip)](https://github.com/hassanraza-ai/university-of-swabi-campus-3d/releases/download/v2.0.0/university-of-swabi-campus-blender.zip) · [Release and checksum](https://github.com/hassanraza-ai/university-of-swabi-campus-3d/releases/tag/v2.0.0)

![Academic Block II with its pointed brick arcades and central entrance, rendered from the Blender scene](docs/images/academic-block-ii.jpg)

## Explore in your browser

Click **Explore in 3D** on the gallery page. Drag to orbit, zoom with the wheel or a pinch, or choose **Walk**. Drag to look around while walking and hold **WASD**, the arrow keys or the on-screen arrows to move. The **Go to** menu jumps to the main gate, Academic Block II or the multipurpose hall.

## Open the model

1. Download and extract the **university-of-swabi-campus-blender.zip** release asset.
2. Start Blender 4.3 or later. Choose **File → Open** and select **University of Swabi.blend** inside the extracted folder.
3. The scene opens facing Academic Block II. Press **Numpad 0** to leave the camera and orbit the model. To render a different view, select a camera in the Outliner, press **Ctrl + Numpad 0**, then **F12**.

Both ground textures are embedded. The ZIP includes opening instructions, source credits and notes on accuracy. The public edition was tested with Blender 4.3.2.

## Model coverage

The exterior model contains five cameras and editable collections for the academic buildings, barrel-roofed multipurpose hall, twin-arched gate, landscaping, roads and site furnishings. Scene distances are in metres. The origin is near 34.0628° N, 72.3926° E.

The principal façades follow university photographs. Building placement uses 2022 aerial imagery, checked against October and November 2026 Sentinel-2 observations. Collection 13 holds approximate additions visible at 10 m resolution. Their heights, uses and finer details remain uncertain. This is an independent architectural reconstruction. [Sources and attribution](CREDITS.md)

## Rebuild the public edition

From the repository root, run the following command with Blender 4.3.2. It writes **University of Swabi.blend** into the repository root and replaces any file there with that name.

```sh
blender --background -t 2 --python-exit-code 1 --python model/build.py
```

The generator uses the prepared ground images and elevation grid in `reference/`. The earlier scene and its animation workflow are documented in the [legacy project guide](LEGACY.md).

To regenerate the browser model after rebuilding the Blender scene, export and compress it with the following commands.

```sh
blender --background "University of Swabi.blend" -t 2 --python-exit-code 1 --python model/export_web.py
npx --yes gltfpack@0.23.0 -i docs/models/campus.raw.glb -o docs/models/campus.glb -cc -vpf -vt 16 -km -mi
```

The export includes the browser's walking boundaries and uses simplified vegetation for real-time rendering.
