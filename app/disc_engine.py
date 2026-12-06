"""Disc images and burning for 'Burnable disc' mode (CD-R, DVD-R, DVD-RW, DVD+R DL).

Stdlib only. Heavy lifting is done by external tools named in disc-presets.json:
DiscImageStudio's CLI (`disc-image-studio`), `disc_tools.py` run with a numpy Python, and
cdrecord / drutil / diskutil on macOS. Recipes were tested on an Apple USB SuperDrive:
  cd        cd-generate WAV, burn SAO at 10x as audio.
  dvd       solve ISO (+ write-safe bytes for RITEKF1 DVD-R, + ring pre-rotation for the DVD-RW),
            burn SAO at 4x (DVD-RW: full erase first).
  dvd-dl    solve layer 0 only, append the proven layer-1 bytes, burn with a fixed layer break.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent          # app/
REPO_ROOT = ROOT_DIR.parent                          # relative paths in disc-presets.json start here
PRESETS_FILE = ROOT_DIR / "disc-presets.json"
JOBS_TO_KEEP = 2
ENV = dict(os.environ, PATH="/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "/usr/bin:/bin"))


# ---------------------------------------------------------------- configuration

def resolve(path: str) -> str:
    """Absolute paths stay; relative ones are taken from the repo root."""
    if not path:
        return path
    q = Path(path).expanduser()
    return str(q if q.is_absolute() else REPO_ROOT / q)


def load_config() -> dict:
    cfg = json.loads(PRESETS_FILE.read_text(encoding="utf-8"))
    cfg["cliPath"] = resolve(os.environ.get("DISC_IMAGE_STUDIO_CLI") or cfg.get("cliPath", ""))
    for key in ("outputDir", "pythonWithNumpy"):
        if cfg.get(key):
            cfg[key] = resolve(cfg[key])
    for p in cfg.get("presets", []):
        for key in ("warpCsv", "layer1Source"):
            if p.get(key):
                p[key] = resolve(p[key])
        p["writtenOuterRadiusMm"] = written_outer_radius(p)
        p["imageRadiusMm"] = image_radius(p)
    return cfg


def _sectors(p: dict) -> tuple[float, float]:
    if p["kind"] == "cd":
        return float(p["usableSectors"]), float(p["sectors"])
    return float(p.get("fillSectors", p["totalSectors"])), float(p["totalSectors"])  # dual layer: layer 0 fully drawn


def written_outer_radius(p: dict) -> float:
    """Outer edge of the written area (area model; pitch-shape terms are tiny and ignored for display)."""
    used, total = _sectors(p)
    r0, r1 = float(p["innerRadiusMm"]), float(p["outerRadiusMm"])
    return math.sqrt(r0 * r0 + used / total * (r1 * r1 - r0 * r0))


def image_radius(p: dict) -> float:
    """Half-width of the source image in mm, as the encoder samples it.
    CD (usable sectors given): the written outer radius. DVD `solve`: the preset's outer radius."""
    return written_outer_radius(p) if p["kind"] == "cd" else float(p["outerRadiusMm"])


def find_preset(preset_id: str) -> tuple[dict, dict]:
    cfg = load_config()
    for p in cfg.get("presets", []):
        if p["id"] == preset_id:
            return cfg, p
    raise ValueError(f"Unknown disc preset: {preset_id}")


def output_dir(cfg: dict) -> Path:
    d = Path(cfg.get("outputDir") or (REPO_ROOT / "local" / "disc-output"))
    if not d.parent.exists():
        raise ValueError(f"Output folder {d} isn't available.")
    d.mkdir(parents=True, exist_ok=True)
    return d


def job_dir(job_id: str) -> Path:
    cfg = load_config()
    d = (output_dir(cfg) / job_id).resolve()
    if d.parent != output_dir(cfg).resolve() or not d.is_dir():
        raise ValueError("Unknown disc job.")
    return d


