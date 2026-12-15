import pytest

from mex.admin.search.models import FieldDescriptor
from mex.admin.search.state import SearchState
from mex.common.models import MEX_PRIMARY_SOURCE_STABLE_TARGET_ID

CONTACT = FieldDescriptor("contact", {"Contact"}, {"MergedPerson"}).to_json()


@pytest.fixture
def state() -> SearchState:
    state = SearchState()
    SearchState.add_ref_filter.fn(state, CONTACT)
    return state


def _refreshes(state: SearchState, handler: str, *args: object) -> bool:
    return bool(list(getattr(SearchState, handler).fn(state, *args)))


def test_add_ref_filter_starts_with_one_value_being_edited(
    state: SearchState,
) -> None:
    assert len(state.refs) == 1
    assert [v.being_edited for v in state.refs[0].values] == [True]
    assert state.refs[0].field_label == "Contact"


def test_ref_filter_without_identifiers_does_not_refresh(state: SearchState) -> None:
    assert not _refreshes(state, "set_ref_filter_value", 0, 0, "   ")
    SearchState.add_ref_filter_value.fn(state, 0)
    assert not _refreshes(state, "remove_ref_filter_value", 0, 1)
    assert not _refreshes(state, "remove_ref_filter", 0)
    assert state.refs == []


def test_ref_filter_with_identifiers_refreshes(state: SearchState) -> None:
    SearchState.add_ref_filter_value.fn(state, 0)

    # a half-typed identifier is not sent to the backend yet
    assert not _refreshes(state, "set_ref_filter_value", 0, 0, "abc")
    assert _refreshes(
        state, "set_ref_filter_value", 0, 0, MEX_PRIMARY_SOURCE_STABLE_TARGET_ID
    )
    # an empty second row leaves the effective filter unchanged
    assert not _refreshes(state, "remove_ref_filter_value", 0, 1)
    assert _refreshes(state, "remove_ref_filter", 0)


def test_ref_filter_value_display(state: SearchState) -> None:
    value = state.refs[0].values[0]

    list(SearchState.set_ref_filter_value.fn(state, 0, 0, "abc"))
    assert (value.identifier, value.href, value.text) == ("abc", None, "abc")

    list(
        SearchState.set_ref_filter_value.fn(
            state, 0, 0, f" {MEX_PRIMARY_SOURCE_STABLE_TARGET_ID} "
        )
    )
    assert value.identifier == MEX_PRIMARY_SOURCE_STABLE_TARGET_ID
    assert value.href == f"/item/{MEX_PRIMARY_SOURCE_STABLE_TARGET_ID}"
    assert value.text is None  # resolved in the background

    events = list(
        SearchState.select_ref_filter_value.fn(
            state, 0, 0, MEX_PRIMARY_SOURCE_STABLE_TARGET_ID
        )
    )
    assert value.being_edited is False
    assert events == [SearchState.resolve_ref_filter_values_in_background]


def test_all_fields_for_entity_types_omits_had_primary_source() -> None:
    state = SearchState()

    fields = {
        FieldDescriptor.from_json(item.value).field
        for item in state.all_fields_for_entity_types
    }

    assert "hadPrimarySource" not in fields
    assert "contact" in fields
