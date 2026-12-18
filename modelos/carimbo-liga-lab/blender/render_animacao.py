import bpy, math
from mathutils import Vector
sc = bpy.context.scene
O = bpy.data.objects
knob, body, die = O["Pegador"], O["Corpo"], O["Matriz"]
cam = sc.camera
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 20; sc.cycles.use_denoising = False
sc.render.resolution_x = sc.render.resolution_y = 640
tgt = Vector((0, 0, 42)); R = 470; H = 230
def ease(t): return t * t * (3 - 2 * t)
N1, N2, HOLD = 22, 40, 6
frames = []
for i in range(N1 + HOLD + N2):
    if i < N1 + HOLD:
        t = ease(min(i / (N1 - 1), 1.0)); e = 1 - t
        knob.location.z = 60 * e; body.location.z = 0; die.location.z = -45 * e
        ang = math.radians(-120)
    else:
        knob.location.z = body.location.z = die.location.z = 0
        ang = math.radians(-120 + 360 * (i - N1 - HOLD) / N2)
    cam.location = (R * math.cos(ang), R * math.sin(ang), H)
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = "/tmp/claude-0/s/146943470118/scratchpad/anim/f%03d.png" % i
    bpy.ops.render.render(write_still=True)
