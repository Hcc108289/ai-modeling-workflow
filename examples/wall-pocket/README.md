# 贴墙收纳盒

打开 [离线对照页面](index.html)。前三个 GLB 是 Blender 脚本生成的真实网格，三张图是 Cycles 的预览；修正版另有可编辑的 `02-fixed-source.blend`。前两张相机、灯和材质都相同，仅移动卡扣和标识件，方便看背面变化。加宽版的材质和机位不同，不用于估算改前改后的差异。

从仓库根目录运行，`generated-demo` 请用新的文件夹名：

```sh
blender --factory-startup --disable-autoexec -b -t 2 --python-exit-code 23 -P examples/wall-pocket/build_demo.py -- generated-demo
python3 -B scripts/audit_static_glb.py generated-demo/01-before.glb --scene 0 --expect-size .24 .18 .087 --tolerance .0005
python3 -B scripts/audit_static_glb.py generated-demo/02-fixed.glb --scene 0 --expect-size .24 .18 .087 --tolerance .0005
python3 -B scripts/audit_static_glb.py generated-demo/03-wide.glb --scene 0 --expect-size .336 .18 .087 --tolerance .0005
python3 -B scripts/reopen_render.py generated-demo/02-fixed.glb --scene 0 --out generated-proof
```

第一条审查预期返回 1：改前厚度 105 mm，超过 87 mm。后两条预期返回 0。尺寸按 glTF 的 X／Y（向上）／Z，用米。可在 Blender 中打开 .blend 改板件；GLB 是交付网格，不带制作修改器，也未声明可打印。
