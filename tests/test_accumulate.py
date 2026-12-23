import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import accumulate
import ffmpeg_blur
from conftest import FFMPEG


def bar_sequence(folder, frames=4, n=8, step=2):
    """A 4 px white bar moving `step` px per sub-frame."""
    folder.mkdir()
    for k in range(frames * n):
        image = np.zeros((8, 96, 3), dtype=np.uint8)
        image[:, 8 + k * step: 12 + k * step] = 255
        Image.fromarray(image).save(folder / f"{k:05d}.png")


def test_sample_count_and_offsets():
    assert accumulate.shutter_samples(16, 180) == 8
    assert accumulate.shutter_samples(16, 0) == 1
    assert accumulate.shutter_samples(16, 360) == 16
    assert accumulate.first_offset(8, "start") == 0
    assert accumulate.first_offset(8, "center") == -4
    assert accumulate.first_offset(8, "end") == -7


def test_weights_are_normalised_and_symmetric():
    for curve in accumulate.CURVES:
        weights = accumulate.window_weights(9, curve)
        assert sum(weights) == pytest.approx(1)
        assert weights == pytest.approx(weights[::-1])


def test_linear_average_of_black_and_white():
    black = np.zeros((1, 1, 3), dtype=np.uint8)
    white = np.full((1, 1, 3), 255, dtype=np.uint8)
    assert accumulate.average([black, white], [0.5, 0.5])[0, 0, 0] == 188
    assert accumulate.average([black, white], [0.5, 0.5], "encoded")[0, 0, 0] == 128


def test_premultiplied_alpha_keeps_colour():
    red = np.array([[[255, 0, 0, 255]]], dtype=np.uint8)
    clear_green = np.array([[[0, 255, 0, 0]]], dtype=np.uint8)
    out = accumulate.average([red, clear_green], [0.5, 0.5])[0, 0]
    assert list(out) == [255, 0, 0, 128]


def test_blur_extent(tmp_path):
    bar_sequence(tmp_path / "sub")
    report = accumulate.run(tmp_path / "sub", tmp_path / "out", 8, 180, "start")
    assert report["samples"] == 4 and report["output_frames"] == 4
    row = np.asarray(Image.open(tmp_path / "out" / "frame_0001.png"))[4, :, 0]
    lit = np.nonzero(row)[0]
    assert (lit[0], lit[-1]) == (8 + 16, 8 + 16 + 3 * 2 + 3)


def test_unpadded_names_sort_by_number(tmp_path):
    names = [Path(f"f{i}.png") for i in (10, 2, 1)]
    assert [p.name for p in sorted(names, key=accumulate.natural_key)] == ["f1.png", "f2.png", "f10.png"]


def test_too_few_images(tmp_path):
    (tmp_path / "sub").mkdir()
    with pytest.raises(ValueError):
        accumulate.run(tmp_path / "sub", tmp_path / "out", 8, 180)


def command(*extra):
    return ffmpeg_blur.build(ffmpeg_blur.build_parser().parse_args(list(extra)))


def test_select_picks_one_frame_per_group():
    chain = ffmpeg_blur.mix_chain(16, 180, "start")
    assert "tmix=frames=8:weights='1 1 1 1 1 1 1 1'" in chain
    assert "select='gte(n\\,7)*not(mod(n-7\\,16))'" in chain


def test_interpolate_pads_and_interpolates():
    argv = command("interpolate", "--input", "a.mp4", "--output", "b.mp4", "--fps", "30000/1001",
                   "--subframes", "8", "--search-param", "64")
    chain = argv[argv.index("-vf") + 1]
    assert chain.startswith("tpad=stop=1:stop_mode=clone,minterpolate=fps=240000/1001:mi_mode=mci")
    assert "search_param=64" in chain


@pytest.mark.skipif(FFMPEG is None, reason="ffmpeg not found")
@pytest.mark.parametrize("position, angle", [("start", 180), ("center", 180), ("end", 180), ("start", 360),
                                             ("center", 540)])
def test_tmix_matches_numpy(tmp_path, position, angle):
    bar_sequence(tmp_path / "sub")
    accumulate.run(tmp_path / "sub", tmp_path / "np", 8, angle, position)
    (tmp_path / "ff").mkdir()
    subprocess.run(command("accumulate", "--input", str(tmp_path / "sub" / "%05d.png"), "--output",
                           str(tmp_path / "ff" / "%04d.png"), "--fps", "24", "--subframes", "8", "--angle",
                           str(angle), "--position", position, "--frames", "4", "--ffmpeg", FFMPEG),
                   check=True, stdin=subprocess.DEVNULL)
    for f in range(4):
        a = np.asarray(Image.open(tmp_path / "np" / f"frame_{f:04d}.png"), dtype=int)
        b = np.asarray(Image.open(tmp_path / "ff" / f"{f:04d}.png").convert("RGB"), dtype=int)
        assert np.abs(a - b).max() <= 2


@pytest.mark.skipif(FFMPEG is None, reason="ffmpeg not found")
@pytest.mark.parametrize("position", ["start", "center", "end"])
def test_interpolate_keeps_every_frame(tmp_path, position):
    bar_sequence(tmp_path / "src", frames=6, n=1, step=8)
    (tmp_path / "out").mkdir()
    subprocess.run(command("interpolate", "--input", str(tmp_path / "src" / "%05d.png"), "--output",
                           str(tmp_path / "out" / "%04d.png"), "--fps", "25", "--subframes", "4",
                           "--mi-mode", "blend", "--position", position, "--ffmpeg", FFMPEG), check=True, stdin=subprocess.DEVNULL)
    assert len(list((tmp_path / "out").glob("*.png"))) == 6


@pytest.mark.skipif(FFMPEG is None or shutil.which("ffprobe") is None, reason="ffmpeg or ffprobe not found")
def test_untagged_hd_keeps_its_colour_and_output_is_tagged(tmp_path):
    source, blurred, still = (str(tmp_path / n) for n in ("in.mp4", "out.mp4", "still.png"))
    quiet = [FFMPEG, "-v", "error", "-y"]
    subprocess.run([*quiet, "-f", "lavfi", "-i", "color=0xC83214:s=1280x720:r=24:d=0.25", "-vf",
                    "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=unknown",
                    "-c:v", "libx264", "-crf", "5", source], check=True, stdin=subprocess.DEVNULL)
    assert ffmpeg_blur.main(["interpolate", "--input", source, "--output", blurred, "--fps", "24", "--subframes",
                             "2", "--mi-mode", "blend", "--ffmpeg", FFMPEG, "--run"]) == 0
    tags = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                           "stream=color_space,color_transfer,color_primaries", "-of", "csv=p=0", blurred],
                          capture_output=True, text=True).stdout.strip()
    assert tags == "bt709,bt709,bt709"
    subprocess.run([*quiet, "-i", blurred, "-frames:v", "1", still], check=True, stdin=subprocess.DEVNULL)
    pixel = np.asarray(Image.open(still).convert("RGB"), dtype=int)[360, 640]
    assert np.abs(pixel - [200, 50, 20]).max() <= 4
