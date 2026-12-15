import json
from dataclasses import dataclass
from uuid import uuid4

from pydantic import BaseModel, Field

from mex.admin.models import EditorValue


class SearchPrimarySource(BaseModel):
    """Primary source filter."""

    identifier: str
    title: str
    checked: bool


@dataclass
class FieldDescriptor:
    """Model to describe a field with its name, label value types it can reference."""

    field: str
    labels: set[str]
    value_types: set[str]

    def to_json(self) -> str:
        """Serialize the FieldDescriptor to a JSON string."""
        return json.dumps(
            {
                "field": self.field,
                "labels": list(self.labels),
                "value_types": list(self.value_types),
            }
        )

    @classmethod
    def from_json(cls, json_str: str) -> FieldDescriptor:
        """Deserialize a JSON string to a FieldDescriptor."""
        data = json.loads(json_str)
        return FieldDescriptor(
            field=data["field"],
            labels=set(data["labels"]),
            value_types=set(data["value_types"]),
        )


class RefFilter(BaseModel):
    """Model to filter a reference field by a list of identifiers."""

    field_descriptor_json: str = ""
    field_label: str = ""
    field_value_types: list[str] = []
    values: list[EditorValue] = []
    # Stable identity for keying the rendered filter.
    uid: str = Field(default_factory=lambda: uuid4().hex)
