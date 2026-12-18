import math

import pytest
from helpers.gdf_component_creator import GdfTestComponentCreator


def test_rated_current_fb_calculates_from_rating() -> None:
    tline = GdfTestComponentCreator().create_tline()
    tline.rating = 100.0
    tline.rated_current = None

    assert tline.rated_current_fb(110.0) == pytest.approx(100.0 / (math.sqrt(3) * 110.0))


def test_rated_current_fb_prefers_explicit_value() -> None:
    tline = GdfTestComponentCreator().create_tline()
    tline.rated_current = 0.42

    assert tline.rated_current_fb(110.0) == 0.42


def test_rated_current_fb_rejects_invalid_voltage() -> None:
    tline = GdfTestComponentCreator().create_tline()
    tline.rated_current = None

    with pytest.raises(ValueError):
        tline.rated_current_fb(0.0)