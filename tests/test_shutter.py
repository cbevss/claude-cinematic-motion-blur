import json
import math

import pytest

import shutter
from conftest import ROOT


def test_180_degrees_at_24_fps_is_a_48th():
    assert shutter.exposure_seconds(24, 180) == pytest.approx(1 / 48)
    assert shutter.angle_from_exposure(24, 1 / 48) == pytest.approx(180)
    assert shutter.angle_from_exposure(24, 1 / 50) == pytest.approx(172.8)
    assert shutter.blender_shutter(180) == 0.5


def test_blur_length_and_samples():
    assert shutter.blur_px(96, 180) == 48
    assert shutter.blur_px(-96, 90) == 24
    assert shutter.samples_for(48) == 48
    assert shutter.samples_for(48, max_gap_px=2) == 24
    assert shutter.samples_for(0) == 1


def test_stops_against_180():
    assert shutter.exposure_stops(90) == pytest.approx(-1)
    assert shutter.exposure_stops(360) == pytest.approx(1)


def test_match_angle():
    assert shutter.match_angle(30, 60) == pytest.approx(180)


def test_pan_known_values():
    result = shutter.pan(24, 1920, 35, 36, 90, 4)
    focal = 1920 * 35 / 36
    assert result["px_per_frame_centre"] == pytest.approx(focal * math.radians(22.5) / 24)
    assert result["horizontal_fov_deg"] == pytest.approx(54.432, abs=0.01)
    assert result["judder_risk"] is True
    slow = shutter.pan(24, 1920, 35, 36, 54.432, 7.5)
    assert slow["judder_risk"] is False
    assert shutter.pan(48, 1920, 35, 36, 54.432, 4)["judder_risk"] is False  # same px per frame as 8 s at 24


@pytest.mark.parametrize("deg, blades, reading", [
    (30, 3, "true direction"), (90, 3, "appears to run backwards"),
    (120, 3, "appears frozen"), (150, 3, "appears slower than it is"), (60, 3, "direction ambiguous"),
])
def test_wagon_wheel(deg, blades, reading):
    rpm = deg * 24 / 6
    assert shutter.rotate(24, rpm, blades=blades)["reading"] == reading


def test_chord_sag_gives_segments():
    # sag = r(1 - cos(sweep / 2n)) must not exceed the tolerance
    n = shutter.segments_for_arc(200, 180, 0.5)
    assert 200 * (1 - math.cos(math.radians(180) / (2 * n))) <= 0.5
    assert 200 * (1 - math.cos(math.radians(180) / (2 * (n - 1)))) > 0.5


def test_cycles_steps_are_powers_of_two_segments():
    assert [shutter.cycles_motion_steps(n) for n in (1, 2, 3, 4, 5, 8, 9, 1000)] == [1, 1, 2, 2, 3, 3, 4, 7]


def test_own_axis_rotation_needs_segments_under_180_degrees():
    data = shutter.rotate(24, 1920, angle=360, radius_px=100)  # 480 degrees per exposure
    assert data["cycles_steps_spinning_on_own_origin"] == 2


def test_flicker_free_angles():
    fifty = [row["angle"] for row in shutter.flicker_free_angles(24, 50)]
    sixty = [row["angle"] for row in shutter.flicker_free_angles(24, 60)]
    assert 172.8 in fifty and 86.4 in fifty
    assert sixty[:2] == [72.0, 144.0]


def test_shot_list_template():
    rows = shutter.batch(json.loads((ROOT / "templates" / "shot-list.json").read_text(encoding="utf-8")))
    by_id = {r["id"]: r for r in rows}
    assert by_id["030-lifestyle-pan"]["flags"]
    assert by_id["040-price-title-slide"]["blur_px"] == 15
    assert not by_id["010-hero-orbit"]["flags"]


def test_bad_input_exit_code(capsys):
    assert shutter.main(["calc", "--fps", "0"]) == 2
    assert "fps" in capsys.readouterr().err
