# AI 建模工作流

正面看起来没问题的模型，转到背面可能根本装不上墙。这套 Skill 帮你在花时间上材质前，先查最容易藏起来的问题：尺寸、背面、活动件，以及导出以后还能不能打开。

![收纳盒背面卡扣：改前凸出 18 毫米，改后贴背板](examples/wall-pocket/compare.webp)

上面是同机位实渲。示例收纳盒的卡扣原本凸出背板 18 毫米，改完再导出 GLB，厚度从 **105** 降到目标的 **87 毫米**。这些是数字模型的尺寸，不代表实物装配已经验证。

## 先试一遍

- **不装任何东西：** 解压后在浏览器打开 [示例页面](examples/wall-pocket/index.html)，看修正前后以及加宽的青绿版。页面可离线浏览。
- **拿自己的任务试：** 在有 Skills 支持的工具里按该工具说明导入整个 `ai-modeling-workflow/` 目录；没法导入时，可以把 [SKILL.md](SKILL.md) 和需要的配套文档交给普通聊天。单传这一个文件不会带上相对链接里的资料。
- **想自己复现：** 在本目录运行下面三条命令。前两条只用 Python 标准库；第三条要装有 glTF 导入和 Cycles CPU 渲染支持的 Blender。Windows 上可在 Python 已配置时把 `python3` 换成 `py -3`（未做真机验证）。输出目录应不存在或为空。

```sh
python3 -B tests/test_small_tools.py
python3 -B tests/test_audit_static_glb.py
python3 -B scripts/reopen_render.py examples/wall-pocket/02-fixed.glb --scene 0 --out proof-fixed
```

可以这样提需求：「帮我做一个能贴墙的收纳盒，目标厚度 87 mm。先给我看背面，导出后用空白会话重新打开并量一遍。」

## 这套工具不做什么

它不是一键图生 3D，也不替你安装 Blender。普通聊天可以用来做取舍和审图；没有实际建模软件和访问权限，就不能声称已重开模型或渲染。静态 GLB 自检不覆盖骨骼、碰撞、切片和真机性能。

[复验记录](VERIFICATION.md) · [怎么重建三个样件](examples/wall-pocket/README.md) · [权利说明](RIGHTS.md) · [MIT](LICENSE)