def _run(cmd: list[str], log, timeout=3600):
    log.write("$ " + " ".join(str(c) for c in cmd) + "\n"); log.flush()
    r = subprocess.run([str(c) for c in cmd], stdout=log, stderr=subprocess.STDOUT, timeout=timeout, env=ENV)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(str(cmd[0])).name} {cmd[1] if len(cmd) > 1 else ''} failed (exit {r.returncode})")


def _prune(out: Path) -> None:
    jobs = sorted((d for d in out.iterdir() if d.is_dir() and (d / "disc-job.json").exists()),
                  key=lambda d: d.stat().st_mtime, reverse=True)
    for old in jobs[JOBS_TO_KEEP:]:
        if BURNER.busy_with(old.name):
            continue
        shutil.rmtree(old, ignore_errors=True)


# ---------------------------------------------------------------- building images

def write_safe_level(p: dict) -> int:
    """How strongly to break up black areas (disc_tools.py writesafe). 0 = plain bytes, 2 = PR #188 level 2,
    3 = level 2 plus large dark areas mixed with ordinary data. 'writeSafe': true means 2. A disc type that hasn't been
    confirmed by a picture burn ('calibrated': false) always gets level 3: first burns on a new media pack must not
    risk the solid-black write failure (Memorex DVD+R M01, 2026-11-11)."""
    if p["kind"] == "cd":
        return 0
    ws = p.get("writeSafe", 0)
    level = 2 if ws is True else int(ws or 0)
    return max(level, 3) if not p.get("calibrated", False) else level


