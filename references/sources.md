# 选路线用的技术依据 · 2026-12-10 UTC 核对

这是供 Agent 按需阅读的参考，不是排名。**官方给过用法 ≠ 本包实跑成功**。实际产物和可复查的启动/结束日志才支持“实跑”；可另包按文件和版本对应。页内版本、估算和许可是 2026-12-10 的历史资料卡，真要采用任何上游路线时重新核对原文和当前许可。显存数字来自作者的特定版本/配置，不是跨机器性能承诺。不要默认联网下载权重、付费调用服务或上传用户照片。

## 先从输入与交付物选路

| 情况 | 首选 | 首次试验与何时换路 |
| --- | --- | --- |
| 只有文字，物体可由部件和尺寸描述 | AI 辅助程序化建模或 DCC 手建 | 先画外包尺寸与部件关系；建灰模，让形体在正、侧、背面成立；材料和倒角最后加。适合灯具、家具等；这不是跑了神经网络。 |
| 一张有权使用的单体图；目标是快速获得粗胚 | 单图重建 | 用单主体、完整轮廓、少阴影的输入。看背面与凹口再决定继续。单视图不可观测部分是推断，不是精确复原。 |
| 有实物且要求忠实复现 | 多视角摄影测量＋人工修补 | 用有重叠的同一实物照片，环绕并变更高度，加入已知尺寸；避免低纹理、镜面和剧烈变化的光照。不要把几张各自生成的“多视角”当真实拍摄数据。可参考 [COLMAP 官方采集与重建教程](https://colmap.github.io/tutorial.html)。本包未实跑此路线。 |
| 单体明确要可动/进游戏 | 重建或雕刻只作为基础 | 等角色或物体静态轮廓过关，再按用途拓扑、UV、骨架/铰点；测试目标动作和导出后重放。高面数静态雕像不是可动画角色。 |
| 要大环境、可漫游空间 | 灰盒布局＋模块化资产＋实例布置 | 放人高或门框作尺度、决定主视角和走线；只先做一个有代表性的区域。分别近看主件、远看轮廓，避免通过散点数冒充场景质量。 |

一个任务可以混用（例如建筑程序化、椅子图生、石墙用许可材质）。交付记录需指明哪部分是作者创建、AI 建模、重建还是引用素材；不跨路线挪用成功结论。

## 图生单体：两套上游路径

**轻量草模：TripoSR。** [作者仓库](https://github.com/VAST-AI-Research/TripoSR) / [实际 CLI 参数](https://github.com/VAST-AI-Research/TripoSR/blob/main/run.py) / [权重卡](https://huggingface.co/stabilityai/TripoSR)。上游是单图输入，不直接吃文本列表当多视角同一物。官方说默认一次单图约占 6 GB VRAM；这不是所有输入/平台的最低要求。常规输出默认 OBJ 与顶点色；需要 GLB/纹理要显式选择：

```sh
python run.py input.png --output-dir out --model-save-format glb --bake-texture
```

这是**来自上游 CLI 的参考配方，此包未跑**；跑前记录代码与权重版本、Python/PyTorch/CUDA/显卡，先查 `--help`，先只试一张。MIT 声明涵盖其代码和预训练模型，不会自动授予输入照片、人物肖像或商标权。烘焙一张颜色图也不等于已经取得完整物理材质。第一版就从背面糊成一团，应换输入或重做基础几何，而不是只拉高贴图分辨率。

**分阶段形体/PBR：Hunyuan3D 2.1。** [作者仓库与环境/用量](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1) / [原始协议](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE)。上游形体阶段与 PBR 绘制阶段分开；官方列形体 10 GB、纹理 21 GB、两阶段共 29 GB VRAM。使用者设备未证实达到条件时，先选轻路线。先检查纯几何轮廓，过关再算材质，以免将高光当作几何细节。2.1 使用自有条款，定义的许可范围排除欧盟、英国、韩国，并含额外条件；不要宣称无限制商用，不默认捆绑权重或将受限路线作为对全球用户的预设。**本包未提供 2.1 推理、速度或质量实测。**

## 成熟场景方法与素材来源

- [Epic：为什么在细化前先做灰盒](https://dev.epicgames.com/documentation/en-us/fortnite/greyboxing-in-unreal-editor-for-fortnite)：原文面向关卡。这里借用其空间/玩法先行的方法，不要求安装 Unreal。场景先定道路尺度、视线和走线，再搭代表性片区；英雄资产要够近看，重复资产用实例控制规模。
- [Khronos 实时资产创作指南](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)：比例/轮廓/UV/纹理和目标设备共同决定是否合格，不用统一面数目标冒充质量；配色图、金属度、粗糙度与法线作用不同。可交互资产先在中性照明下检材质，再叠艺术气氛。
- [Poly Haven 许可](https://polyhaven.com/license)：该站下载的 HDRI、材质和 3D 模型是 CC0；**官网标志、示例渲染和网页文字不随素材免版权**，API 另有条款，不成批抓站。写实石木材质与天空可先从这里挑；自己做最终截图。
- [ambientCG 许可](https://docs.ambientcg.com/license/) 可找实拍表面；[Kenney 官方 FAQ](https://kenney.nl/support) 可找低多边形、风格化占位件。仅选择与目标画风一致的资产，不把异质包硬拼。每个资产记录“作者/资产页/许可及版本/用到哪一部分/是否修改”。只放确有再分发权的原件；品牌、人物肖像及输入图片单独判断。未使用任何上游素材时写“原创”，不要虚列来源。

## GLB 交件与质量检查

1. [Blender glTF 导入导出器](https://github.com/KhronosGroup/glTF-Blender-IO) / [glTF 2.0 规范](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc)。交付源文件与发布模型分开；glTF 的线性单位为米。出口检查方向、接地点、尺度；材质优先标准金属度－粗糙度，不可移植的程序节点按需烘焙；需要独立 GLB 时核对包内确有纹理、无外部路径依赖。
2. [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator) 可检查结构、缓冲区、资源/图像与若干扩展并输出 JSON。可用时保留报告与版本；只有自写轻量检查时要标明，**结构无错不证明造型好看、适合打印或骨骼可用**。
3. [Khronos Sample Viewer](https://github.com/KhronosGroup/glTF-Sample-Viewer) 是可选独立查看器；隐私要求则在本地用已安装/允许的查看器，禁止擅自把私人 GLB 投到线上站点。换一个环境重新打开交件，转侧面和背面、放大阴影和接缝，确认不是贴图广告牌；针对手机的性能用实机测，桌面模拟不能代替。
4. 验收输出至少列：实际模型文件与打开方式；渲染/转台图（明确是预览）；成功/未测项与失败原因；若自称可编辑、可动画或可打印，测试对应编辑、动作或切片。没有模型或无法复开，不能报“建模完成”。
