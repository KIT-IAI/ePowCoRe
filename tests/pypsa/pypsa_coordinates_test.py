
"""Tests for geographic coordinate handling in PyPSA."""

import pytest

from epowcore.gdf.bus import Bus
from epowcore.gdf.core_model import CoreModel


def test_pypsa_bus_coordinates():
    """Verify that longitude maps to x and latitude maps to y."""

    pytest.importorskip("pypsa")

    from epowcore.pypsa.pypsa_convert import PyPSAConverter

    model = CoreModel(
        base_frequency=50.0,
        base_mva=100.0,
        name="Coordinate Test",
    )

    bus = Bus(
        uid=1,
        name="Test Bus",
        nominal_voltage=20.0,
        lf_bus_type="PQ",
        coords=(49.0069, 8.4037),
    )

    model.add_component(bus)

    converter = PyPSAConverter()

    exported = converter.from_gdf(
        core_model=model,
        name="Coordinate Test",
    )

    assert len(exported.buses) == 1

    exported_bus = exported.buses.iloc[0]

    assert exported_bus["x"] == pytest.approx(8.4037)
    assert exported_bus["y"] == pytest.approx(49.0069)