def make_disc_image(image_bytes: bytes, preset_id: str, source_name: str) -> dict:
    cfg, p = find_preset(preset_id)
    cli = Path(cfg["cliPath"])
    if not cli.is_file():
        raise ValueError(f"Disc Image Studio CLI not found at {cli}. See the README for installation.")
    out = output_dir(cfg)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(source_name).stem).strip("-")[:40] or "disc"
    job_id = f"{stem}-{p['kind']}-{uuid.uuid4().hex[:6]}"
    d = out / job_id
    d.mkdir()
    src = d / "disc-source.png"
    src.write_bytes(image_bytes)
    py = cfg.get("pythonWithNumpy") or "python3"
    tools = ROOT_DIR / "disc_tools.py"
    with (d / "generation.log").open("w", encoding="utf-8") as log:
        if p["kind"] == "cd":
            image = d / f"{stem}.wav"
            geo = ["--r0", repr(p["innerRadiusMm"]), "--r1", repr(p["outerRadiusMm"]), "--sectors", str(p["sectors"]),
                   "--usable-sectors", str(p["usableSectors"]), "--velocity", repr(p.get("velocityMmPerSecond", 1200)),
                   "--pitch-linear", repr(p.get("pitchLinear", 0)), "--pitch-quadratic", repr(p.get("pitchQuadratic", 0)),
                   "--pitch-cubic", repr(p.get("pitchCubic", 0))]
            _run([cli, "cd-generate", "--input", src, "--output", image, *geo, "--interleave", "true", "--cue", "true",
                  "--tone-levels", "2", "--tone-dither", "0"], log)
            _run([cli, "cd-preview-track", "--track", image, "--output", d / "encoded-preview.png",
                  "--size", "1600", "--byte-step", "24", *geo], log)
            expected = int(p["usableSectors"]) * 2352 + 44
            preview = "encoded-preview.png"
        else:
            draw = src
            if p.get("warpCsv"):
                draw = d / "disc-source-prerotated.png"
                _run([py, tools, "warp", src, draw, p["warpCsv"], str(p.get("warpSign", 1)), repr(image_radius(p))], log)
            image = d / f"{stem}.iso"
            safe = write_safe_level(p)
            base = d / "encoded.iso" if (safe or p["kind"] == "dvd-dl") else image
            fill = int(p["fillSectors"]) if p["kind"] == "dvd" else int(p["totalSectors"])
            _run([cli, "solve", "--image", draw, "--iso-output", base, "--total-sectors", str(p["totalSectors"]),
                  "--fill-sectors", str(fill), "--inner-radius-mm", repr(p["innerRadiusMm"]),
                  "--outer-radius-mm", repr(p["outerRadiusMm"]), "--channel-bit-nm", repr(p["channelBitLengthNm"]),
                  "--pitch-linear", repr(p["pitchLinear"]), "--pitch-quadratic", repr(p["pitchQuadratic"]),
                  "--pitch-cubic", repr(p["pitchCubic"]), "--tone-dither", "0", "--tone-levels", "2",
                  "--tone-brightness", "0", "--tone-gamma", "false", "--read-compatibility", "true",
                  "--fast-parallelism", "4"], log)
            if safe:
                log.write(f"write-safe level {safe}\n")
                safe_out = d / "write-safe.iso"
                ws_args = [str(safe)]
                if safe >= 3 and p.get("writeSafeKeep"):
                    ws_args += ["64", "0.4", str(int(p["writeSafeKeep"]))]
                    log.write(f"write-safe keep {p['writeSafeKeep']}/4 of black bytes in dark areas\n")
                _run([py, tools, "writesafe", base, safe_out, *ws_args], log)
                base.unlink()
                safe_out.rename(base if p["kind"] == "dvd-dl" else image)
            if p["kind"] == "dvd-dl":
                # Layer 0 is the drawing. Layer 1 reuses the bytes of the DL image that burned and read back
                # cleanly (research/experiments/dvd/dl-corrected-prototype/test-dl.iso, not in git); without that
                # file, seeded random data is used instead (ordinary data, which burns fine but is untested on DL).
                l1 = Path(p.get("layer1Source") or ""); size = int(p["totalSectors"]) * 2048
                with open(base, "rb") as a, open(image, "wb") as o:
                    shutil.copyfileobj(a, o, 16 << 20)
                    if l1.is_file() and l1.stat().st_size >= 2 * size:
                        log.write(f"layer 1: bytes from {l1}\n")
                        with open(l1, "rb") as b:
                            b.seek(size); remaining = size
                            while remaining:
                                chunk = b.read(min(16 << 20, remaining))
                                o.write(chunk); remaining -= len(chunk)
                    else:
                        import random
                        log.write("layer 1: no proven layer-1 file of this size; writing seeded random data\n")
                        rng = random.Random(1); remaining = size
                        while remaining:
                            n = min(16 << 20, remaining); o.write(rng.randbytes(n)); remaining -= n
                base.unlink()
                expected = 2 * size
            else:
                expected = int(p["fillSectors"]) * 2048
            preview = "disc-source.png"
    if image.stat().st_size != expected:
        raise RuntimeError(f"{image.name} is {image.stat().st_size} bytes; expected {expected}.")
    job = {"job_id": job_id, "preset": p, "source_name": source_name, "image": str(image), "preview": preview,
           "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    (d / "disc-job.json").write_text(json.dumps(job, indent=2), encoding="utf-8")
    _prune(out)
    return job


# ---------------------------------------------------------------- the burner

def _sh(cmd: list[str], timeout=120) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=ENV)
        # cdrecord prints Latin-1 characters (e.g. 0xB5 for "micro"), so never decode strictly
        return r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)


