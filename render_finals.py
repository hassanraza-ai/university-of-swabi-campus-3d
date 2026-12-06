"""Render the final stills from the saved Blender scene without rebuilding it."""

from pathlib import Path


JOBS = (("Hero", "hero_final.png"), ("Wide", "wide_final.png"))


def render_finals(bpy, project_dir):
    marker = project_dir / ".render_done2"
    marker.unlink(missing_ok=True)

    cameras = [(bpy.data.objects.get(name), name, filename) for name, filename in JOBS]
    missing = [name for camera, name, _ in cameras
               if camera is None or camera.type != "CAMERA"]
    if missing:
        raise RuntimeError(f"Missing required render camera(s): {', '.join(missing)}")

    output = project_dir / "previews"
    output.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 110
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = -0.05

    for camera, _, filename in cameras:
        scene.camera = camera
        scene.render.filepath = str(output / filename)
        bpy.ops.render.render(write_still=True)
        print(f"WROTE {filename}")

    marker.write_text("finals done\n", encoding="utf-8")
    print("ALL DONE")


if __name__ == "__main__":
    import bpy

    render_finals(bpy, Path(__file__).resolve().parent)
