"""Generate JSON Schema (draft 2020-12) documents from the contract models.

The Pydantic models are the single source of truth; the committed schema files
under ``contracts/schemas/`` are generated artifacts and are checked for drift.
"""

import json
from typing import Any

from app.models.contract import CONTRACT_MODELS, CONTRACT_VERSION

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"


def schema_filename(entity: str) -> str:
    return f"{entity}.schema.json"


def build_schema(entity: str) -> dict[str, Any]:
    """Return the JSON Schema for one contract entity, with contract metadata."""
    model = CONTRACT_MODELS[entity]
    generated = model.model_json_schema(mode="validation")
    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "$id": f"urn:modernize-ai:contract:{CONTRACT_VERSION}:{entity}",
        "$comment": (
            f"ModernizeAI shared data contract {CONTRACT_VERSION}. Generated from "
            f"app.models.contract.{model.__name__}; do not edit by hand. "
            "Regenerate with: python -m app.contracts generate"
        ),
        **generated,
    }


def render_schema(entity: str) -> str:
    """Return the schema as deterministic, pretty-printed JSON text."""
    return json.dumps(build_schema(entity), indent=2, ensure_ascii=False) + "\n"


def render_all_schemas() -> dict[str, str]:
    """Map each schema filename to its rendered text."""
    return {schema_filename(entity): render_schema(entity) for entity in CONTRACT_MODELS}
