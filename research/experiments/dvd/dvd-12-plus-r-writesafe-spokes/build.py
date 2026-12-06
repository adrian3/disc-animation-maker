"""Build the DVD+R disc 2 image through the app's own engine, into this folder (no pruning of app jobs)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "app"))
import disc_engine
orig = disc_engine.load_config
def cfg():
    c = orig(); c["outputDir"] = str(HERE / "out"); return c
disc_engine.load_config = cfg
job = disc_engine.make_disc_image((HERE / "target.png").read_bytes(), "memorex-dvd+r-cmc-m01", "plus-r-ws-spokes.png")
(HERE / "job.json").write_text(json.dumps(job, indent=2))
print(job["image"])
