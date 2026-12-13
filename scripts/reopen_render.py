#!/usr/bin/env python3
"""Optional static-GLB proof: fresh factory Blender, self-contained images, and an actual transparent Cycles image.
python3 -B scripts/reopen_render.py my.glb --scene 0 --out NEW_DIR
Requires nearby audit_static_glb.py and Blender with glTF import and Cycles CPU. Reads no external asset URIs.
A temporary scene-only copy is made only when Blender would also import unselected/orphan nodes. No source is modified.
Exit 0=smoke passed; 1=asset/render check failed; 2=unsupported, unavailable, or invocation error.
"""
from __future__ import annotations
import argparse,hashlib,json,math,os,shutil,struct,subprocess,sys,tempfile
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from audit_static_glb import FILE_LIMIT,Outside,Problem,audit,glb

def isolate(src,idx,out):
    d,bin_data,_,_=glb(src);s=d['scenes'][idx];nodes=d['nodes'];ids=set();q=list(s.get('nodes',[]))
    while q:
        n=q.pop()
        if n not in ids:ids.add(n);q.extend(nodes[n].get('children',[]))
    if len(d['scenes'])==1 and len(ids)==len(nodes):return src,False
    order=sorted(ids);ren={v:k for k,v in enumerate(order)}
    d['nodes']=[nodes[i] for i in order]
    for n in d['nodes']:
        if 'children' in n:n['children']=[ren[j] for j in n['children']]
    s['nodes']=[ren[i] for i in s.get('nodes',[])];d['scenes']=[s];d['scene']=0
    js=json.dumps(d,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode();js+=b' '*(-len(js)%4)
    total=28+len(js)+len(bin_data)
    with out.open('wb') as f:
        f.write(struct.pack('<4sIII4s',b'glTF',2,total,len(js),b'JSON'));f.write(js);f.write(struct.pack('<I4s',len(bin_data),b'BIN\0'));f.write(bin_data)
    return out,True

def worker(in_glb,preview,report):
    import bpy
    from mathutils import Vector
    import numpy as np
    # Recheck the immutable temp input. Never run an importer on an unchecked model.
    checked=audit(in_glb);assert checked['status']=='pass' and checked['sceneCount']==1
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;assert len(scene.objects)==0
    if bpy.ops.import_scene.gltf(filepath=str(in_glb))!={'FINISHED'}:raise Problem('GLB import did not finish')
    objs=[o for o in scene.objects if o.type=='MESH']
    if not objs:raise Problem('Blender imported no mesh object')
    ntri=0
    for o in objs:o.data.calc_loop_triangles();ntri+=len(o.data.loop_triangles)
    if ntri!=checked['triangles_total']:raise Problem('imported triangle count differs (review unsupported importer filtering)')
    images=[i for i in bpy.data.images if i.packed_file]
    d,buffer,_,_=glb(in_glb)
    expect_digests=set()
    for idx in checked['bound_image_indices']:
        view=d['bufferViews'][d['images'][idx]['bufferView']];off=view.get('byteOffset',0);ln=view['byteLength']
        expect_digests.add(hashlib.sha256(buffer[off:off+ln]).hexdigest())
    decoded=[];actual_digests=set()
    for i in images:
        w,h=i.size
        if min(w,h)<1 or len(i.pixels)<1 or not math.isfinite(i.pixels[0]):raise Problem('packed image failed to decode')
        decoded.append([w,h]);actual_digests.add(hashlib.sha256(i.packed_file.data).hexdigest())
    if expect_digests-actual_digests:raise Problem('some reachable source image contents are absent after import (review transcoding/packing)')
    # Explicitly use an inspection light and camera. Do not fake the authored environment/lighting.
    for obj in list(scene.objects):
        if obj.type in ('LIGHT','CAMERA'):bpy.data.objects.remove(obj,do_unlink=True)
    a=checked['min_xyz_m'];b=checked['max_xyz_m'];target=Vector(((a[0]+b[0])/2,-(a[2]+b[2])/2,(a[1]+b[1])/2))
    extent=max(sum((j-i)**2 for i,j in zip(a,b))**.5,.0001)
    camdata=bpy.data.cameras.new('Proof camera');co=bpy.data.objects.new('Proof camera',camdata);scene.collection.objects.link(co)
    co.location=target+Vector((1.06,-1.54,.99)).normalized()*extent*2.7
    co.rotation_euler=(target-co.location).to_track_quat('-Z','Y').to_euler();camdata.type='ORTHO';camdata.ortho_scale=extent*1.14
    camdata.clip_start=max(extent*.001,.000001);camdata.clip_end=max(extent*10,1);scene.camera=co
    sun=bpy.data.lights.new('Proof sun','SUN');sun.energy=2.5;sun.angle=.22
    so=bpy.data.objects.new('Proof sun',sun);scene.collection.objects.link(so);so.rotation_euler=Vector((.4,.7,-1.)).to_track_quat('-Z','Y').to_euler()
    scene.world=bpy.data.worlds.new('Proof ambient');scene.world.use_nodes=True;bg=scene.world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.65,.73,.80,1);bg.inputs['Strength'].default_value=.65
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=4;scene.cycles.seed=31;scene.cycles.use_denoising=False;scene.cycles.max_bounces=3
    scene.render.film_transparent=True;scene.render.resolution_x=256;scene.render.resolution_y=256;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.filepath=str(preview)
    if bpy.ops.render.render(write_still=True)!={'FINISHED'} or not preview.is_file():raise Problem('no saved render')
    im=bpy.data.images.load(str(preview));w,h=im.size;a=np.zeros(len(im.pixels),np.float32);im.pixels.foreach_get(a);rgba=a.reshape(h,w,4);fg=rgba[:,:,3]>.30;yy,xx=np.nonzero(fg);npix=len(xx)
    scope={'blender':bpy.app.version_string,'engine':'Cycles CPU (4 samples, neutral inspection camera/light)','mesh_objects_imported':len(objs),
      'triangles_imported':ntri,'packed_image_records_decoded':len(images),'decoded_image_dimensions':decoded,'unique_bound_image_payloads_verified_by_sha256':len(expect_digests),'image_size':[w,h],'alpha_over_30pct_pixels':int(npix),'foreground_fraction':round(npix/(w*h),6),
      'visible_bbox_px_top_left':[int(xx.min()),int(h-1-yy.max()),int(xx.max()+1),int(h-yy.min())] if npix else None,'render_sha256':hashlib.sha256(preview.read_bytes()).hexdigest(),
      'scope':'Confirms visibility only in one neutral inspection view; not aesthetics, semantic correctness, original camera, all angles, mobile playback, navigation or FPS.'}
    scope['status']='pass' if npix>=4 else 'review';report.write_text(json.dumps(scope,indent=2)+'\n')
    # A mostly edge-on/invisible object needs another camera; the geometric file can still be valid.

