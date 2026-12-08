
"""Tests for geographic coordinate handling in PowerFactory."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from epowcore.power_factory.from_gdf.components import generators
from epowcore.power_factory.utils import get_coords


@pytest.mark.parametrize(
    "coords, expected_lat, expected_lon",
    [
        ((49.0069, 8.4037), 49.0069, 8.4037),
        (None, 0.0, 0.0),
    ],
)
def test_static_generator_coordinates(
    monkeypatch,
    coords,
    expected_lat,
    expected_lon,
):
    """Verify geographic coordinate assignment for static generators."""

    gen = Mock(spec=generators.StaticGenerator)

    gen.name = "Test Generator"
    gen.coords = coords
    gen.rated_apparent_power = 1.0
    gen.rated_active_power = 0.8
    gen.reactive_power = 0.2
    gen.voltage_set_point = 1.0
    gen.p_min = 0.0
    gen.p_max = 1.0
    gen.q_min = -0.5
    gen.q_max = 0.5

    gdf_bus = SimpleNamespace(
        name="Test Bus",
        lf_bus_type="PQ",
    )

    pf_bus = Mock()
    pf_cubicle = Mock()

    pf_gen = Mock()
    pf_gen.GPSlat = 0.0
    pf_gen.GPSlon = 0.0

    exporter = Mock()
    exporter.pf_grid.CreateObject.return_value = pf_gen

    monkeypatch.setattr(
        generators,
        "get_connected_bus",
        lambda **kwargs: gdf_bus,
    )

    monkeypatch.setattr(
        generators,
        "get_pf_grid_component",
        lambda *args, **kwargs: pf_bus,
    )

    monkeypatch.setattr(
        generators,
        "add_cubicle_to_bus",
        lambda *args, **kwargs: pf_cubicle,
    )

    result = generators.create_static_generator(
        exporter,
        gen,
    )

    assert result is True

    assert pf_gen.GPSlat == pytest.approx(expected_lat)
    assert pf_gen.GPSlon == pytest.approx(expected_lon)


def test_get_coords_line_route():
    """Verify the current latitude-first route mapping."""

    line = SimpleNamespace(
        GPScoords=[
            [49.0069, 8.4037],
            [49.0075, 8.4050],
            [49.0080, 8.4060],
        ]
    )

    assert get_coords(line) == [
        (49.0069, 8.4037),
        (49.0075, 8.4050),
        (49.0080, 8.4060),
    ]


def test_get_coords_empty_line_route():
    """An empty route must return None."""

    line = SimpleNamespace(GPScoords=[])

    assert get_coords(line) is None


@pytest.mark.parametrize(
    "coords, expected",
    [
        (None, None),
        ((49.0069, 8.4037), None),
        ([], None),
        ([(49.0069, 8.4037)], None),
        (
            [
                (49.0069, 8.4037),
                (49.0075, 8.4050),
                (49.0080, 8.4060),
            ],
            [
                [49.0069, 8.4037],
                [49.0075, 8.4050],
                [49.0080, 8.4060],
            ],
        ),
    ],
)
def test_powerfactory_line_coordinates(
    monkeypatch, coords, expected
):
    """Verify that only complete geographic routes are exported."""

    from epowcore.power_factory.from_gdf.components import line

    tline = SimpleNamespace(
        name="Test Line",
        coords=coords,
        r1=0.1,
        x1=0.2,
        b1=0.0,
        r0=None,
        x0=None,
        b0=None,
        rating=10.0,
        parallel_lines=1,
        length=1.0,
    )

    from_bus = SimpleNamespace(name="Bus A")
    to_bus = SimpleNamespace(name="Bus B")

    pf_bus = Mock()
    pf_bus.GetAttribute.return_value = 20.0

    pf_line = Mock()
    pf_line.GPScoords = None

    exporter = Mock()

    exporter.core_model.get_neighbors.side_effect = [
        [from_bus],
        [to_bus],
    ]

    exporter.pf_grid.CreateObject.return_value = pf_line

    exporter.pf_type_library.GetFullName.return_value = (
        "Type Library"
    )

    monkeypatch.setattr(
        line,
        "get_pf_grid_component",
        lambda *args, **kwargs: pf_bus,
    )

    monkeypatch.setattr(
        line,
        "add_cubicle_to_bus",
        lambda *args, **kwargs: Mock(),
    )

    assert line.create_line(exporter, tline) is True
    assert pf_line.GPScoords == expected
