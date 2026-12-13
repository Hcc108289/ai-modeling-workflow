#!/usr/bin/env python3
"""Audit a *local*, one-file static GLB delivery. No external URI, downloads, scripts or dependencies.
Exit 0=in-scope checks passed; 1=invalid for this delivery profile / mismatch; 2=unsupported or usage.
Not a full glTF validator, image decoder, renderer, print or movement test. XYZ = glTF world (Y up), metres.
"""
from __future__ import annotations
import argparse, hashlib, json, math, struct, sys, zlib
from pathlib import Path

class Problem(ValueError): pass
class Outside(ValueError): pass
MiB=1024**2
FILE_LIMIT=128*MiB
JSON_LIMIT=8*MiB
NODE_LIMIT=50_000
POS_BUDGET=2_000_000
INDEX_BUDGET=6_000_000
ALLOWED_EXTENSIONS={
 'KHR_materials_clearcoat','KHR_materials_emissive_strength','KHR_materials_ior',
 'KHR_materials_specular','KHR_materials_transmission','KHR_materials_volume','KHR_materials_unlit',
 'KHR_materials_sheen','KHR_materials_iridescence','KHR_materials_anisotropy','KHR_texture_transform',
 'KHR_lights_punctual',
}
I=(1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.)
def bad_if(cond,reason):
    if cond: raise Problem(reason)
def skip_if(cond,reason):
    if cond: raise Outside(reason)
def num(x): return type(x) in (float,int) and math.isfinite(x)
def nat(x): return type(x) is int and x>=0
def table(d,k):
    a=d.get(k,[])
    bad_if(not isinstance(a,list) or any(not isinstance(x,dict) for x in a),'invalid '+k+' table')
    return a
def at(a,i,label):
    bad_if(not nat(i) or i>=len(a),'invalid '+label+' index')
    return a[i]
def natural(x,label):
    bad_if(not nat(x),'invalid '+label)
    return x
def no_dupes(items):
    d={}
    for k,v in items:
        bad_if(k in d,'repeated JSON key')
        d[k]=v
    return d
def reject_constant(_): raise Problem('non-finite JSON number')
def glb(path):
    p=Path(path)
    with p.open('rb') as f:
        f.seek(0,2); n=f.tell();f.seek(0)
        skip_if(n>FILE_LIMIT,'file exceeds 128 MiB inspection budget')
        bad_if(n<20,'short GLB')
        raw=f.read(n+1)
    bad_if(len(raw)!=n,'file changed while reading')
    magic,version,decl=struct.unpack_from('<4sII',raw)
    bad_if(magic!=b'glTF' or decl!=n,'bad GLB header/length')
    skip_if(version!=2,'only GLB 2 is supported')
    pos=12;chunks=[]
    while pos<n:
        bad_if(pos+8>n,'short chunk header')
        size,typ=struct.unpack_from('<I4s',raw,pos);pos+=8
        bad_if(size%4 or pos+size>n,'unaligned/truncated GLB chunk')
        chunks.append((typ,pos,size));pos+=size
        skip_if(len(chunks)>2,'this profile accepts JSON and a single BIN chunk')
    bad_if(not chunks or chunks[0][0]!=b'JSON','first chunk is not JSON')
    skip_if(chunks[0][2]>JSON_LIMIT,'JSON exceeds 8 MiB inspection budget')
    _,p0,sz=chunks[0];d=json.loads(raw[p0:p0+sz].decode('utf8'),object_pairs_hook=no_dupes,parse_constant=reject_constant)
    bad_if(not isinstance(d,dict) or not isinstance(d.get('asset'),dict),'missing asset header')
    skip_if(d['asset'].get('version')!='2.0' or d['asset'].get('minVersion','2.0')!='2.0','only glTF 2.0 is supported')
    if len(chunks)==2:
        typ,p0,sz=chunks[1]
        skip_if(typ!=b'BIN\0','unsupported non-BIN second chunk')
        buf=memoryview(raw)[p0:p0+sz]
    else: buf=memoryview(b'')
    return d,buf,len(raw),hashlib.sha256(raw).hexdigest()
def mm(a,b): return tuple(sum(a[4*r+k]*b[4*k+c] for k in range(4)) for r in range(4) for c in range(4))
def vector(n,k,default,sz):
    v=n.get(k,default)
    bad_if(not isinstance(v,(tuple,list)) or len(v)!=sz or not all(num(x) for x in v),'invalid node '+k)
    return v