def run(v):
    source=Path(v.model)
    binary=shutil.which(v.blender)
    if not binary:raise Outside('Blender executable not found')
    target=Path(v.out)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):raise Outside('--out must be absent or an empty directory (will not overwrite)')
    with tempfile.TemporaryDirectory(prefix='glb-proof-') as t:
        t=Path(t);snap=t/'original.glb'
        with source.open('rb') as inp, snap.open('wb') as out:
            import stat
            info=os.fstat(inp.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size>FILE_LIMIT:raise Outside('expected local regular file, at most 128 MiB')
            bounded=inp.read(FILE_LIMIT+1)
            if len(bounded)>FILE_LIMIT:raise Outside('file too large')
            out.write(bounded)
        checked=audit(snap,v.scene)
        asset,changed=isolate(snap,checked['scene'],t/'one-scene.glb')
        preview=t/'preview.png';j=t/'reopen.json'
        cmd=[binary,'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',str(Path(__file__).resolve()),'--','--worker',str(asset),str(preview),str(j)]
        env=os.environ.copy()
        env.update({'BLENDER_USER_SCRIPTS':str(t/'no_user_scripts'),'BLENDER_USER_CONFIG':str(t/'empty_config'),'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1'})
        # Never use model names/metadata as commands. Atomically created temp filenames, explicit argv only.
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=v.timeout,env=env)
        if p.returncode!=0 or not j.exists() or not preview.exists():
            diagnostic='; '.join(x.strip() for x in (p.stdout+'\n'+p.stderr).splitlines() if x.startswith(('RuntimeError:','Problem:','AssertionError','AttributeError:','Error:')))[-360:]
            raise Problem('Blender proof failed, exit '+str(p.returncode)+(('; '+diagnostic) if diagnostic else ''))
        result=json.loads(j.read_text());result.update({'source':source.name,'source_sha256':checked['sha256'],'selected_scene':checked['scene'],'temp_scene_selection_filtered':changed,
          'imported_copy_sha256':hashlib.sha256(asset.read_bytes()).hexdigest(),'actual_blender_exit':p.returncode,'user_source_modified':False})
        target.mkdir(parents=True,exist_ok=True)
        # Do not silently overwrite existing evidence. Output folder is caller-chosen.
        with (target/'preview.png').open('xb') as f:f.write(preview.read_bytes())
        with (target/'reopen.json').open('x',encoding='utf8') as f:json.dump(result,f,indent=2);f.write('\n')
    return result

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('model',type=Path);a.add_argument('--scene',type=int);a.add_argument('--out',type=Path,required=True);a.add_argument('--blender',default='blender');a.add_argument('--timeout',type=int,default=120)
    v=a.parse_args()
    if v.timeout<1 or v.scene is not None and v.scene<0:a.error('timeout must be positive and scene index nonnegative')
    try:r=run(v)
    except (Outside,subprocess.TimeoutExpired,OSError) as e:r={'status':'unavailable','reason':str(e)}
    except (ValueError,TypeError,AttributeError,KeyError,OverflowError,RecursionError,struct.error) as e:r={'status':'fail','reason':str(e)}
    print(json.dumps(r,ensure_ascii=False,indent=2));return 0 if r['status']=='pass' else 2 if r['status']=='unavailable' else 1
if __name__=='__main__':
    if '--' in sys.argv and '--worker' in sys.argv[sys.argv.index('--')+1:]:worker(*map(Path,sys.argv[sys.argv.index('--worker')+1:]))
    else:raise SystemExit(main())
