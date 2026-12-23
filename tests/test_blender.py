"""Pure planning logic, then measurements in Blender when a Blender command is available.

Set BLENDER_CMD to a command (for example a wrapper script) or put blender on PATH.
"""
import json
import os
import shlex
import shutil
import subprocess

import pytest

import blender_motion_blur as mb
from conftest import ROOT


def blender_command():
    if os.environ.get("BLENDER_CMD"):
        return shlex.split(os.environ["BLENDER_CMD"])
    found = shutil.which("blender")
    return [found, "-b", "-t", "4"] if found else None


def test_shutter_window_positions():
    assert mb.shutter_window(10, 180, "START") == (10, 10.5)
    assert mb.shutter_window(10, 180, "CENTER") == (9.75, 10.25)
    assert mb.shutter_window(10, 180, "END") == (9.5, 10)


def test_key_indices_and_path_length():
    assert mb.key_indices(4) == [0, 64, 128, 192, 256]
    assert mb.path_length([(0, 0), (3, 4), (3, 4)]) == 5


def test_fewest_steps():
    errors = {1: 30.0, 2: 3.0, 3: 0.4, 4: 0.1}
    assert mb.fewest_steps(range(1, 5), errors.__getitem__, 0.5) == (3, 0.4)
    assert mb.fewest_steps(range(1, 3), errors.__getitem__, 0.5) == (2, 3.0)


def test_presets_resolve():
    presets = json.loads((ROOT / "templates" / "motion-blur-presets.json").read_text(encoding="utf-8"))
    for name, preset in presets.items():
        args = mb.build_parser().parse_args(["--preset", name])
        assert mb.resolve_shutter(args) == (preset["angle"], preset["position"])
        assert preset["position"] in mb.POSITIONS and 0 < preset["angle"] <= 360


@pytest.mark.skipif(blender_command() is None, reason="Blender not found")
def test_in_blender(tmp_path):
    done = subprocess.run(
        [*blender_command(), "--factory-startup", "--python-exit-code", "1", "--python",
         str(ROOT / "tests" / "blender_checks.py"), "--", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    line = next(x for x in done.stdout.splitlines() if x.startswith("CHECKS "))
    r = json.loads(line[7:])
    # 50 px square moving 100 px per frame: extent is 50 + 100 * shutter, centred by Position
    assert r["center"]["extent"] == pytest.approx(100, abs=3)
    assert r["center"]["centroid"] == pytest.approx(0, abs=1)
    assert r["start"]["centroid"] == pytest.approx(25, abs=1)
    assert r["end"]["centroid"] == pytest.approx(-25, abs=1)
    # orbit of radius 200 px over 180 degrees: two chords average 0.81 r, eight average 0.99 r
    assert r["orbit_1"] == pytest.approx(162, abs=5)
    assert r["orbit_3"] == pytest.approx(197.5, abs=3)
    assert r["audit_orbit_steps"] == 3
    # an orbiting camera has its own motion steps: same geometry, same chords
    assert r["camera_orbit_1"] == pytest.approx(162, abs=5)
    assert r["camera_orbit_3"] == pytest.approx(197.5, abs=3)
    assert r["audit_camera"] == [3, 1]
    assert r["audit_keeps_camera"] and r["audit_keeps_higher_steps"]
    assert r["instance_steps"] == 3
    assert r["orbit_instance"] == pytest.approx(197.5, abs=3)
    assert r["vector_pass_max_with_blur"] == 0
    assert r["vector_pass_max_without_blur"] == pytest.approx(100, abs=1)
    assert r["vector_blur_extent_fps24"] == r["vector_blur_extent_fps48"]
    assert r["vector_blur_extent_fps24"] == pytest.approx(100, abs=3)
