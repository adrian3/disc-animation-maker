#!/usr/bin/env python3

import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

CONTROL_EXTENT = 1.1
RING_OUTER_EXTENT = 1.55


@dataclass
class RenderOptions:
    diameter_mm: float = 120.0
    inner_hole_mm: float = 15.0
    dpi: int = 600
    orientation: str = "radial-in"
    start_angle: float = -90.0
    frame_scale: float | None = None
    margin_scale: float = 0.008
    density: float = 0.0
    image_size_adjust: float = 0.0
    ring_position: float = 1.0
    blend_mode: str = "normal"
    background: str = "white"
    guide_color: str | None = None
    keep_frames: bool = False


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def px_from_mm(mm: float, dpi: int) -> int:
    return round((mm / 25.4) * dpi)


def rotation_for(angle: float, orientation: str) -> float:
    if orientation == "upright":
        return 0.0
    if orientation == "radial-in":
        return angle - 90.0
    return angle + 90.0


def normalized_density(density: float) -> float:
    return max(-CONTROL_EXTENT, min(CONTROL_EXTENT, density))


def resolved_guide_color(background: str, guide_color: str | None) -> str:
    if guide_color:
        return guide_color
    return "#c8c8c8" if background.lower() == "white" else "#4a4a4a"


def image_size_multiplier(image_size_adjust: float) -> float:
    return 1.0 + (max(-CONTROL_EXTENT, min(CONTROL_EXTENT, image_size_adjust)) * 0.2)


def ring_position_fraction(ring_position: float) -> float:
    clamped = max(-CONTROL_EXTENT, min(RING_OUTER_EXTENT, ring_position))
    return (clamped + 1.0) / 2.0


def magick_compose_mode(blend_mode: str) -> str:
    return {
        "normal": "Over",
        "multiply": "Multiply",
        "screen": "Screen",
    }.get(blend_mode, "Over")


def auto_frame_scale(
    frame_count: int,
    margin_scale: float = 0.008,
    density: float = 0.0,
) -> float:
    density_factor = normalized_density(density)
    target_fill = 0.94 + (density_factor * 0.22)
    count = max(frame_count, 1)
    numerator = target_fill * math.pi * (1 - (2 * margin_scale))
    denominator = count + (target_fill * math.pi)
    normalized = numerator / denominator
    return max(0.065, min(0.30, normalized))


def ensure_magick() -> None:
    if shutil.which("magick") is None:
        raise RuntimeError("ImageMagick 'magick' command is required but was not found.")


STILL_SUFFIXES = {".jpg", ".jpeg", ".png"}


def is_still_image(path: Path) -> bool:
    return path.suffix.lower() in STILL_SUFFIXES


def gif_info(input_gif: Path) -> dict[str, int]:
    ensure_magick()
    input_gif = input_gif.expanduser().resolve()

    frame_count_result = subprocess.run(
        ["magick", "identify", str(input_gif)],
        check=True,
        capture_output=True,
        text=True,
    )
    frame_count = len([line for line in frame_count_result.stdout.splitlines() if line.strip()])

    dimensions_result = subprocess.run(
        ["magick", "identify", "-format", "%W %H", f"{input_gif}[0]"],
        check=True,
        capture_output=True,
        text=True,
    )
    width, height = [int(value) for value in dimensions_result.stdout.strip().split()]

    return {
        "frame_count": frame_count,
        "width": width,
        "height": height,
    }


def compute_layout(frame_count: int, options: RenderOptions) -> dict[str, float | int | str]:
    guide_color = resolved_guide_color(options.background, options.guide_color)
    frame_scale = (
        options.frame_scale
        if options.frame_scale is not None
        else auto_frame_scale(frame_count, options.margin_scale, options.density)
    )
    frame_scale *= image_size_multiplier(options.image_size_adjust)
    frame_scale = max(0.065, min(0.30, frame_scale))

    canvas_px = px_from_mm(options.diameter_mm, options.dpi)
    hole_px = px_from_mm(options.inner_hole_mm, options.dpi)
    frame_w = max(1, round(canvas_px * frame_scale))
    margin_px = round(canvas_px * options.margin_scale)
    center = canvas_px / 2.0
    outer_radius = (canvas_px / 2.0) - margin_px - (frame_w / 2.0)
    inner_radius = (hole_px / 2.0) + margin_px + (frame_w / 2.0)
    if inner_radius > outer_radius:
        inner_radius = outer_radius
    ring_fraction = ring_position_fraction(options.ring_position)
    radius = inner_radius + ((outer_radius - inner_radius) * ring_fraction)

    return {
        "frame_count": frame_count,
        "guide_color": guide_color,
        "frame_scale": frame_scale,
        "canvas_px": canvas_px,
        "hole_px": hole_px,
        "frame_box_px": frame_w,
        "margin_px": margin_px,
        "center_px": center,
        "radius_px": radius,
        "outer_radius_px": outer_radius,
        "inner_radius_px": inner_radius,
        "orientation": options.orientation,
        "start_angle": options.start_angle,
        "background": options.background,
        "density": options.density,
        "image_size_adjust": options.image_size_adjust,
        "ring_position": options.ring_position,
        "blend_mode": options.blend_mode,
        "diameter_mm": options.diameter_mm,
        "dpi": options.dpi,
    }


