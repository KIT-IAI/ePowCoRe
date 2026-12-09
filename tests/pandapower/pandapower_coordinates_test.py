
"""Tests for geographic coordinate handling between pandapower and GDF."""

import json

import pandapower as pp
import pytest

from epowcore.gdf.bus import Bus
from epowcore.gdf.tline import TLine
from epowcore.pandapower.pandapower_converter import PandapowerConverter
from epowcore.pandapower.pandapower_model import PandapowerModel
from epowcore.pandapower.to_gdf.pandapower_extractor import (
    PandapowerExtractor,
)


@pytest.fixture
def geographic_network():
    """Create a small network with known WGS84 coordinates."""

    net = pp.create_empty_network()

    bus1 = pp.create_bus(
        net,
        vn_kv=20.0,
        name="Bus 1",
        geodata=(8.4037, 49.0069),
    )

    bus2 = pp.create_bus(
        net,
        vn_kv=20.0,
        name="Bus 2",
        geodata=(8.4060, 49.0080),
    )

    pp.create_ext_grid(net, bus1)

    pp.create_line_from_parameters(
        net,
        from_bus=bus1,
        to_bus=bus2,
        length_km=1.0,
        r_ohm_per_km=0.1,
        x_ohm_per_km=0.2,
        c_nf_per_km=10.0,
        max_i_ka=0.4,
        name="Line 1",
        geodata=[
            (8.4037, 49.0069),
            (8.4050, 49.0075),
            (8.4060, 49.0080),
        ],
    )

    return net


def test_import_bus_coordinates(geographic_network):
    """Bus coordinates must be converted to latitude-longitude."""

    extractor = PandapowerExtractor(
        geographic_network,
        geodata_is_wgs84=True,
    )

    assert extractor.bus_map[0].coords == (49.0069, 8.4037)
    assert extractor.bus_map[1].coords == (49.0080, 8.4060)


def test_import_line_coordinates(geographic_network):
    """All line route coordinates must be preserved."""

    extractor = PandapowerExtractor(
        geographic_network,
        geodata_is_wgs84=True,
    )

    assert extractor.line_map[0].coords == [
        (49.0069, 8.4037),
        (49.0075, 8.4050),
        (49.0080, 8.4060),
    ]


def test_missing_coordinates():
    """Missing geographic coordinates must remain None."""

    net = pp.create_empty_network()

    bus = pp.create_bus(net, vn_kv=20.0)

    extractor = PandapowerExtractor(
        net,
        geodata_is_wgs84=True,
    )

    assert extractor.bus_map[bus].coords is None


def test_unknown_crs_coordinates(geographic_network):
    """Coordinates with an unknown CRS must not be imported."""

    extractor = PandapowerExtractor(
        geographic_network,
        geodata_is_wgs84=False,
    )

    assert extractor.bus_map[0].coords is None
    assert extractor.line_map[0].coords is None


def test_converter_coordinate_configuration(geographic_network):
    """The converter must forward the coordinate configuration."""

    model = PandapowerModel(network=geographic_network)

    converter = PandapowerConverter(
        geodata_is_wgs84=True,
    )

    core_model = converter.to_gdf(model)

    buses = core_model.type_list(Bus)

    assert any(
        bus.coords == (49.0069, 8.4037)
        for bus in buses
    )


def test_invalid_coordinates():
    """Out-of-range geographic coordinates must not be imported."""

    net = pp.create_empty_network()

    bus = pp.create_bus(
        net,
        vn_kv=20.0,
        geodata=(200.0, 100.0),
    )

    extractor = PandapowerExtractor(
        net,
        geodata_is_wgs84=True,
    )

    assert extractor.bus_map[bus].coords is None


def test_coordinate_roundtrip(geographic_network):
    """Coordinates must survive pandapower-GDF-pandapower conversion."""

    extractor = PandapowerExtractor(
        geographic_network,
        geodata_is_wgs84=True,
    )

    core_model = extractor.get_core_model()

    converter = PandapowerConverter()

    exported = converter.from_gdf(
        core_model,
        name="coordinate-test",
    ).network

    bus = exported.bus.loc[
        exported.bus["name"] == "Bus 1"
    ].iloc[0]

    bus_geo = json.loads(bus["geo"])

    assert bus_geo["type"] == "Point"
    assert bus_geo["coordinates"] == [8.4037, 49.0069]

    line = exported.line.loc[
        exported.line["name"] == "Line 1"
    ].iloc[0]

    line_geo = json.loads(line["geo"])

    assert line_geo["type"] == "LineString"
    assert line_geo["coordinates"] == [
        [8.4037, 49.0069],
        [8.4050, 49.0075],
        [8.4060, 49.0080],
    ]


def test_line_with_center_only(geographic_network):
    """A line center must not be exported as a complete route."""

    extractor = PandapowerExtractor(
        geographic_network,
        geodata_is_wgs84=True,
    )

    core_model = extractor.get_core_model()

    lines = core_model.type_list(TLine)
    lines[0].coords = (49.0069, 8.4037)

    converter = PandapowerConverter()

    exported = converter.from_gdf(
        core_model,
        name="line-center-test",
    ).network

    # Conversion must succeed without inventing route coordinates.
    assert len(exported.line) == 1
    assert exported.line["geo"].isna().all()
