#!/usr/bin/env python3
"""Black-box checks for *delivery requirements*, not attacks. Generates a benign swatch in a temporary folder.
python3 -B tests/test_audit_static_glb.py [--audit scripts/audit_static_glb.py] [--out results.json]
"""
import argparse,copy,json,struct,subprocess,sys,tempfile,zlib
from pathlib import Path
def png():
    def chunk(t,x):return struct.pack('>I',len(x))+t+x+struct.pack('>I',zlib.crc32(t+x))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',1,1,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0\xe3\x64\x30'))+chunk(b'IEND',b'')
def pack(doc,binary):
    js=json.dumps(doc,separators=(',',':')).encode();js+=b' '*(-len(js)%4);bb=binary+b'\0'*(-len(binary)%4)
    return struct.pack('<4sIII4s',b'glTF',2,28+len(js)+len(bb),len(js),b'JSON')+js+struct.pack('<I4s',len(bb),b'BIN\0')+bb
def asset():
    # Last vertex is intentionally *unused*, not a reason for a visual 100 m bounding box.
    v=[(0,0,0),(2,0,0),(0,3,0),(100,100,100)];uv=[(0,0),(1,0),(0,1),(1,1)]
    positions=b''.join(struct.pack('<3f',*p) for p in v);uvdata=b''.join(struct.pack('<2f',*p) for p in uv);ix=struct.pack('<3H',0,1,2)+b'\0\0';im=png();binary=positions+uvdata+ix+im
    doc={'asset':{'version':'2.0'},'scene':0,'scenes':[{'name':'Selected','nodes':[0]}],'nodes':[{'name':'Visible swatch','mesh':0}],
     'meshes':[{'primitives':[{'attributes':{'POSITION':0,'TEXCOORD_0':1},'indices':2,'material':0}]}],
     'buffers':[{'byteLength':len(binary)}],'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':48},{'buffer':0,'byteOffset':48,'byteLength':32},
      {'buffer':0,'byteOffset':80,'byteLength':6},{'buffer':0,'byteOffset':88,'byteLength':len(im)}],
     'accessors':[{'bufferView':0,'componentType':5126,'count':4,'type':'VEC3','min':[0,0,0],'max':[100,100,100]},
      {'bufferView':1,'componentType':5126,'count':4,'type':'VEC2'},{'bufferView':2,'componentType':5123,'count':3,'type':'SCALAR'}],
     'materials':[{'doubleSided':True,'pbrMetallicRoughness':{'baseColorTexture':{'index':0}}}],'textures':[{'source':0}],
     'images':[{'bufferView':3,'mimeType':'image/png'}]}
    return doc,binary
def cases():
    size=['--expect-size','2','3','0','--tolerance','0.0001'];withtex=['--min-used-images','1']
    d,b=asset();yield 'valid_indexed_not_storage_bounds',d,b,size+withtex,0
    d,b=asset();d['scenes'][0]['nodes']=[];yield 'scene_empty_mesh_in_file',d,b,[],1
    d,b=asset();b=b[:80]+struct.pack('<3H',0,0,0)+b[86:];yield 'all_triangles_degenerate',d,b,[],1
    d,b=asset();del d['images'][0]['bufferView'];yield 'texture_missing_payload',d,b,withtex,1
    d,b=asset();d['images'][0]={'uri':'textures/swatch.png'};yield 'texture_external_relative',d,b,withtex,1
    d,b=asset();d['nodes'][0]['scale']=[.01]*3;yield 'centimetre_export_against_metre_brief',d,b,size,1
    d,b=asset();d['materials'][0]['pbrMetallicRoughness']={};yield 'embedded_but_unbound_swatch',d,b,withtex,1
    d,b=asset();del d['meshes'][0]['primitives'][0]['attributes']['TEXCOORD_0'];yield 'bound_but_no_uv_set',d,b,withtex,1
    d,b=asset();d['materials'][0]['pbrMetallicRoughness']={};d.pop('textures');d.pop('images');yield 'intentional_solid_color_no_texture_requirement',d,b,size,0
    d,b=asset();d['nodes']=[{'translation':[5,6,7],'children':[1]},{'mesh':0,'matrix':[0,2,0,0,-3,0,0,0,0,0,1,0,10,-2,0,1]}];yield 'parent_and_column_major_rotated_scaled_child',d,b,['--expect-size','9','4','0','--tolerance','0.00001'],0
    d,b=asset();d['nodes'].append({'mesh':0,'scale':[5,4,1]});d['scenes'].append({'name':'B','nodes':[1]});yield 'explicit_alternate_scene',d,b,['--scene','1','--expect-size','10','12','0'],0
    d,b=asset();d['nodes'].append({'mesh':0,'scale':[5,4,1]});d['scenes'].append({'name':'B','nodes':[1]});del d['scene'];yield 'no_default_multiple_scenes',d,b,[],2
    d,b=asset();d['meshes'][0]['primitives'][0]['mode']=1;yield 'non_triangle_profile_not_claimed_failure',d,b,[],2
    d,b=asset();d['scenes'][0]['nodes']=[0,1];d['nodes'].append({'mesh':0,'translation':[5,0,0]});yield 'same_geometry_two_scene_instances',d,b,['--expect-size','7','3','0'],0
    d,b=asset();d['nodes'][0]['rotation']=[0,0,2**-.5,2**-.5];yield 'quaternion_yaw',d,b,['--expect-size','3','2','0','--tolerance','0.00001'],0
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',type=Path,default=Path(__file__).resolve().parents[1]/'scripts'/'audit_static_glb.py')
    p.add_argument('--out',type=Path);p.add_argument('--old',type=Path,help='optional historical metadata-only script for contrast');args=p.parse_args();res=[]
    with tempfile.TemporaryDirectory() as td:
        for id,d,b,opts,rc in cases():
            loc=Path(td)/(id+'.glb');loc.write_bytes(pack(d,b))
            cmd=[sys.executable,'-B',str(args.audit),str(loc),*opts];c=subprocess.run(cmd,capture_output=True,text=True)
            report=json.loads(c.stdout);row={'case':id,'options':opts,'expect_exit':rc,'actual_exit':c.returncode,'status':report['status'],'pass':c.returncode==rc}
            for k in ('reason','size_xyz_m','images_bound_on_scene','checks'): 
                if k in report:row[k]=report[k]
            if args.old:row['old_metadata_exit']=subprocess.run([sys.executable,'-B',str(args.old),str(loc)],capture_output=True).returncode
            res.append(row)
    result={'kind':'black-box CLI contract probes; one synthetic triangle fixture; not new modeling runs','cases':len(res),'matched':sum(r['pass'] for r in res),'rows':res}
    text=json.dumps(result,indent=2,ensure_ascii=False)+'\n';print(text,end='')
    if args.out:args.out.write_text(text)
    return 0 if result['cases']==result['matched'] else 1
if __name__=='__main__':raise SystemExit(main())