def extract_asset_frames(
    input_gif: Path,
    full_frames_dir: Path,
    preview_frames_dir: Path,
    max_box_px: int = 280,
    still: bool = False,
) -> tuple[list[Path], list[Path]]:
    ensure_magick()
    full_frames_dir.mkdir(parents=True, exist_ok=True)
    preview_frames_dir.mkdir(parents=True, exist_ok=True)
    if still:
        # A JPG/PNG is one picture: honour camera rotation, convert CMYK etc. to sRGB, keep only the first image.
        run(["magick", f"{input_gif}[0]", "-auto-orient", "-colorspace", "sRGB", str(full_frames_dir / "frame_000.png")])
    else:
        run(["magick", str(input_gif), "-coalesce", str(full_frames_dir / "frame_%03d.png")])

    preview_paths: list[Path] = []
    full_paths = sorted(full_frames_dir.glob("frame_*.png"))
    for full_frame in full_paths:
        preview_path = preview_frames_dir / full_frame.name
        run(
            [
                "magick",
                str(full_frame),
                "-resize",
                f"{max_box_px}x{max_box_px}>",
                str(preview_path),
            ]
        )
        preview_paths.append(preview_path)
    return full_paths, preview_paths


def extract_preview_frames(input_gif: Path, frames_dir: Path, max_box_px: int = 280) -> list[Path]:
    full_paths, preview_paths = extract_asset_frames(
        input_gif,
        frames_dir / "_full",
        frames_dir,
        max_box_px=max_box_px,
    )
    for full_path in full_paths:
        full_path.unlink(missing_ok=True)
    full_parent = frames_dir / "_full"
    if full_parent.exists():
        full_parent.rmdir()
    return preview_paths


