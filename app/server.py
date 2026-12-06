#!/usr/bin/env python3

import argparse
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import time
import uuid
from email.parser import BytesParser
from email.policy import default
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import disc_engine
from cd_renderer import (
    RenderOptions,
    compute_layout,
    extract_asset_frames,
    gif_info,
    is_still_image,
    render_gif_to_cd,
)


ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"
GENERATED_DIR = ROOT_DIR / ".generated"
RENDER_DIR = GENERATED_DIR / "renders"
UPLOAD_DIR = GENERATED_DIR / "uploads"
ASSET_DIR = GENERATED_DIR / "assets"


def ensure_dirs() -> None:
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ASSET_DIR.mkdir(parents=True, exist_ok=True)



def build_options(fields: dict[str, str], dpi_default: int = 600) -> RenderOptions:
    return RenderOptions(
        orientation=fields.get("orientation", "radial-in"),
        dpi=int(fields.get("dpi", str(dpi_default))),
        background=fields.get("background", "white"),
        density=float(fields.get("density", "0")),
        image_size_adjust=float(fields.get("image_size_adjust", "0")),
        ring_position=float(fields.get("ring_position", "1")),
        blend_mode=fields.get("blend_mode", "normal"),
    )


def create_asset_from_upload(
    source_name: str,
    content: bytes,
) -> tuple[str, Path, dict, list[str], list[str]]:
    asset_id = uuid.uuid4().hex
    asset_root = ASSET_DIR / asset_id
    asset_root.mkdir(parents=True, exist_ok=True)
    suffix = Path(source_name).suffix or ".gif"
    (asset_root / "original_name.txt").write_text(source_name, encoding="utf-8")
    source_path = asset_root / f"source{suffix}"
    source_path.write_bytes(content)
    still = is_still_image(source_path)
    if still:
        # One picture filling the disc: a sharper preview, and the size after camera rotation.
        full_frame_paths, preview_frame_paths = extract_asset_frames(
            source_path,
            asset_root / "full-frames",
            asset_root / "preview-frames",
            max_box_px=1600,
            still=True,
        )
        info = {**gif_info(full_frame_paths[0]), "frame_count": 1}
    else:
        info = gif_info(source_path)
        full_frame_paths, preview_frame_paths = extract_asset_frames(
            source_path,
            asset_root / "full-frames",
            asset_root / "preview-frames",
        )
    info["still"] = still
    preview_frame_urls = [f"/generated/assets/{asset_id}/preview-frames/{path.name}" for path in preview_frame_paths]
    full_frame_urls = [f"/generated/assets/{asset_id}/full-frames/{path.name}" for path in full_frame_paths]
    return asset_id, source_path, info, preview_frame_urls, full_frame_urls


def parse_multipart(headers, body: bytes) -> tuple[dict[str, str], dict[str, dict[str, bytes | str]]]:
    content_type = headers.get("Content-Type", "")
    if "multipart/form-data" not in content_type:
        raise ValueError("Expected multipart/form-data")

    message = BytesParser(policy=default).parsebytes(
        b"Content-Type: "
        + content_type.encode("utf-8")
        + b"\r\nMIME-Version: 1.0\r\n\r\n"
        + body
    )

    fields: dict[str, str] = {}
    files: dict[str, dict[str, bytes | str]] = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        payload = part.get_payload(decode=True) or b""
        filename = part.get_filename()
        if filename:
            files[name] = {
                "filename": filename,
                "content": payload,
                "content_type": part.get_content_type(),
            }
        else:
            fields[name] = payload.decode(part.get_content_charset() or "utf-8").strip()
    return fields, files


