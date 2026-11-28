"""Render final hero + wide from saved campus_real.blend (no rebuild)."""
import bpy, sys, os

out = os.path.dirname(os.path.abspath(__file__))
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 110
scene.cycles.use_denoising = False
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.exposure = -0.05

jobs = [('Hero', 'hero_final.png'), ('Wide', 'wide_final.png')]
for cam, fname in jobs:
    c = bpy.data.objects.get(cam)
    if not c:
        print(f"NO CAMERA {cam}")
        continue
    scene.camera = c
    scene.render.filepath = os.path.join(out, 'previews', fname)
    bpy.ops.render.render(write_still=True)
    print(f"WROTE {fname}")

with open(os.path.join(out, '.render_done2'), 'w') as f:
    f.write('finals done\n')
print("ALL DONE")
