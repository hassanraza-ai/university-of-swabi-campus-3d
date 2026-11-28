"""Render the campus animation with EEVEE inside the GUI (real GL context).

Slice mode for parallel rendering:
  ANIM_START / ANIM_END  -> scene frame range for this instance
  ANIM_W / ANIM_H        -> resolution
  ANIM_TAA               -> eevee taa_render_samples
Writes .anim_part_done_<start> when its slice finishes. Never saves the .blend.
"""
import bpy, os, time, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "gui_render.log")

def log(msg):
    with open(LOG, "a") as f:
        f.write(msg + "\n")

log("=== gui render start " + time.strftime("%H:%M:%S"))

sys.path.insert(0, HERE)
import animate_campus as A          # applies scene fixes + builds camera keyframes
sc = A.scene
cine = A.cine

START = int(os.environ.get("ANIM_START", "1"))
END = int(os.environ.get("ANIM_END", "1392"))
W = int(os.environ.get("ANIM_W", "960"))
H = int(os.environ.get("ANIM_H", "540"))
TAA = int(os.environ.get("ANIM_TAA", "8"))

sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.eevee.taa_render_samples = TAA
sc.eevee.use_raytracing = False
sc.render.resolution_x = W
sc.render.resolution_y = H
sc.render.image_settings.file_format = 'JPEG'
sc.render.image_settings.quality = 93
sc.render.fps = 24
anim_dir = os.path.join(HERE, "animation")
os.makedirs(anim_dir, exist_ok=True)
sc.render.use_overwrite = False
sc.render.filepath = os.path.join(anim_dir, "frame_")
sc.camera = cine
sc.frame_start = START
sc.frame_end = END

# warm-up probe (compiles EEVEE shaders)
sc.frame_set(START)
t0 = time.time()
bpy.ops.render.render(write_still=True)
log("instance %d-%d warmup: %.2f s" % (START, END, time.time() - t0))

t0 = time.time()
bpy.ops.render.render(animation=True, scene=sc.name)
dt = time.time() - t0
log("instance %d-%d finished %d frames in %.0f s (%.2f s/frame)" % (START, END, END - START + 1, dt, dt / (END - START + 1)))
with open(os.path.join(HERE, ".anim_part_done_%d" % START), "w") as f:
    f.write("done %s\n" % time.strftime("%H:%M:%S"))
bpy.ops.wm.quit_blender()
