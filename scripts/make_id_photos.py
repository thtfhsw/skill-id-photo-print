# -*- coding: utf-8 -*-
"""生成标准证件照单张和 6 寸相纸拼版打印图。

仅使用 Pillow 做确定性裁切、缩放、DPI 写入和拼版，不做人脸重绘或美颜。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageOps

MM_PER_INCH = 25.4

SPECS: Dict[str, Dict[str, object]] = {
    "one": {
        "label": "一寸",
        "mm": (25.0, 35.0),
        "px": (295, 413),
    },
    "two": {
        "label": "二寸",
        "mm": (35.0, 49.0),
        "px": (413, 579),
    },
    "small-one": {
        "label": "小一寸",
        "mm": (22.0, 32.0),
        "px": (260, 378),
        "layout": None,
    },
    "small-two": {
        "label": "小二寸",
        "mm": (35.0, 45.0),
        "px": (413, 531),
        "layout": None,
    },
    "passport": {
        "label": "护照",
        "mm": (33.0, 48.0),
        "px": (390, 567),
        "layout": None,
    },
}

SHEETS: Dict[str, Tuple[float, float]] = {
    "6inch": (152.4, 101.6),  # 6 × 4 英寸横版
}


def mm_to_px(mm: float, dpi: int) -> int:
    return max(1, round(mm / MM_PER_INCH * dpi))


def load_rgb(path: Path) -> Image.Image:
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    return img.convert("RGB")


def crop_to_ratio(
    img: Image.Image,
    ratio: float,
    x_bias: float = 0.5,
    y_bias: float = 0.0,
) -> Image.Image:
    """按目标宽高比裁切；x_bias/y_bias 控制裁切框位置，0 为左/上。"""
    width, height = img.size
    if width / height > ratio:
        crop_h = height
        crop_w = max(1, round(crop_h * ratio))
    else:
        crop_w = width
        crop_h = max(1, round(crop_w / ratio))

    crop_w = min(crop_w, width)
    crop_h = min(crop_h, height)
    left = round((width - crop_w) * min(1.0, max(0.0, x_bias)))
    top = round((height - crop_h) * min(1.0, max(0.0, y_bias)))
    return img.crop((left, top, left + crop_w, top + crop_h))


def auto_layout(
    photo_mm: Tuple[float, float],
    sheet_mm: Tuple[float, float],
    margin_mm: float = 3.0,
    gap_mm: float = 2.0,
) -> Dict[str, int | float]:
    pw, ph = photo_mm
    sw, sh = sheet_mm
    usable_w = sw - 2 * margin_mm
    usable_h = sh - 2 * margin_mm
    cols = max(1, int((usable_w + gap_mm) // (pw + gap_mm)))
    rows = max(1, int((usable_h + gap_mm) // (ph + gap_mm)))
    return {"cols": cols, "rows": rows, "gap_x_mm": gap_mm, "gap_y_mm": gap_mm}


def sheet_mm_for_orientation(
    sheet_name: str,
    orientation: str,
) -> Tuple[float, float]:
    long_mm, short_mm = SHEETS[sheet_name]
    if orientation == "portrait":
        return short_mm, long_mm
    return long_mm, short_mm


def resolve_layout(
    spec: Dict[str, object],
    sheet_name: str,
    orientation: str,
    margin_mm: float,
    gap_mm: float,
) -> Tuple[str, Tuple[float, float], Dict[str, int | float]]:
    candidates = []
    for candidate_orientation in ("landscape", "portrait"):
        sheet_mm = sheet_mm_for_orientation(sheet_name, candidate_orientation)
        layout = auto_layout(spec["mm"], sheet_mm, margin_mm, gap_mm)  # type: ignore[arg-type]
        candidates.append((candidate_orientation, sheet_mm, layout))

    if orientation != "auto":
        for item in candidates:
            if item[0] == orientation:
                return item
        raise ValueError(f"不支持的方向：{orientation}")

    # 先选张数最多；张数相同时优先多行版式，避免一排照片过于单薄。
    chosen = max(
        candidates,
        key=lambda item: (
            int(item[2]["cols"]) * int(item[2]["rows"]),
            int(item[2]["rows"]),
            -abs(int(item[2]["cols"]) - int(item[2]["rows"])),
        ),
    )
    return chosen


def save_jpeg(img: Image.Image, path: Path, dpi: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="JPEG", quality=95, dpi=(dpi, dpi), subsampling=0)


def make_sheet(
    photo: Image.Image,
    spec: Dict[str, object],
    sheet_name: str,
    dpi: int,
    orientation: str,
    layout: Dict[str, int | float],
) -> Image.Image:
    sheet_mm = sheet_mm_for_orientation(sheet_name, orientation)
    sheet_w = mm_to_px(sheet_mm[0], dpi)
    sheet_h = mm_to_px(sheet_mm[1], dpi)
    sheet = Image.new("RGB", (sheet_w, sheet_h), "white")
    draw = ImageDraw.Draw(sheet)

    cols = int(layout["cols"])
    rows = int(layout["rows"])
    gap_x = mm_to_px(float(layout["gap_x_mm"]), dpi)
    gap_y = mm_to_px(float(layout["gap_y_mm"]), dpi)
    pw, ph = photo.size

    grid_w = cols * pw + (cols - 1) * gap_x
    grid_h = rows * ph + (rows - 1) * gap_y
    if grid_w > sheet_w or grid_h > sheet_h:
        raise ValueError(
            f"{spec['label']} 排版超出 {sheet_name} 相纸："
            f"需要 {grid_w}x{grid_h}px，相纸 {sheet_w}x{sheet_h}px"
        )

    x0 = (sheet_w - grid_w) // 2
    y0 = (sheet_h - grid_h) // 2
    for row in range(rows):
        for col in range(cols):
            x = x0 + col * (pw + gap_x)
            y = y0 + row * (ph + gap_y)
            sheet.paste(photo, (x, y))
            draw.rectangle([x, y, x + pw - 1, y + ph - 1], outline=(175, 175, 175), width=2)

    return sheet


def main() -> None:
    parser = argparse.ArgumentParser(description="生成证件照单张和 6 寸打印排版图")
    parser.add_argument("--input", required=True, help="输入头像图片路径")
    parser.add_argument("--output", required=True, help="输出目录")
    parser.add_argument(
        "--sizes",
        nargs="+",
        default=["one", "two"],
        choices=sorted(SPECS.keys()),
        help="要生成的规格，默认 one two",
    )
    parser.add_argument("--sheet", default="6inch", choices=sorted(SHEETS.keys()), help="相纸规格")
    parser.add_argument(
        "--orientation",
        choices=["auto", "landscape", "portrait"],
        default="auto",
        help="相纸方向，默认自动选择张数最多且更均衡的方向",
    )
    parser.add_argument("--margin-mm", type=float, default=3.0, help="相纸四周最小留白，默认 3mm")
    parser.add_argument("--gap-mm", type=float, default=2.0, help="照片间距，默认 2mm")
    parser.add_argument("--dpi", type=int, default=300, help="输出 DPI，默认 300")
    parser.add_argument("--crop-x", type=float, default=0.5, help="裁切框水平位置 0-1，默认 0.5")
    parser.add_argument("--crop-y", type=float, default=0.0, help="裁切框垂直位置 0-1，默认 0（偏上保留头顶）")
    parser.add_argument("--no-resample", action="store_true", help="额外输出不重采样的原像素裁切版")
    parser.add_argument("--no-sheet", action="store_true", help="只输出单张，不生成相纸排版")
    args = parser.parse_args()

    src_path = Path(args.input).expanduser().resolve()
    out_dir = Path(args.output).expanduser().resolve()
    if not src_path.is_file():
        raise FileNotFoundError(f"输入文件不存在：{src_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    source = load_rgb(src_path)
    created: list[Path] = []

    for size_key in args.sizes:
        spec = SPECS[size_key]
        label = str(spec["label"])
        mm_w, mm_h = spec["mm"]  # type: ignore[misc]
        target_w, target_h = spec["px"]  # type: ignore[misc]
        ratio = target_w / target_h

        crop = crop_to_ratio(source, ratio, args.crop_x, args.crop_y)

        if args.no_resample:
            dpi_x = round(crop.width / (mm_w / MM_PER_INCH))
            dpi_y = round(crop.height / (mm_h / MM_PER_INCH))
            no_scale_path = out_dir / f"{label}证件照_原像素未重采样_{crop.width}x{crop.height}.jpg"
            save_jpeg(crop, no_scale_path, max(72, min(dpi_x, dpi_y)))
            created.append(no_scale_path)

        scale_x = target_w / crop.width
        scale_y = target_h / crop.height
        photo = crop.resize((target_w, target_h), Image.Resampling.LANCZOS)
        if max(scale_x, scale_y) > 1.0:
            photo = photo.filter(ImageFilter.UnsharpMask(radius=1.1, percent=70, threshold=3))

        single_path = out_dir / f"{label}证件照_{target_w}x{target_h}_{args.dpi}dpi.jpg"
        save_jpeg(photo, single_path, args.dpi)
        created.append(single_path)

        if not args.no_sheet:
            orientation, sheet_mm, layout = resolve_layout(
                spec,
                args.sheet,
                args.orientation,
                args.margin_mm,
                args.gap_mm,
            )
            sheet = make_sheet(photo, spec, args.sheet, args.dpi, orientation, layout)
            copies = int(layout["cols"]) * int(layout["rows"])
            sheet_w, sheet_h = sheet.size
            orientation_cn = "竖版" if orientation == "portrait" else "横版"
            sheet_path = out_dir / (
                f"6寸打印版_{label}_{orientation_cn}_{copies}张_"
                f"{sheet_w}x{sheet_h}_{args.dpi}dpi.jpg"
            )
            save_jpeg(sheet, sheet_path, args.dpi)
            created.append(sheet_path)

    print(f"SOURCE={src_path}")
    for path in created:
        print(f"OUTPUT={path}")


if __name__ == "__main__":
    main()