class AppHandler(BaseHTTPRequestHandler):
    server_version = "CdGifRenderer/1.0"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self.send_json({"ok": True, "timestamp": int(time.time())})
            return

        if path == "/api/disc-presets":
            try:
                cfg = disc_engine.load_config()
                output_parent = Path(cfg.get("outputDir") or disc_engine.REPO_ROOT / "local" / "disc-output").parent
                self.send_json({
                    "ok": True,
                    "presets": cfg.get("presets", []),
                    "cli_found": Path(cfg["cliPath"]).is_file(),
                    "output_ok": output_parent.is_dir(),
                    "burn": disc_engine.BURNER.status(),
                })
            except Exception as exc:  # noqa: BLE001
                self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if path == "/api/burn-status":
            self.send_json({"ok": True, **disc_engine.BURNER.status()})
            return

        if path.startswith("/disc-output/"):
            try:
                job_id, _, name = path.removeprefix("/disc-output/").partition("/")
                d = disc_engine.job_dir(job_id)
                f = (d / name).resolve()
                if f.parent != d or f.suffix.lower() != ".png":
                    raise ValueError("not allowed")
                self.serve_file(f)
            except Exception:  # noqa: BLE001
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        if path == "/" or path == "/index.html":
            self.serve_file(STATIC_DIR / "index.html")
            return

        if path.startswith("/static/"):
            self.serve_directory_file(STATIC_DIR, path.removeprefix("/static/"))
            return

        if path.startswith("/generated/"):
            self.serve_directory_file(GENERATED_DIR, path.removeprefix("/generated/"))
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/inspect":
            self.handle_inspect()
            return
        if parsed.path == "/api/render":
            self.handle_render()
            return
        if parsed.path == "/api/disc-track":
            self.handle_disc_track()
            return
        if parsed.path == "/api/reveal":
            self.handle_reveal()
            return
        if parsed.path == "/api/disc-check":
            self.handle_disc_check()
            return
        if parsed.path == "/api/burn":
            self.handle_burn()
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def handle_inspect(self) -> None:
        try:
            fields, files = self.read_form()
            upload = files.get("gif")
            if upload is None:
                raise ValueError("Missing image upload.")
            source_name = str(upload["filename"])
            if Path(source_name).suffix.lower() not in {".gif", ".jpg", ".jpeg", ".png"}:
                raise ValueError("Choose a GIF, PNG or JPG file.")
            options = build_options(fields)
            asset_id, _, info, preview_frame_urls, full_frame_urls = create_asset_from_upload(
                source_name,
                upload["content"],  # type: ignore[arg-type]
            )
            layout = compute_layout(int(info["frame_count"]), options)
            self.send_json(
                {
                    "ok": True,
                    "asset_id": asset_id,
                    "filename": source_name,
                    "frame_count": info["frame_count"],
                    "still": info["still"],
                    "width": info["width"],
                    "height": info["height"],
                    "orientation": options.orientation,
                    "background": options.background,
                    "density": options.density,
                    "image_size_adjust": options.image_size_adjust,
                    "ring_position": options.ring_position,
                    "blend_mode": options.blend_mode,
                    "preview_frame_urls": preview_frame_urls,
                    "full_frame_urls": full_frame_urls,
                    "layout": layout,
                }
            )
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def handle_render(self) -> None:
        try:
            fields, files = self.read_form()
            upload = files.get("gif")
            asset_id = fields.get("asset_id", "")
            source_name = ""
            temp_path: Path | None = None
            if asset_id:
                asset_root = ASSET_DIR / asset_id
                candidates = list(asset_root.glob("source.*"))
                if not candidates:
                    raise ValueError("Preview asset was not found. Re-select the GIF.")
                temp_path = candidates[0]
                name_file = asset_root / "original_name.txt"
                source_name = (
                    name_file.read_text(encoding="utf-8").strip()
                    if name_file.exists()
                    else temp_path.name
                )
            elif upload is not None:
                source_name = str(upload["filename"])
                suffix = Path(source_name).suffix or ".gif"
                upload_id = uuid.uuid4().hex
                temp_path = UPLOAD_DIR / f"{upload_id}{suffix}"
                temp_path.write_bytes(upload["content"])  # type: ignore[arg-type]
            else:
                raise ValueError("Missing GIF upload.")

            if temp_path is None:
                raise ValueError("Could not prepare the source GIF.")

            render_id = uuid.uuid4().hex[:8]
            render_name = f"{Path(source_name).stem}-{render_id}.jpg"
            output_path = RENDER_DIR / render_name

            try:
                options = build_options(fields)
                result = render_gif_to_cd(
                    temp_path,
                    output_path,
                    options,
                )
                layout = compute_layout(int(result["frame_count"]), options)
            finally:
                if upload is not None and temp_path is not None and temp_path.parent == UPLOAD_DIR:
                    temp_path.unlink(missing_ok=True)

            self.send_json(
                {
                    "ok": True,
                    "filename": render_name,
                    "frame_count": result["frame_count"],
                    "canvas_px": result["canvas_px"],
                    "dpi": result["dpi"],
                    "frame_scale": result["frame_scale"],
                    "density": result["density"],
                    "image_size_adjust": result["image_size_adjust"],
                    "ring_position": result["ring_position"],
                    "blend_mode": result["blend_mode"],
                    "background": result["background"],
                    "guide_color": result["guide_color"],
                    "layout": layout,
                    "source_width": result["source_width"],
                    "source_height": result["source_height"],
                    "image_url": f"/generated/renders/{render_name}",
                    "download_url": f"/generated/renders/{render_name}",
                }
            )
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def handle_disc_track(self) -> None:
        try:
            fields, files = self.read_form()
            upload = files.get("image")
            if upload is None:
                raise ValueError("Missing disc image.")
            job = disc_engine.make_disc_image(
                upload["content"],  # type: ignore[arg-type]
                fields.get("preset_id", ""),
                fields.get("source_name", "disc"),
            )
            self.send_json({"ok": True, **job,
                            "preview_url": f"/disc-output/{job['job_id']}/{job['preview']}?t={int(time.time())}"})
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def _job(self, fields) -> dict:
        d = disc_engine.job_dir(fields.get("job_id", ""))
        return json.loads((d / "disc-job.json").read_text(encoding="utf-8"))

    def handle_reveal(self) -> None:
        try:
            fields, _ = self.read_form()
            job = self._job(fields)
            subprocess.run(["open", "-R", job["image"]], check=False)
            self.send_json({"ok": True})
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def handle_disc_check(self) -> None:
        try:
            fields, _ = self.read_form()
            if disc_engine.BURNER.state.get("state") in ("running", "waiting"):
                raise ValueError("A burn is already running.")
            if fields.get("job_id"):
                job = self._job(fields)
            else:
                _, preset = disc_engine.find_preset(fields.get("preset_id", ""))
                job = {"preset": preset}
            self.send_json({"ok": True, "check": disc_engine.BURNER.check(job)})
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def handle_burn(self) -> None:
        try:
            fields, _ = self.read_form()
            if fields.get("confirm") != "yes":
                raise ValueError("Burn not confirmed.")
            job = self._job(fields)
            self.send_json({"ok": True, **disc_engine.BURNER.start(job, allow_erase=fields.get("erase") == "yes")})
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def read_form(self) -> tuple[dict[str, str], dict[str, dict[str, bytes | str]]]:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        return parse_multipart(self.headers, body)

    def serve_directory_file(self, directory: Path, name: str) -> None:
        file_path = (directory / name).resolve()
        if not file_path.is_relative_to(directory.resolve()):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        self.serve_file(file_path)

    def serve_file(self, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        content_type, _ = mimetypes.guess_type(str(file_path))
        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        if os.environ.get("CD_RENDERER_QUIET") == "1":
            return
        super().log_message(format, *args)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the CD GIF renderer web app.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4319)
    args = parser.parse_args()

    ensure_dirs()
    server = ThreadingHTTPServer((args.host, args.port), AppHandler)
    print(f"Serving on http://{args.host}:{args.port}")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
