# 制作示例图片的出处

下列图使用项目原创几何和自行生成的材质，由 Blender 渲染。配套 README 说明了每项验收范围。仅发布这几张经过审核的图，不发布原始历史材料、模型包或日志。图像做了等比缩放、排版、标题叠加或 WebP 转码；没有用生成式补画替代实际渲染。

| 文件 | 出处与图像处理 |
|---|---|
| `tideworks-light-ab.webp` | v0.4 汐轮泵房，试渲 `flat.png`（方位 −62°）和 `raking.png`（−159°）；原始对照登记在 `scene/output/plates/sources.json`。保持全画幅，各自等比缩放后并排加标题。 |
| `tideworks-final.webp` | v0.4 汐轮泵房 `tidewheel_hero.png` 正式主片，等比缩放。海岛、远海和远鸟是该场景的原创布景，不是导出 GLB 的内容。 |
| `petrograph-material-ab.webp` | 观察台 v0.2 制作第 03 批 `ab-flat.png` 和 `ab-pbr.png`，同几何、机位和灯光的材质试渲；全画幅等比并排。 |
| `petrograph-macro.webp` | 观察台 v0.2 第 06 批落盘的 `macro.png`，等比缩放。同批第二张目镜图未在限时内生成，没有计作完成。 |
| `watercolor-hinge-ab.webp` | v0.4 水彩盒 A1，`A1-negative.png` 与 `A1-corrected.png`，空白 Blender 分别导入两个 GLB 后，用同机位实渲第 24 帧。原图及模型哈希与各自的 studio 记录一致。 |
| `wall-pocket-top-ab.webp` | v0.4.1 [贴墙收纳盒](../../examples/wall-pocket/README.md) 原创示例，使用已发布的 `01-before.glb` / `02-fixed.glb`，空白 Blender 4.3.2 导回后保留背板、两卡扣及卡扣标记，隐藏其余几何，同机位俯视重渲。坐标由导入网格的世界空间顶点复核。 |

[MIT 许可证](../../LICENSE)适用于本项目随仓库发布的原创图像。观察台以公开博物馆资料了解器具形态，没有使用馆藏照片、扫描或贴图；泵房标牌和观察台字标为自行排版。系统字体仅用于渲染文字，未附字体文件。未附第三方模型、参考图、模型权重、查看器软件或私有资料。