def transform(n):
    if 'matrix' in n:
        bad_if(any(k in n for k in ('translation','rotation','scale')),'node has both TRS and matrix')
        m=vector(n,'matrix',None,16); bad_if(tuple(m[i] for i in (3,7,11,15))!=(0,0,0,1),'node matrix is not affine')
        return tuple(m[4*c+r] for r in range(4) for c in range(4))
    a,b,c=vector(n,'scale',(1.,1.,1.),3);t,u,v=vector(n,'translation',(0.,0.,0.),3)
    x,y,z,w=vector(n,'rotation',(0.,0.,0.,1.),4)
    bad_if(abs(x*x+y*y+z*z+w*w-1)>0.0001,'non-unit node quaternion')
    return ((1-2*(y*y+z*z))*a,2*(x*y-z*w)*b,2*(x*z+y*w)*c,t,
            2*(x*y+z*w)*a,(1-2*(x*x+z*z))*b,2*(y*z-x*w)*c,u,
            2*(x*z-y*w)*a,2*(y*z+x*w)*b,(1-2*(x*x+y*y))*c,v,0.,0.,0.,1.)
def world(m,p):
    x,y,z=p
    q=(m[0]*x+m[1]*y+m[2]*z+m[3],m[4]*x+m[5]*y+m[6]*z+m[7],m[8]*x+m[9]*y+m[10]*z+m[11])
    bad_if(not all(map(math.isfinite,q)),'non-finite world-space position');return q
def image_size(v,mime):
    """Check embedded signatures/framing/dimensions, not decoded pixels. PNG also checks chunk CRCs."""
    if mime=='image/png':
        bad_if(len(v)<57 or bytes(v[:8])!=b'\x89PNG\r\n\x1a\n' or bytes(v[12:16])!=b'IHDR' or struct.unpack_from('>I',v,8)[0]!=13,'invalid embedded PNG header')
        w,h=struct.unpack_from('>II',v,16);i=8;payload=0;closed=False
        while i<len(v):
            bad_if(i+12>len(v),'short PNG chunk')
            n=struct.unpack_from('>I',v,i)[0];end=i+8+n
            bad_if(end+4>len(v),'truncated PNG chunk')
            typ=bytes(v[i+4:i+8]);bad_if(zlib.crc32(v[i+4:end])!=struct.unpack_from('>I',v,end)[0],'bad PNG chunk CRC')
            if typ==b'IDAT':payload+=n
            if typ==b'IEND':
                bad_if(n or end+4!=len(v),'invalid PNG end');closed=True;break
            i=end+4
        bad_if(not closed or not payload,'PNG has no finished image payload')
    elif mime=='image/jpeg':
        bad_if(bytes(v[:2])!=b'\xff\xd8' or bytes(v[-2:])!=b'\xff\xd9','invalid embedded JPEG markers')
        i=2;w=h=0
        while i+3<len(v):
            bad_if(v[i]!=255,'invalid JPEG marker')
            i+=1
            while i<len(v) and v[i]==255:i+=1
            bad_if(i>=len(v),'short JPEG marker')
            k=v[i];i+=1
            if k==0xda: break
            if k in (0x01,0xd8) or 0xd0<=k<=0xd7:continue
            bad_if(i+2>len(v),'short JPEG segment')
            n=struct.unpack_from('>H',v,i)[0];bad_if(n<2 or i+n>len(v),'bad JPEG segment length')
            if k in (0xc0,0xc1,0xc2):
                bad_if(n<8,'invalid JPEG frame');h,w=struct.unpack_from('>HH',v,i+3);break
            i+=n
        skip_if(not w or not h,'JPEG frame not supported by this header check')
    else: raise Outside('embedded image encoding not supported (PNG/JPEG only)')
    bad_if(not w or not h,'empty embedded image')
    skip_if(w*h>16_777_216,'image exceeds the 16-megapixel per-image budget')
    return [w,h]
def forbid_uri(entry,kind):
    if 'uri' not in entry:return
    uri=entry['uri']
    bad_if(not isinstance(uri,str),'invalid '+kind+' URI')
    if uri[:5].lower()=='data:':raise Outside('inline data URI is portable but not supported; use a GLB bufferView')
    raise Problem('external '+kind+' URI: not a one-file portable GLB (not opened)')
