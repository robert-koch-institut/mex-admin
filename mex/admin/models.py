from collections.abc import Sequence
from importlib.resources import files
from typing import Protocol
from uuid import uuid4

import yaml
from pydantic import BaseModel, Field, TypeAdapter


class EqualityDetector(Protocol):
    """Interface for checking equality without overriding __eq__."""

    def is_equal(self, other: EqualityDetector) -> bool: ...  # noqa: D102


def sequence_is_equal(
    left: Sequence[EqualityDetector], right: Sequence[EqualityDetector]
) -> bool:
    """Check if the given sequences are equal (based on EqualityDetector.is_equal)."""
    try:
        return all(a.is_equal(b) for a, b in zip(left, right, strict=True))
    except ValueError:
        return False  # sequences don't have same length


class EditorValue(BaseModel):
    """Model for describing atomic values in the editor."""

    text: str | None = None
    identifier: str | None = None
    badge: str | None = None
    href: str | None = None
    external: bool = False
    enabled: bool = True
    being_edited: bool = False
    # Stable identity for keying rendered lists, not part of the value itself.
    uid: str = Field(default_factory=lambda: uuid4().hex)

    def __eq__(self, other: object) -> bool:
        """Compare values, ignoring the uid."""
        if isinstance(other, EditorValue):
            return self.model_dump(exclude={"uid"}) == other.model_dump(exclude={"uid"})
        return NotImplemented

    __hash__ = None  # type: ignore[assignment]

    def is_equal(self, other: EqualityDetector) -> bool:
        """Check if self and other are equal."""
        if isinstance(other, EditorValue):
            exclude = {"uid"}
            if other.identifier and not other.text:
                exclude.add("text")
            self_dict = self.model_dump(exclude=exclude)
            other_dict = other.model_dump(exclude=exclude)
            return self_dict == other_dict
        return False


class User(BaseModel):
    """Info on the currently logged-in user."""

    name: str
    write_access: bool


class NavItem(BaseModel):
    """Model for one navigation bar item."""

    title: str
    route_ids: list[str]
    raw_path: str
    active: bool = False
    requires_write: bool = False


class ModelConfig(BaseModel):
    """Configuration for how to display an entity type in the frontend."""

    title: str
    preview: list[str] = []
    textarea: list[str] = []


MODEL_CONFIG_BY_STEM_TYPE = TypeAdapter(dict[str, ModelConfig]).validate_python(
    yaml.safe_load(files("mex.admin").joinpath("models.yaml").open())
)
LANGUAGE_VALUE_NONE = "None"


class ValueLabelCheckboxItem(BaseModel):
    """Item for checkbox state with a value, label and check state."""

    value: str
    label: str
    checked: bool


class SearchResult(BaseModel):
    """Search result preview."""

    identifier: str
    stem_type: str
    title: list[EditorValue]
    preview: list[EditorValue]
    show_all_properties: bool = False
    all_properties: list[EditorValue]