class Burner:
    """One burn at a time. State is polled by the page through /api/burn-status."""

    def __init__(self):
        self.lock = threading.Lock()
        self.state = {"state": "idle"}
        self.thread = None

    def busy_with(self, job_id: str) -> bool:
        return self.state.get("job_id") == job_id and self.state.get("state") in ("running", "waiting")

    # -- tools
    def _cdrecord(self) -> str:
        return load_config().get("cdrecord", "cdrecord")

    def release(self):
        """macOS mounts discs with data; while mounted, cdrecord can't open the drive. Unmount (disc stays in)."""
        m = re.search(r"/dev/disk\d+", _sh(["drutil", "status"]))
        if m:
            _sh(["diskutil", "unmountDisk", m.group(0)])
        time.sleep(2)

    def find_device(self) -> str | None:
        cdrecord = self._cdrecord()
        if not shutil.which(cdrecord, path=ENV["PATH"]):
            raise ValueError("The burning tool (cdrecord) is missing. Run Setup Disc Animation Maker.command.")
        for _ in range(4):
            self.release()
            drives = re.findall(
                r"^\s*(\d+,\d+,\d+)[ \t]+[^\r\n]*\b(?:CD-ROM|GX40N|DVDRW|SuperDrive)\b",
                _sh([cdrecord, "-scanbus"]),
                re.I | re.M,
            )
            if len(drives) > 1:
                raise ValueError("More than one optical drive was found. Leave only the burner you want to use connected.")
            if drives:
                return drives[0]
            time.sleep(3)
        return None

    def media(self, dev: str) -> dict:
        self.release()
        minfo = _sh([self._cdrecord(), f"dev={dev}", "-minfo"])
        atip = _sh([self._cdrecord(), f"dev={dev}", "-atip"])
        def grab(pat, text):
            m = re.search(pat, text, re.I | re.M)
            return m.group(1).strip().strip("'") if m else ""
        mtype = grab(r"Mounted media type:\s*(.+)$", minfo) or grab(r"Current:\s*(.+)$", minfo)
        if not mtype and re.search(r"ATIP info from disk", atip, re.I):
            mtype = "CD-RW" if re.search(r"Is erasable", atip) else "CD-R"
        remaining = grab(r"^Remaining writable size:[ \t]*(\d+)", minfo)
        return {"mediaType": mtype, "diskStatus": grab(r"disk status:\s*(\S+)", minfo),
                "manufacturer": grab(r"Manufacturer:\s*(.+)$", atip) or grab(r"Manufacturer ID:\s*(.+)$", atip),
                "mediaCode": grab(r"^Media type:\s*(.+)$", atip),
                "remainingSectors": int(remaining) if remaining else None,
                "noDisc": bool(re.search(r"medium not present|cannot load media|no disk", minfo + atip, re.I))}

    def check(self, job: dict) -> dict:
        p = job["preset"]; want = p["media"]
        dev = self.find_device()
        if not dev:
            return {"ok": False, "message": "The burner wasn't found. Connect a single writable optical drive and check that macOS detects it."}
        m = self.media(dev)
        if m["noDisc"] or not (m["mediaType"] or m["manufacturer"]):
            return {"ok": False, "message": "Couldn't read the disc type. Insert a writable disc, choose Ignore if macOS asks, and check again.", **m}
        reported_type = m["mediaType"].lower().replace("dvd+r dl", "dvd+r/dl")
        expected_type = want["mediaTypePattern"].lower()
        type_ok = reported_type == expected_type or reported_type.startswith(expected_type + " ")
        maker_ok = want["manufacturerContains"].lower() in (m["manufacturer"] or "").lower()
        code_ok = not want.get("mediaCodeContains") or \
            want["mediaCodeContains"].lower() in (m.get("mediaCode") or "").lower()
        blank = m["diskStatus"].lower() == "empty"
        problems = []
        if not type_ok:
            problems.append(f"this disc is {m['mediaType'] or 'unknown'}, not {want['label']}")
        if not maker_ok:
            problems.append(f"its maker code is {m['manufacturer'] or 'unknown'}, expected {want['manufacturerContains']}")
        if maker_ok and not code_ok:
            problems.append(f"its media code is {m.get('mediaCode') or 'unknown'}, expected {want['mediaCodeContains']}")
        if not m["diskStatus"]:
            problems.append("the burner couldn't read whether the disc is blank")
        elif not blank and not want.get("eraseFirst"):
            problems.append("it isn't blank")
        remaining = m.get("remainingSectors")
        if p["kind"] == "cd" and blank and remaining is not None and remaining < p["usableSectors"]:
            problems.append("the track needs an 80-minute CD-R")
        if problems:
            return {"ok": False, "message": "Can't burn: " + "; ".join(problems) + ". The calibration only fits that disc type.", **m}
        return {"ok": True, "device": dev, "blank": blank, "willErase": bool(want.get("eraseFirst") and not blank),
                "minutes": want.get("minutes", 20), **m}

    def start(self, job: dict, *, allow_erase: bool = False) -> dict:
        with self.lock:
            if self.state.get("state") in ("running", "waiting"):
                raise ValueError("A burn is already running.")
            self.state = {"state": "running", "job_id": job["job_id"], "message": "Starting...", "percent": 0,
                          "started": time.time(), "log": []}
            self.thread = threading.Thread(target=self._burn, args=(job,), kwargs={"allow_erase": allow_erase}, daemon=True)
            self.thread.start()
        return self.status()

    def status(self) -> dict:
        s = dict(self.state)
        s["log"] = s.get("log", [])[-12:]
        return s

    def _set(self, **kw):
        self.state.update(kw)

    def _log(self, line: str):
        self.state.setdefault("log", []).append(line.rstrip())

    def _burn(self, job: dict, *, allow_erase: bool = False):
        p = job["preset"]; want = p["media"]; d = Path(job["image"]).parent
        logf = (d / "burn.log").open("a", encoding="utf-8")
        try:
            checked = self.check(job)
            if not checked["ok"]:
                raise RuntimeError(checked["message"])
            dev = checked["device"]
            if checked["willErase"]:
                if not allow_erase:
                    raise RuntimeError("An erase was not confirmed. Check the disc again before burning.")
                drives = re.findall(r"^[ \t]*\d+[ \t]+\S", _sh(["drutil", "list"]), re.M)
                if len(drives) != 1:
                    raise RuntimeError("macOS must detect exactly one burner to erase a DVD-RW.")
                self._set(message="Erasing the disc (about 15-25 minutes)...")
                logf.write("$ drutil -drive 1 erase full\n"); logf.flush()
                r = subprocess.run(["drutil", "-drive", "1", "erase", "full"], stdout=logf, stderr=subprocess.STDOUT, env=ENV)
                if r.returncode != 0:
                    raise RuntimeError("erase failed")
                deadline = time.time() + 900
                while True:  # drutil ejects the disc when it finishes
                    m = self.media(dev)
                    if m["diskStatus"].lower() == "empty":
                        break
                    if time.time() > deadline:
                        raise RuntimeError("the erased disc never came back; reinsert it and burn again")
                    self._set(state="waiting", message="Erase done. If the disc popped out, put it back in (choose Ignore).")
                    time.sleep(5)
                self._set(state="running")
            img = job["image"]
            cmd = [self._cdrecord(), f"dev={dev}", f"speed={want['burnSpeed']}", "-sao"]
            opts = "burnfree" + (f",layerbreak={p['layerBreak']}" if p["kind"] == "dvd-dl" else "")
            cmd += [f"driveropts={opts}", "fs=32m" if p["kind"] == "cd" else "fs=64m", "-v",
                    "-audio" if p["kind"] == "cd" else "-data", img]
            self.release()
            self._set(message="Burning...", percent=0)
            logf.write("$ " + " ".join(cmd) + "\n"); logf.flush()
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ENV)
            buf = b""
            while True:
                ch = proc.stdout.read(256)
                if not ch:
                    break
                logf.write(ch.decode(errors="replace")); logf.flush()
                buf = (buf + ch)[-4096:]
                text = buf.decode(errors="replace").replace("\r", "\n")
                prog = re.findall(r"Track \d+:\s+(\d+) of\s+(\d+) MB written", text)
                if prog:
                    done, total = map(int, prog[-1])
                    self._set(percent=round(100 * done / max(total, 1)), message=f"Burning: {done} of {total} MB")
                if "Fixating" in text:
                    self._set(message="Finalizing...", percent=100)
                for line in text.splitlines()[-3:]:
                    if re.search(r"error|Sense|CHECK CONDITION", line, re.I):
                        self._log(line)
            rc = proc.wait()
            _sh([self._cdrecord(), f"dev={dev}", "-eject"])
            if rc != 0:
                raise RuntimeError(f"cdrecord exit {rc}; see burn.log")
            self._set(state="done", message="Done. The disc was ejected.", percent=100)
        except Exception as e:  # noqa: BLE001
            self._set(state="failed", message=f"Burn failed: {e}")
        finally:
            logf.close()


BURNER = Burner()
