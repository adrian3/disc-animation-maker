"""Check the disc with the app's burn check, then burn disc 3 (random control) with the app's Burner (blocking). Pass --check-only to stop after the check."""
import json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "app"))
import disc_engine
job = json.loads((HERE / "job.json").read_text())
c = disc_engine.BURNER.check(job)
print(json.dumps(c), flush=True)
if not c.get("ok") or "--check-only" in sys.argv:
    sys.exit(0 if c.get("ok") else 1)
B = disc_engine.BURNER
B.state = {"state": "running", "job_id": job["job_id"], "message": "Starting...", "percent": 0, "started": time.time(), "log": []}
B._burn(job)
print(json.dumps(B.status()), flush=True)
