"""Shared JSON Schema validation for GDF import tests."""

import json

from epowcore.gdf.core_model import CoreModel
from epowcore.gdf.schema_validation import get_validator


def assert_valid_gdf_json(core_model: CoreModel) -> None:
    """Validate the JSON representation of an imported GDF model."""
    data = json.loads(json.dumps(core_model.export_dict()))
    get_validator().validate(data)
