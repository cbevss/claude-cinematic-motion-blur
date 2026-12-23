import subprocess
import sys

import pytest

from conftest import ROOT

SCRIPTS = ["scripts/shutter.py", "scripts/accumulate.py", "scripts/ffmpeg_blur.py",
           "scripts/blender_motion_blur.py", "examples/intermediate/make_subframes.py",
           "examples/intermediate/compare.py", "examples/intermediate/interpolation_limit.py",
           "examples/advanced/contact_sheet.py", "examples/advanced/remotion-temporal/measure.py",
           "examples/advanced/remotion-temporal/sheet.py"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_help(script):
    done = subprocess.run([sys.executable, str(ROOT / script), "--help"], capture_output=True, text=True)
    assert done.returncode == 0 and "usage" in done.stdout.lower()


def test_blender_script_outside_blender():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "blender_motion_blur.py"), "--", "--angle", "90"],
                          capture_output=True, text=True)
    assert done.returncode == 3 and "inside Blender" in done.stderr
