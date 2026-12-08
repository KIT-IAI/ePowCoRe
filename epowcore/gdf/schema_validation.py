"""Offline JSON Schema validation for GDF JSON files."""

import argparse
import json
from importlib.resources import files
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource


def get_validator(
    schema_name: str = "gdf.schema.json",
) -> Draft202012Validator:
    """Load a GDF schema and resolve its references locally."""

    schema_dir = files("epowcore.gdf").joinpath("schemas")

    schemas = {}
    registry = Registry()

    for path in schema_dir.iterdir():
        if not path.name.endswith(".schema.json"):
            continue

        schema = json.loads(
            path.read_text(encoding="utf-8-sig")
        )

        Draft202012Validator.check_schema(schema)

        schemas[path.name] = schema

        registry = registry.with_resource(
            schema["$id"],
            Resource.from_contents(schema),
        )

    if schema_name not in schemas:
        raise ValueError(f"Unknown schema: {schema_name}")

    return Draft202012Validator(
        schemas[schema_name],
        registry=registry,
    )


def main(argv: list[str] | None = None) -> int:
    """Validate a JSON file and report validation errors."""

    parser = argparse.ArgumentParser(
        description="Validate GDF JSON files."
    )

    parser.add_argument(
        "file",
        type=Path,
        help="Path to the JSON file.",
    )

    parser.add_argument(
        "--schema",
        default="gdf.schema.json",
        help="Schema filename.",
    )

    args = parser.parse_args(argv)

    try:
        data = json.loads(
            args.file.read_text(encoding="utf-8-sig")
        )
        validator = get_validator(args.schema)

    except (OSError, ValueError) as error:
        print(f"ERROR: {error}")
        return 1

    errors = list(validator.iter_errors(data))

    if not errors:
        print(f"VALID: {args.file}")
        return 0

    print(f"INVALID: {args.file}")

    for error in errors:
        print(f"  {error.json_path}: {error.message}")

    print(f"Validation errors: {len(errors)}")

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
