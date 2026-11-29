"""Publish the rendered featured film, poster, animated excerpt and operator exposures."""
import argparse
import json
import shutil
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from make_work_scene import FPS, WEB, captions, timing, update_film


def ffmpeg(*arguments):
    run(["ffmpeg", "-y", "-loglevel", "error", "-filter_complex_threads", "2",
         *map(str, arguments)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    metadata = WEB / "data/featured-run.json"
    featured = json.loads(metadata.read_text())
    record = json.loads((WEB / featured["run_url"]).read_text())
    run_id = record["run_id"]
    if (args.directory / "run-id.txt").read_text() != run_id:
        raise ValueError("rendered frames and featured run differ")

    times, moments = timing(record)
    ticks = round(times[-1] * FPS) + FPS
    views = args.directory / "operator-view"
    film = args.directory / "film"
    for directory, numbers in [(views, [f["frame_id"] for f in record["frames"]]), (film, range(ticks))]:
        expected = {f"{number:05d}.jpg" for number in numbers}
        if {p.name for p in directory.glob("*.jpg")} != expected:
            raise ValueError(f"incomplete still sequence in {directory}")

    pages = {page: update_film(page.read_text(), moments, run_id, studio=True)
             for page in [WEB / "index.html", WEB / "evidence.html"]}
    media = WEB / "media"
    with TemporaryDirectory(dir=media) as temp:
        stage = Path(temp)
        mp4 = stage / "picking-recovery.mp4"
        ffmpeg("-framerate", FPS, "-i", film / "%05d.jpg", "-c:v", "libx264",
               "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4)
        ffmpeg("-ss", moments["seal"], "-t", 10, "-i", mp4, "-filter_complex",
               "fps=8,scale=512:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=bayer",
               "-loop", "0", stage / "picking-transport.gif")
        shutil.copyfile(args.directory / "poster.jpg", stage / "picking-recovery.jpg")
        (stage / "picking-recovery.ko.vtt").write_text(captions(moments, ticks / FPS))
        for asset in stage.iterdir():
            asset.replace(media / asset.name)

    operator_dir = media / "operator-view"
    operator_dir.mkdir(exist_ok=True)
    for image in views.glob("*.jpg"):
        shutil.copyfile(image, operator_dir / image.name)
    featured["operator_view"] = "media/operator-view/"
    metadata.write_text(json.dumps(featured, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for page, markup in pages.items():
        page.write_text(markup, encoding="utf-8")
    print(f"Published {ticks / FPS:.2f} seconds and {len(record['frames'])} operator stills")


if __name__ == "__main__":
    main()
