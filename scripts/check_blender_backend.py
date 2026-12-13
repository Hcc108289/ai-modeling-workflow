"""Cheap local GPU-free sanity check. No models or images are saved.

blender --factory-startup --disable-autoexec -b -t 1 --python-exit-code 23 -P scripts/check_blender_backend.py
Tests an actual Cycles CPU render instead of trusting that an option exists.
"""
import json
import bpy

bpy.ops.wm.read_factory_settings(use_empty=False)
s=bpy.context.scene
s.render.engine="CYCLES"
s.render.resolution_x=s.render.resolution_y=32
s.render.resolution_percentage=100
s.cycles.device="CPU"
s.cycles.samples=1
s.cycles.max_bounces=2
report={"blender": bpy.app.version_string,"cycles_cpu":"unknown","oidn_cpu":"unknown",
        "method":"stock cube, 32x32, one sample, no output files"}
try:
    s.cycles.denoiser="OPENIMAGEDENOISE"
    s.cycles.use_denoising=True
    assert "FINISHED" in bpy.ops.render.render(write_still=False)
except (TypeError,ValueError,RuntimeError,AssertionError) as error:
    report["oidn_cpu"]="unavailable_or_failing"
    report["oidn_error"]=str(error).strip()
    s.cycles.use_denoising=False
    if "FINISHED" not in bpy.ops.render.render(write_still=False):
        raise RuntimeError("Cycles fallback did not render")
    report["cycles_cpu"]="pass_no_denoiser"
else:
    report["oidn_cpu"]="pass"
    report["cycles_cpu"]="pass"
print("BLENDER_PREFLIGHT",json.dumps(report,sort_keys=True),flush=True)