def actual_extensions(obj):
    # Look for structural extensions, not arbitrary extras from authors. Never interpret extras.
    if isinstance(obj,list):
        for v in obj: yield from actual_extensions(v)
    elif isinstance(obj,dict):
        for k,v in obj.items():
            if k=='extras':continue
            if k=='extensions':
                bad_if(not isinstance(v,dict),'invalid extensions block')
                yield from v.keys()
            yield from actual_extensions(v)
def audit(path,scene=None,expect_size=None,tolerance=0.001,min_used_images=0):
    p=Path(path);d,buf,file_bytes,digest=glb(p)
    bad_if(expect_size is not None and (len(expect_size)!=3 or not all(num(x) and x>=0 for x in expect_size)),'expected size must be three nonnegative finite metres')
    bad_if(not num(tolerance) or tolerance<0,'invalid absolute tolerance')
    bad_if(not nat(min_used_images),'invalid minimum image count')
    b=table(d,'buffers');imgs=table(d,'images')
    for item in b:forbid_uri(item,'buffer')
    for item in imgs:forbid_uri(item,'image')
    req=d.get('extensionsRequired',[]);ext=d.get('extensionsUsed',[])
    bad_if(not isinstance(req,list) or not isinstance(ext,list) or not all(isinstance(x,str) for x in req+ext),'invalid extension declaration')
    actual=set(actual_extensions(d));skip_if(bool((set(req+ext)|actual)-ALLOWED_EXTENSIONS),'unsupported extension; use a matching validator/viewer')
    bad_if(not set(req)<=set(ext) or not actual<=set(ext),'undeclared extension in asset')
    skip_if(bool(d.get('animations') or d.get('skins')),'animated/skinned geometry is outside this static profile')
    bad_if(len(b)!=1 or not buf,'one internal binary buffer is required for this model')
    declared=natural(b[0].get('byteLength'),'buffer length');bad_if(not declared<=len(buf)<=declared+3,'BIN length mismatch');buf=buf[:declared]
    views=table(d,'bufferViews');ac=table(d,'accessors');vdata=[]
    for v in views:
        bad_if(v.get('buffer')!=0,'view does not reference the internal buffer')
        off=natural(v.get('byteOffset',0),'view offset');ln=natural(v.get('byteLength'),'view length')
        bad_if(not ln or off+ln>len(buf),'invalid bufferView length/range');vdata.append(buf[off:off+ln])
    meta=[]
    skip_if(len(imgs)>1024,'image-count budget exceeded')
    for im in imgs:
        data=at(vdata,im.get('bufferView'),'image bufferView');mime=im.get('mimeType')
        wh=image_size(data,mime);meta.append({'mime':mime,'pixels':wh,'bytes':len(data)})
    skip_if(sum(i['pixels'][0]*i['pixels'][1] for i in meta)>67_108_864,'total image pixel budget exceeded')
    tex=table(d,'textures');mats=table(d,'materials');nodes=table(d,'nodes');meshes=table(d,'meshes');scenes=table(d,'scenes')
    skip_if(len(nodes)>NODE_LIMIT,'node traversal budget exceeded')
    if scene is None:
        if 'scene' in d:scene=d['scene']
        elif len(scenes)==1:scene=0
        else: raise Outside('no default scene; pass --scene INDEX')
    sc=at(scenes,scene,'selected scene');roots=sc.get('nodes',[]);bad_if(not isinstance(roots,list),'invalid scene roots')
    skip_if(len(roots)>NODE_LIMIT,'node traversal budget exceeded')
    lo=[math.inf]*3;hi=[-math.inf]*3;count_verts=count_ix=faces=area_faces=prim=mesh_nodes=0
    used_imgs=set();used_materials=set();used_meshes=set();seen=set()
    def array(ai,role,allow):
        a=at(ac,ai,role+' accessor')
        skip_if('sparse' in a or 'bufferView' not in a,'sparse/implicit accessor requires a different checker')
        comp=a.get('componentType')
        skip_if(comp not in allow,role+' accessor component format outside profile')
        shape,ncomp,fmt=allow[comp];bad_if(a.get('type')!=shape,role+' accessor shape mismatch')
        bad_if(role!='UV' and a.get('normalized',False),'unexpected normalized '+role)
        if role=='UV': bad_if((comp!=5126)!=bool(a.get('normalized',False)),'invalid UV normalization')
        count=natural(a.get('count'),role+' count')
        bad_if(not count,'zero '+role+' count')
        idx=a['bufferView'];v=at(views,idx,role+' bufferView');vbuf=vdata[idx]
        st=struct.Struct('<'+str(ncomp)+fmt)
        stride=natural(v.get('byteStride',st.size),role+' stride');offset=natural(a.get('byteOffset',0),role+' offset')
        bytes_per=st.size//ncomp
        bad_if(stride<st.size or stride%bytes_per or (v.get('byteOffset',0)+offset)%bytes_per or offset+(count-1)*stride+st.size>len(vbuf),role+' bytes exceed/misalign with buffer view')
        return count,st,stride,offset,vbuf
    def bindings(mat):
        core=mat.get('pbrMetallicRoughness',{});bad_if(not isinstance(core,dict),'invalid PBR parameters')
        lists=[core,mat]+list(mat.get('extensions',{}).values())
        for block in lists:
            bad_if(not isinstance(block,dict),'invalid material extension')
            for key,info in block.items():
                if not key.endswith('Texture'):continue
                bad_if(not isinstance(info,dict),'invalid texture binding')
                src=at(tex,info.get('index'),'material texture').get('source')
                at(meta,src,'texture image');uv=info.get('texCoord',0)
                if 'KHR_texture_transform' in info.get('extensions',{}):uv=info['extensions']['KHR_texture_transform'].get('texCoord',uv)
                yield src,natural(uv,'texture coordinate set')
    stack=[(i,I) for i in reversed(roots)]
    while stack:
        ni,parent=stack.pop();n=at(nodes,ni,'node');bad_if(ni in seen,'repeated node or cycle in selected scene');seen.add(ni)
        wm=mm(parent,transform(n));children=n.get('children',[]);bad_if(not isinstance(children,list),'invalid child nodes')
        skip_if(len(stack)+len(children)>NODE_LIMIT,'node traversal budget exceeded')
        stack.extend((ci,wm) for ci in reversed(children))
        if 'mesh' not in n:continue
        skip_if('skin' in n or 'weights' in n,'skinning/morph target outside static profile')
        mi=n['mesh'];mesh=at(meshes,mi,'mesh');mesh_nodes+=1;used_meshes.add(mi)
        primitives=mesh.get('primitives',[]);bad_if(not isinstance(primitives,list) or not primitives,'reachable mesh has no primitives')
        for q in primitives:
            bad_if(not isinstance(q,dict),'invalid primitive')
            skip_if(q.get('mode',4)!=4 or bool(q.get('targets')),'only static TRIANGLES lists are supported')
            attrs=q.get('attributes',{});bad_if(not isinstance(attrs,dict) or 'POSITION' not in attrs,'missing POSITION')
            vc,st,im,off,vbuf=array(attrs['POSITION'],'POSITION',{5126:('VEC3',3,'f')})
            count_verts+=vc;skip_if(count_verts>POS_BUDGET,'world-space vertex decoding budget exceeded')
            pos=[world(wm,st.unpack_from(vbuf,off+k*im)) for k in range(vc)]
            if 'indices' in q:
                nc,ixst,step,offset,iv=array(q['indices'],'index',{5121:('SCALAR',1,'B'),5123:('SCALAR',1,'H'),5125:('SCALAR',1,'I')})
            else:nc=vc
            count_ix+=nc;skip_if(count_ix>INDEX_BUDGET,'index traversal budget exceeded')
            bad_if(nc%3!=0,'triangle index count not divisible by three')
            if 'indices' in q:
                indices=(k[0] for k in ixst.iter_unpack(iv[offset:offset+nc*step])) if step==ixst.size else (ixst.unpack_from(iv,offset+k*step)[0] for k in range(nc))
            else:indices=iter(range(nc))
            positive=set();good=0
            for _ in range(nc//3):
                ia,ib,ic=next(indices),next(indices),next(indices);bad_if(max(ia,ib,ic)>=vc,'triangle index outside POSITION')
                a0,a1,a2=pos[ia];b0,b1,b2=pos[ib];c0,c1,c2=pos[ic];u,v,w=b0-a0,b1-a1,b2-a2;x,y,z=c0-a0,c1-a1,c2-a2
                if (v*z-w*y)!=0 or (w*x-u*z)!=0 or (u*y-v*x)!=0:
                    good+=1;positive.update((ia,ib,ic))
            prim+=1;faces+=nc//3;area_faces+=good
            for k in positive:
                x,y,z=pos[k]
                if x<lo[0]:lo[0]=x
                if x>hi[0]:hi[0]=x
                if y<lo[1]:lo[1]=y
                if y>hi[1]:hi[1]=y
                if z<lo[2]:lo[2]=z
                if z>hi[2]:hi[2]=z
            if 'material' in q:
                mati=q['material'];m=at(mats,mati,'primitive material')
                if good:used_materials.add(mati)
                for img,uv in bindings(m):
                    k='TEXCOORD_'+str(uv);bad_if(k not in attrs,'texture binding has no matching '+k)
                    uvc,*_=array(attrs[k],'UV',{5126:('VEC2',2,'f'),5121:('VEC2',2,'B'),5123:('VEC2',2,'H')})
                    bad_if(uvc!=vc,'texture coordinates and POSITION counts differ')
                    if good:used_imgs.add(img)
    bad_if(not area_faces,'selected scene has no reachable nondegenerate triangle')
    size=[b-a for a,b in zip(lo,hi)];bad_if(not all(map(math.isfinite,size)),'non-finite scene dimensions')
    checks=[]
    if expect_size is not None:
        checks.append({'name':'size_xyz_m','expected':list(expect_size),'absolute_tolerance_m':tolerance,'pass':all(abs(x-y)<=tolerance for x,y in zip(size,expect_size))})
    if min_used_images:
        checks.append({'name':'material_bound_images','minimum':min_used_images,'pass':len(used_imgs)>=min_used_images})
    return {'status':'pass' if all(k['pass'] for k in checks) else 'fail','scope':'static triangle delivery profile; numeric geometry and image packaging, not rendering or certification',
     'file':p.name,'bytes':file_bytes,'sha256':digest,'scene':scene,'sceneCount':len(scenes),'coordinates':'glTF world XYZ metres (Y up); nondegenerate triangle vertices only','nodes_reachable':len(seen),'nodes_file':len(nodes),
     'mesh_instances':mesh_nodes,'distinct_meshes':len(used_meshes),'primitive_instances':prim,'triangles_total':faces,'triangles_nondegenerate':area_faces,
     'min_xyz_m':lo,'max_xyz_m':hi,'size_xyz_m':size,'materials_used':len(used_materials),'images_embedded':len(meta),'images_bound_on_scene':len(used_imgs),
     'bound_image_indices':sorted(used_imgs),'extension_profile':sorted(set(ext)),'checks':checks}
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('model',type=Path);a.add_argument('--scene',type=int,help='zero-based scene index; explicit if several and no default')
    a.add_argument('--expect-size',nargs=3,type=float,metavar=('X','Y','Z'),help='expected glTF world dimensions in metres (Y up)')
    a.add_argument('--tolerance',type=float,default=.001,help='absolute metres for each expected dimension (default .001)')
    a.add_argument('--min-used-images',type=int,default=0,help='minimum distinct embedded images bound to reachable material/UV sets')
    v=a.parse_args()
    if v.tolerance<0 or not math.isfinite(v.tolerance) or v.min_used_images<0 or v.scene is not None and v.scene<0 or v.expect_size and not all(math.isfinite(x) and x>=0 for x in v.expect_size):a.error('invalid dimensions, tolerance, scene or image count')
    try:
        result=audit(v.model,v.scene,v.expect_size,v.tolerance,v.min_used_images)
    except Outside as e:result={'status':'unsupported','reason':str(e)}
    except OSError as e:result={'status':'unavailable','reason':e.strerror or 'file unavailable'}
    except (ValueError,TypeError,AttributeError,KeyError,OverflowError,RecursionError,struct.error) as e:
        result={'status':'fail','reason':str(e)}
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    return 0 if result['status']=='pass' else 1 if result['status']=='fail' else 2
if __name__=='__main__':raise SystemExit(main())
