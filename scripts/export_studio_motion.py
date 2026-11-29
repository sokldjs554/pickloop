"""Replay the featured condition and export verified MuJoCo poses for the studio cameras."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from pickloop.engine import Controller, run_job

WEB = Path(__file__).resolve().parents[1] / "web"
BODY_NAMES = ("shoulder", "elbow", "slide", "tool", "lift_stage", "parcel_a", "parcel_b", "parcel_u")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = json.loads((WEB / "data/featured-run.json").read_text())
    record = json.loads((WEB / source["run_url"]).read_text())
    frames = record["frames"]
    start = frames[0]["sim_time"]
    # Film samples align to simulation ticks. Include every original monitor exposure too.
    timestamps = {round(start + tick / 20, 6) for tick in range(round(record["sim_duration_s"] * 20) + 1)}
    timestamps.update(frame["sim_time"] for frame in frames)
    samples = {}
    on_step = Controller.on_step

    def sample(cell):
        stamp = round(cell.sim_time, 6)
        if stamp in timestamps and stamp not in samples:
            bodies = {}
            for name in BODY_NAMES:
                body = cell.data.body(name)
                bodies[name] = [*body.xpos.tolist(), *body.xquat.tolist()]
            samples[stamp] = dict(time=stamp, bodies=bodies, joints=cell.joints.tolist(),
                                  tcp=cell.tcp.tolist(), attached=cell.attached is not None)

    def step(controller, cell):
        sample(cell)
        on_step(controller, cell)

    def capture(controller, force=False):
        sample(controller.cell)

    with TemporaryDirectory() as jobs, patch.object(Controller, "on_step", step), patch.object(Controller, "capture", capture):
        result = run_job(**{key: record[key] for key in ("seed", "fault", "policy", "condition", "sku")},
                         out_dir=jobs, record=False)
        replay = json.loads((Path(jobs) / result["run_id"] / "run.json").read_text())
    def timeline(run):
        return [(e["event"], e["state"], e["attempt"], round(e["sim_time"], 6)) for e in run["events"]]
    if timeline(replay) != timeline(record):
        raise ValueError("replay and archive event timelines differ")
    if not result["success"] or set(samples) != timestamps:
        raise ValueError("replay did not cover the complete successful run")
    for f in frames:
        sample_row = samples[f["sim_time"]]
        for key in ("tcp", "joints"):
            np.testing.assert_allclose(sample_row[key], f[key], rtol=0, atol=1e-8)
        if sample_row["attached"] != f["attached"]:
            raise ValueError(f"attachment mismatch at {f['sim_time']}")
    for body, truth in zip(BODY_NAMES[-3:], record["final_truth"]["objects"]):
        np.testing.assert_allclose(samples[max(samples)]["bodies"][body][:3], truth["position"], rtol=0, atol=1e-8)
    args.output.write_text(json.dumps(dict(run_id=record["run_id"], samples=[samples[t] for t in sorted(samples)])))
    print(f"Verified {len(frames)} archived exposures, {len(samples)} unique physical samples")


if __name__ == "__main__":
    main()
