"""Blender Cycles film and synchronized operator stills, driven by verified world transforms.

    PYTHONPATH=src python scripts/export_studio_motion.py /tmp/motion.json
    blender -b -t 4 --python-exit-code 1 -P scripts/render_studio_replay.py -- /tmp/motion.json /tmp/studio
    python scripts/encode_studio_replay.py /tmp/studio

Requires Blender 4.3 with Open Image Denoise, or the official bpy 4.3.0 wheel
under Python 3.11. With the wheel, invoke this script with python and retain --.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from pickloop_studio_model import build_cell, material

WEB = SCRIPTS.parent / "web"
FPS = 20
# Camera positions are in the shared MuJoCo world frame, looking across the pick path.
WIDE = ((1.06, -1.31, .95), (.25, -.015, .31), 33)
OPENING = ((-.53, -1.55, 1.01), (.24, -.035, .32), 39)
CONTACT = ((.92, -.43, .27), (.378, -.171, .142), 60)
TRANSFER = ((1.37, -.31, .64), (.36, .018, .246), 53)
PLACE = ((.97, -.045, .46), (.38, .215, .16), 58)


def aim(obj, where):
    obj.rotation_euler = (Vector(where) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, pos, target, watts, color, width, height):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.color, data.shape = watts, color, "RECTANGLE"
    data.size, data.size_y = width, height
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = pos
    aim(obj, target)


def setup(width, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoising_quality = "BALANCED"
    scene.cycles.denoising_prefilter = "FAST"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.use_persistent_data = True
    scene.render.resolution_x, scene.render.resolution_y = width, width * 9 // 16
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 93
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -.40
    scene.world = bpy.data.worlds.new("Studio ambient")
    scene.world.use_nodes = True
    world = scene.world.node_tree.nodes["Background"]
    world.inputs[0].default_value = (.21, .24, .28, 1)
    world.inputs[1].default_value = .30
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -.421))
    bpy.context.object.data.materials.append(material("Charcoal cyclorama", (.025, .03, .035), 0, .58))
    roots = build_cell()
    area("Key softbox", (.44, -.68, 1.55), (.22, -.12, .21), 62, (1, .91, .81), 1.1, .72)
    area("Overhead strip", (-.40, .65, 1.27), (.21, 0, .28), 78, (.84, .91, 1), .95, .31)
    area("Front bounce", (1.10, .35, .57), (.32, -.1, .22), 13, (.88, .93, 1), .65, .84)
    camera_data = bpy.data.cameras.new("Operator optics")
    camera_data.clip_start = .01
    camera = bpy.data.objects.new("Operator camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return scene, roots


def film_camera(t, pose):
    if t < 2.00:
        return OPENING
    if 2.00 <= t < 5.60 or 10.25 <= t < 13.6:
        travel = max(0, pose["parcel_a"][2] - .085)
        eye, target, lens = CONTACT
        return ((*eye[:2], eye[2] + travel), (*target[:2], target[2] + travel), lens)
    if 13.6 <= t < 17.15:
        return TRANSFER
    if 17.15 <= t < 20.20:
        return PLACE
    return WIDE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("motion", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--samples", type=int, default=4)
    probe = parser.add_mutually_exclusive_group()
    probe.add_argument("--preview", action="store_true")
    probe.add_argument("--poster-only", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    motion = json.loads(args.motion.read_text())
    featured = json.loads((WEB / "data/featured-run.json").read_text())
    if motion["run_id"] != featured["run_id"]:
        raise ValueError("motion export and featured run differ")
    record = json.loads((WEB / featured["run_url"]).read_text())
    poses = {row["time"]: row["bodies"] for row in motion["samples"]}
    scene, roots = setup(args.width, args.samples)
    cache = {}
    for name in ("operator-view", "film"):
        (args.output / name).mkdir(parents=True, exist_ok=True)

    def render(stamp, shot, path):
        pose = poses[stamp]
        # Static holds reuse images when transforms agree below a micrometre.
        key = (shot, tuple(round(v, 6) for body in pose.values() for v in body))
        if key in cache:
            shutil.copyfile(cache[key], path)
            return
        world = {name: Matrix.LocRotScale(Vector(values[:3]), Quaternion(values[3:]), None)
                 for name, values in pose.items()}
        by_object = {roots[name]: matrix for name, matrix in world.items()}
        for name, matrix in world.items():
            obj = roots[name]
            obj.matrix_basis = by_object[obj.parent].inverted() @ matrix if obj.parent in by_object else matrix
        camera = scene.camera
        camera.location, target, camera.data.lens = shot
        aim(camera, target)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        cache[key] = path

    start = record["frames"][0]["sim_time"]
    if args.preview:
        for tick in (0, 69, 268, 320, 365):
            t = tick / FPS
            stamp = round(start + t, 6)
            render(stamp, film_camera(t, poses[stamp]), args.output / f"preview-{tick}.jpg")
        return
    if not args.poster_only:
        for frame in record["frames"]:
            render(frame["sim_time"], WIDE, args.output / "operator-view" / f"{frame['frame_id']:05d}.jpg")
        length = round(record["sim_duration_s"] * FPS)
        for tick in range(length + FPS):
            t = min(length, tick) / FPS
            stamp = round(start + t, 6)
            render(stamp, film_camera(t, poses[stamp]), args.output / "film" / f"{tick:05d}.jpg")
    lift = next(e["sim_time"] for e in record["events"]
                if (e["event"], e["state"], e["attempt"]) == ("STATE_ENTER", "LIFT", 2))
    elapsed = round((lift - start + 1.5) * FPS) / FPS
    stamp = round(start + elapsed, 6)
    cache.clear()
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.cycles.samples = 24
    scene.cycles.denoising_quality = "HIGH"
    # Frame the complete arm and its load at the recorded lift.
    render(stamp, ((-.52, -1.47, .91), (.22, -.13, .36), 40), args.output / "poster.jpg")
    if not args.poster_only:
        (args.output / "run-id.txt").write_text(motion["run_id"])


if __name__ == "__main__":
    main()