def render_gif_to_cd(
    input_gif: Path,
    output_jpg: Path,
    options: RenderOptions | None = None,
) -> dict[str, int | float | str]:
    ensure_magick()
    opts = options or RenderOptions()

    input_gif = input_gif.expanduser().resolve()
    output_jpg = output_jpg.expanduser().resolve()
    output_jpg.parent.mkdir(parents=True, exist_ok=True)

    metadata = gif_info(input_gif)
    frame_count = int(metadata["frame_count"])
    layout = compute_layout(frame_count, opts)
    guide_color = str(layout["guide_color"])
    frame_w = int(layout["frame_box_px"])
    frame_h = frame_w
    canvas_px = int(layout["canvas_px"])
    hole_px = int(layout["hole_px"])
    center = float(layout["center_px"])
    radius = float(layout["radius_px"])
    compose_mode = magick_compose_mode(opts.blend_mode)

    with tempfile.TemporaryDirectory(prefix="cd_gif_") as temp_dir_str:
        temp_dir = Path(temp_dir_str)
        frame_pattern = temp_dir / "frame_%03d.png"
        run(["magick", str(input_gif), "-coalesce", str(frame_pattern)])

        frames = sorted(temp_dir.glob("frame_*.png"))
        if not frames:
            raise RuntimeError("No frames were extracted from the GIF.")

        if opts.keep_frames:
            extracted_dir = output_jpg.parent / f"{output_jpg.stem}_frames"
            extracted_dir.mkdir(parents=True, exist_ok=True)
            for frame in frames:
                shutil.copy2(frame, extracted_dir / frame.name)

        canvas = temp_dir / "canvas.png"
        inner_guide = temp_dir / "inner_guide.png"
        outer_guide = temp_dir / "outer_guide.png"
        guide_stroke = max(1, round(canvas_px * 0.003))
        run(
            [
                "magick",
                "-size",
                f"{canvas_px}x{canvas_px}",
                f"xc:{opts.background}",
                str(canvas),
            ]
        )
        run(
            [
                "magick",
                "-size",
                f"{canvas_px}x{canvas_px}",
                "xc:none",
                "-fill",
                "none",
                "-stroke",
                guide_color,
                "-strokewidth",
                str(guide_stroke),
                "-draw",
                f"circle {center},{center} {center + (hole_px / 2.0)},{center}",
                str(inner_guide),
            ]
        )
        run(
            [
                "magick",
                str(canvas),
                str(inner_guide),
                "-compose",
                "Over",
                "-composite",
                str(canvas),
            ]
        )

        total = len(frames)
        for index, frame in enumerate(frames):
            angle = opts.start_angle + (360.0 * index / total)
            theta = math.radians(angle)
            rotate = rotation_for(angle, opts.orientation)
            transformed = temp_dir / f"placed_{index:03d}.png"

            run(
                [
                    "magick",
                    str(frame),
                    "-resize",
                    f"{frame_w}x{frame_h}>",
                    "-background",
                    "none",
                    "-gravity",
                    "center",
                    "-extent",
                    f"{frame_w}x{frame_h}",
                    "-rotate",
                    f"{rotate}",
                    str(transformed),
                ]
            )

            identify = subprocess.run(
                ["magick", "identify", "-format", "%w %h", str(transformed)],
                check=True,
                capture_output=True,
                text=True,
            )
            placed_w, placed_h = [int(value) for value in identify.stdout.strip().split()]

            x = center + (radius * math.cos(theta)) - (placed_w / 2.0)
            y = center + (radius * math.sin(theta)) - (placed_h / 2.0)

            run(
                [
                    "magick",
                    str(canvas),
                    str(transformed),
                    "-compose",
                    compose_mode,
                    "-geometry",
                    f"+{round(x)}+{round(y)}",
                    "-composite",
                    str(canvas),
                ]
            )

        run(
            [
                "magick",
                "-size",
                f"{canvas_px}x{canvas_px}",
                "xc:none",
                "-fill",
                "none",
                "-stroke",
                guide_color,
                "-strokewidth",
                str(guide_stroke),
                "-draw",
                f"circle {center},{center} {canvas_px - 2},{center}",
                str(outer_guide),
            ]
        )
        run(
            [
                "magick",
                str(canvas),
                str(outer_guide),
                "-compose",
                "Over",
                "-composite",
                str(canvas),
            ]
        )

        run(
            [
                "magick",
                str(canvas),
                "-units",
                "PixelsPerInch",
                "-density",
                str(opts.dpi),
                "-quality",
                "96",
                str(output_jpg),
            ]
        )

    return {
        "output_path": str(output_jpg),
        "frame_count": frame_count,
        "frame_scale": float(layout["frame_scale"]),
        "canvas_px": canvas_px,
        "dpi": opts.dpi,
        "diameter_mm": opts.diameter_mm,
        "density": opts.density,
        "image_size_adjust": opts.image_size_adjust,
        "ring_position": opts.ring_position,
        "blend_mode": opts.blend_mode,
        "background": opts.background,
        "guide_color": guide_color,
        "source_width": int(metadata["width"]),
        "source_height": int(metadata["height"]),
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Extract GIF frames and arrange them evenly around a CD-sized circle."
    )
    parser.add_argument("input_gif", type=Path)
    parser.add_argument("output_jpg", type=Path)
    parser.add_argument("--diameter-mm", type=float, default=120.0)
    parser.add_argument("--inner-hole-mm", type=float, default=15.0)
    parser.add_argument("--dpi", type=int, default=600)
    parser.add_argument(
        "--orientation",
        choices=("radial-out", "radial-in", "upright"),
        default="radial-in",
    )
    parser.add_argument("--start-angle", type=float, default=-90.0)
    parser.add_argument("--frame-scale", type=float, default=None)
    parser.add_argument("--margin-scale", type=float, default=0.008)
    parser.add_argument("--density", type=float, default=0.0)
    parser.add_argument("--image-size-adjust", type=float, default=0.0)
    parser.add_argument("--ring-position", type=float, default=1.0)
    parser.add_argument("--blend-mode", choices=("normal", "multiply", "screen"), default="normal")
    parser.add_argument("--background", choices=("white", "black"), default="white")
    parser.add_argument("--guide-color", default=None)
    parser.add_argument("--keep-frames", action="store_true")
    args = parser.parse_args(argv)

    result = render_gif_to_cd(
        args.input_gif,
        args.output_jpg,
        RenderOptions(
            diameter_mm=args.diameter_mm,
            inner_hole_mm=args.inner_hole_mm,
            dpi=args.dpi,
            orientation=args.orientation,
            start_angle=args.start_angle,
            frame_scale=args.frame_scale,
            margin_scale=args.margin_scale,
            density=args.density,
            image_size_adjust=args.image_size_adjust,
            ring_position=args.ring_position,
            blend_mode=args.blend_mode,
            background=args.background,
            guide_color=args.guide_color,
            keep_frames=args.keep_frames,
        ),
    )

    print(f"Wrote {result['output_path']}")
    print(f"Frames placed: {result['frame_count']}")
    print(f"Canvas: {result['canvas_px']}x{result['canvas_px']}px at {result['dpi']} DPI")
    print(f"Frame scale: {result['frame_scale']:.4f}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"Command failed: {' '.join(exc.cmd)}", file=sys.stderr)
        raise SystemExit(exc.returncode)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
