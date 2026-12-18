
"""Tests for GDF JSON Schema validation."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from epowcore.generic.constants import GDF_VERSION


ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "epowcore" / "gdf" / "schemas"
MODEL_DIR = ROOT / "tests" / "models" / "gdf"

SCHEMA_FILES = [
    "component.schema.json",
    "connection.schema.json",
    "gdf.schema.json",
    "bus.schema.json",
    "tline.schema.json",
    "port.schema.json",
]


@pytest.fixture(scope="module")
def schema_validators():
    """Load all schemas and resolve references locally."""

    schemas = {}
    registry = Registry()

    for filename in SCHEMA_FILES:
        path = SCHEMA_DIR / filename
        schema = json.loads(
            path.read_text(encoding="utf-8-sig")
        )

        Draft202012Validator.check_schema(schema)

        schemas[filename] = schema

        registry = registry.with_resource(
            schema["$id"],
            Resource.from_contents(schema),
        )

    return {
        name: Draft202012Validator(
            schema,
            registry=registry,
        )
        for name, schema in schemas.items()
    }


@pytest.mark.parametrize("filename", SCHEMA_FILES)
def test_schema_definition(filename):
    """Every schema must conform to JSON Schema Draft 2020-12."""

    schema = json.loads(
        (SCHEMA_DIR / filename).read_text(
            encoding="utf-8-sig"
        )
    )

    Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize(
    "filename",
    [
        "IEEE39-flat_gdf.json",
        "IEEE399_gdf.json",
        "IEEE39_gdf.json",
        "IEEE9_pf_gdf.json",
    ],
)
def test_current_gdf_models(filename, schema_validators):
    """Existing GDF version 1 files must pass validation."""

    data = json.loads(
        (MODEL_DIR / filename).read_text(
            encoding="utf-8-sig"
        )
    )

    schema_validators["gdf.schema.json"].validate(data)


@pytest.mark.parametrize(
    "filename",
    [
        "IEEE9_gdf.json",
        "minimal_gdf.json",
    ],
)
def test_legacy_gdf_models(filename, schema_validators):
    """Legacy unversioned GDF files must be rejected."""

    data = json.loads(
        (MODEL_DIR / filename).read_text(
            encoding="utf-8-sig"
        )
    )

    errors = list(
        schema_validators["gdf.schema.json"].iter_errors(data)
    )

    assert "version" not in data
    assert errors

    assert any(
        error.validator == "required"
        and not error.absolute_path
        and "version" in error.message
        for error in errors
    )


@pytest.mark.parametrize(
    "coords",
    [
        None,
        [49.0069, 8.4037],
        [
            [49.0069, 8.4037],
            [49.0080, 8.4060],
        ],
    ],
)
def test_valid_coordinates(coords, schema_validators):
    component = {
        "uid": 0,
        "name": "Test Component",
        "coords": coords,
    }

    schema_validators["component.schema.json"].validate(
        component
    )


@pytest.mark.parametrize(
    "coords",
    [
        "invalid",
        [49.0069],
        [49.0069, 8.4037, 100],
        ["latitude", "longitude"],
        [[49.0069, 8.4037], [49.0080]],
    ],
)
def test_invalid_coordinates(coords, schema_validators):
    component = {
        "uid": 0,
        "name": "Test Component",
        "coords": coords,
    }

    assert not schema_validators[
        "component.schema.json"
    ].is_valid(component)


@pytest.mark.parametrize(
    "component",
    [
        {"name": "Missing UID"},
        {"uid": 1},
        {"uid": "1", "name": "Invalid UID"},
        {"uid": -1, "name": "Negative UID"},
        {"uid": 1, "name": 123},
    ],
)
def test_invalid_components(component, schema_validators):
    assert not schema_validators[
        "component.schema.json"
    ].is_valid(component)


def test_valid_bus(schema_validators):
    bus = {
        "uid": 0,
        "name": "Bus A",
        "lf_bus_type": "SL",
        "nominal_voltage": 20.0,
        "bus_type": "BUSBAR",
    }

    schema_validators["bus.schema.json"].validate(bus)


@pytest.mark.parametrize(
    "bus_type",
    ["SLACK", "UNKNOWN", 123, None],
)
def test_invalid_bus_type(bus_type, schema_validators):
    bus = {
        "uid": 0,
        "name": "Bus A",
        "lf_bus_type": bus_type,
    }

    assert not schema_validators[
        "bus.schema.json"
    ].is_valid(bus)


def test_valid_transmission_line(schema_validators):
    line = {
        "uid": 1,
        "name": "Line A",
        "r1": 0.1,
        "x1": 0.2,
        "b1": 0.0,
        "rating": 10.0,
    }

    schema_validators["tline.schema.json"].validate(line)


def test_invalid_transmission_line(schema_validators):
    line = {
        "uid": 1,
        "name": "Line A",
        "r1": 0.1,
        "x1": 0.2,
        "b1": 0.0,
    }

    # Mandatory rating is missing.
    assert not schema_validators[
        "tline.schema.json"
    ].is_valid(line)


def test_valid_port(schema_validators):
    port = {
        "uid": 2,
        "name": "Port A",
        "connection_component": 0,
    }

    schema_validators["port.schema.json"].validate(port)


def test_invalid_port(schema_validators):
    port = {
        "uid": 2,
        "name": "Port A",
        "connection_component": "0",
    }

    assert not schema_validators[
        "port.schema.json"
    ].is_valid(port)


def test_valid_connection(schema_validators):
    connection = {
        "0": [""],
        "1": ["A"],
    }

    schema_validators["connection.schema.json"].validate(
        connection
    )


@pytest.mark.parametrize(
    "connection",
    [
        {"0": "A"},
        {"0": [123]},
        {"invalid_uid": ["A"]},
        {"-1": ["A"]},
    ],
)
def test_invalid_connections(connection, schema_validators):
    assert not schema_validators[
        "connection.schema.json"
    ].is_valid(connection)


def test_valid_empty_model(schema_validators):
    model = {
        "base_frequency": 50.0,
        "version": GDF_VERSION,
        "components": {},
        "graph": {},
    }

    schema_validators["gdf.schema.json"].validate(model)


def test_invalid_gdf_version(schema_validators):
    model = {
        "base_frequency": 50.0,
        "version": GDF_VERSION + 1,
        "components": {},
        "graph": {},
    }

    assert not schema_validators[
        "gdf.schema.json"
    ].is_valid(model)


def test_nested_subsystem(schema_validators):
    bus_key = "('epowcore.gdf.bus.Bus', 1, 'Bus A')"
    subsystem_key = (
        "('epowcore.gdf.subsystem.Subsystem', 0, 'Subsystem')"
    )

    model = {
        "base_frequency": 50.0,
        "version": GDF_VERSION,
        "components": {
            subsystem_key: {
                "uid": 0,
                "name": "Subsystem",
                "components": {
                    bus_key: {
                        "uid": 1,
                        "name": "Bus A",
                        "lf_bus_type": "PQ",
                    }
                },
                "graph": {
                    bus_key: {},
                },
            }
        },
        "graph": {
            subsystem_key: {},
        },
    }

    validator = schema_validators["gdf.schema.json"]

    validator.validate(model)

    # Invalid nested component must also be rejected.
    model["components"][subsystem_key]["components"][
        bus_key
    ]["lf_bus_type"] = "INVALID"

    assert not validator.is_valid(model)


def test_validation_command_valid_file(capsys):
    from epowcore.gdf.schema_validation import main

    result = main([
        str(MODEL_DIR / "IEEE39_gdf.json")
    ])

    assert result == 0
    assert "VALID:" in capsys.readouterr().out


def test_validation_command_invalid_file(capsys):
    from epowcore.gdf.schema_validation import main

    result = main([
        str(MODEL_DIR / "minimal_gdf.json")
    ])

    assert result == 1
    assert "INVALID:" in capsys.readouterr().out


def test_validation_command_malformed_json(tmp_path, capsys):
    from epowcore.gdf.schema_validation import main

    path = tmp_path / "invalid.json"
    path.write_text("{invalid json", encoding="utf-8")

    assert main([str(path)]) == 1
    assert "ERROR:" in capsys.readouterr().out
