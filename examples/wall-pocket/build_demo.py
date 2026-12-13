"""Build an original wall pocket; Blender 4.3, no external assets."""
import math, sys
from pathlib import Path
import bpy
from mathutils import Vector

out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
out.mkdir(parents=True,exist_ok=True)
variants={
    "01-before": (1.0,True, (.40,.43,.48,1), (.48,.33,.12,1)),
    "02-fixed": (1.0,False, (.40,.43,.48,1), (.48,.33,.12,1)),
    "03-wide": (1.4,False, (.018,.24,.27,1), (.83,.53,.18,1)),
}
for name, (s, bad, shell, trim) in variants.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    def material(name, color, metallic, rough):
        m=bpy.data.materials.new(name); m.use_nodes=True; m.diffuse_color=color
        b=m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value=color
        b.inputs["Metallic"].default_value=metallic
        b.inputs["Roughness"].default_value=rough
        return m
    body=material("Powder-coated shell", shell,.26,.34)
    accent=material("Anodized fasteners",trim,.51,.30)
    def block(name, xyz, dims, width=.003, mat=body):
        bpy.ops.mesh.primitive_cube_add(size=1,location=xyz)
        o=bpy.context.object;o.name=name;o.dimensions=dims
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        bevel=o.modifiers.new("Rounded manufactured edge","BEVEL");bevel.width=width;bevel.segments=3
        o.modifiers.new("Weighted face normals","WEIGHTED_NORMAL")
        o.data.materials.append(mat)
        return o
    block("Back plate", (0,.004,.09),(.24*s,.008,.18))
    block("Pocket bed", (0,.043,.025),(.24*s,.082,.012))
    block("Pocket front",(0,.081,.059),(.24*s,.008,.072))
    for m in [-1,1]:
        block("Pocket side",(m*(.12*s-.004),.046,.060),(.008,.073,.074))
        # Back of mounting flange is at Y=0. The before copy protrudes 18 mm.
        block("Mounting latch",(m*.075*s,-.010 if bad else .015,.142),(.039,.016,.025),.002,accent)
        block("Latch mark",(m*.075*s,-.017 if bad else .022,.142),(.017,.002,.010),.0007,accent)
    for m in [-1,0,1]:
        block("Face rib",(m*.051*s,.086,.066),(.016,.002,.040),.0009,accent)

    bpy.ops.export_scene.gltf(filepath=str(out/(name+".glb")),export_format="GLB",export_apply=True)
    if name=="02-fixed":
        bpy.ops.wm.save_as_mainfile(filepath=str(out/"02-fixed-source.blend"),compress=True)
    def area(name, loc, target, watts, size):
        d=bpy.data.lights.new(name,"AREA"); o=bpy.data.objects.new(name,d)
        sc.collection.objects.link(o); o.location=loc
        o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
        d.energy=watts;d.shape="DISK";d.size=size
    area("Key",(.14,-.36,.46),(0,0,.09),19,.37)
    area("Fill",(-.33,.28,.35),(0,0,.09),14,.29)
    sc.world=bpy.data.worlds.new("Studio");sc.world.use_nodes=True
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.3
    c=bpy.data.cameras.new("Review"); cam=bpy.data.objects.new("Review",c);sc.collection.objects.link(cam);sc.camera=cam
    c.type="ORTHO";c.ortho_scale=.35 if s==1 else .44
    cam.location=(.47,-.69,.33) if name!="03-wide" else (.40,.73,.37)
    cam.rotation_euler=(Vector((0,.025,.09))-cam.location).to_track_quat("-Z","Y").to_euler()
    sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=32;sc.cycles.use_denoising=False
    sc.render.resolution_x=480;sc.render.resolution_y=410;sc.render.resolution_percentage=100
    sc.render.film_transparent=True;sc.render.image_settings.color_mode="RGBA"
    sc.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
