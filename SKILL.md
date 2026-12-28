---
name: id-photo-print
description: 把真人头像或现有证件照裁切、缩放并输出一寸、二寸、小一寸、小二寸、护照等标准证件照，以及 6 寸相纸拼版打印图；支持 300DPI、裁切线、原像素不重采样导出。用于“做一寸/二寸照片、证件照排版、6 寸打印版、头像裁成证件照、照片拼版打印、证件照 DPI/像素调整”等需求。不做 AI 换脸、瘦脸、美颜重绘；需要抠图或换底色时先使用图像抠图能力，再运行本技能排版。
---

# 证件照打印排版

## 执行流程

1. 先查看原图尺寸、头肩位置和背景。不要覆盖用户原图，所有成品写入新的输出目录。
2. 优先使用 `scripts/make_id_photos.py` 做确定性裁切、缩放、DPI 写入和相纸拼版；不要用生成式图像模型重绘人脸。
3. 运行后必须读取或查看生成的单张图和排版图，确认头顶、下巴、双耳、肩部没有被切掉。若构图偏上或偏下，调整 `--crop-y` 后重跑；水平偏移明显时调整 `--crop-x`。
4. 用 RichMediaCard 交付图片文件，并说明打印时选择“6 寸相纸、100% 实际大小、关闭适应边框”。

## 常用命令

Windows PowerShell：

```powershell
python "C:\Users\hsw\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\id-photo-print\scripts\make_id_photos.py" `
  --input "C:\path\to\headshot.jpg" `
  --output "C:\path\to\output" `
  --sizes one two `
  --sheet 6inch
```

默认使用 `--orientation auto --margin-mm 3 --gap-mm 2`：二寸在 6 寸相纸上通常排成竖版 2×2 共 4 张；一寸通常排成竖版 3×4 共 12 张。该口径优先保证普通打印机留白，不把照片顶到纸张边缘。

需要冲印店无边距满版 8 张二寸时，可显式使用横版和更小边距；普通家用打印机可能切边：

```powershell
python "<skill-dir>\scripts\make_id_photos.py" `
  --input "C:\path\to\headshot.jpg" `
  --output "C:\path\to\output" `
  --sizes two `
  --orientation landscape `
  --margin-mm 1.3 `
  --gap-mm 1
```

只生成二寸并额外保留原像素裁切版：

```powershell
python "<skill-dir>\scripts\make_id_photos.py" `
  --input "C:\path\to\headshot.jpg" `
  --output "C:\path\to\output" `
  --sizes two `
  --no-resample
```

参数说明：

- `--sizes`：`one`（一寸）、`two`（二寸）、`small-one`（小一寸）、`small-two`（小二寸）、`passport`（护照），默认 `one two`。
- `--sheet 6inch`：使用 152.4×101.6mm 的 6 寸相纸，300DPI 下横版为 1800×1200px、竖版为 1200×1800px。
- `--orientation auto|landscape|portrait`：相纸方向，默认自动选择张数最多且更均衡的方向。
- `--margin-mm`：相纸四周最小留白，默认 3mm；满版打印可按冲印店要求调小。
- `--gap-mm`：照片间距，默认 2mm。
- `--crop-x 0.5`：水平裁切位置，范围 0–1。
- `--crop-y 0.0`：垂直裁切位置，范围 0–1；默认偏上以保留头顶。
- `--no-resample`：额外输出不做像素重采样的裁切版，只通过 DPI 元数据匹配物理尺寸。
- `--no-sheet`：只输出单张证件照。

## 标准规格

| 规格 | 物理尺寸 | 300DPI 像素 |
| --- | --- | --- |
| 一寸 | 25×35mm | 295×413 |
| 二寸 | 35×49mm | 413×579 |
| 小一寸 | 22×32mm | 260×378 |
| 小二寸 | 35×45mm | 413×531 |
| 护照/通行证常用 | 33×48mm | 390×567 |

6 寸相纸按 3mm 边距、2mm 间距的稳妥口径：一寸通常可排竖版 3×4 共 12 张，二寸通常排竖版 2×2 共 4 张。横版 4×2 共 8 张属于接近满版的理论排法，需要冲印店无边距打印，普通打印机可能切掉边缘。

不同报名系统、考试或办证窗口可能有单独的像素、文件大小、底色和头部比例要求；用户给出明确要求时，以用户要求为准，并在输出前核验。

## 质量边界

- 必须先按目标宽高比裁切，再等比缩放；禁止直接拉伸变形。
- 原图分辨率不足时，标准 300DPI 成品需要放大重采样，可能偏软。应明确告知用户这是原图分辨率限制，不得宣称达到高清冲印质量。
- “不缩放”应理解为不覆盖原图、不拉伸；若用户要求像素完全不重采样，使用 `--no-resample`，并说明该版本的 DPI 元数据和清晰度限制。
- 保留本人脸型、五官、皮肤特征和原背景；不要自行瘦脸、大眼、磨皮或更换背景。
- 如需白/蓝/红底，先用 `byted-mediakit-image` 的人像抠图能力处理，再把透明底或换底后的图片交给本脚本排版。
