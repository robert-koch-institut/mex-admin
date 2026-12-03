import asyncio
import re
import time
from collections.abc import AsyncGenerator, Generator, Sequence
from typing import Any
from urllib.parse import parse_qs, urlparse

import reflex as rx
from reflex.event import EventCallback, EventSpec
from reflex.istate.data import RouterData
from requests import RequestException

from mex.admin.exceptions import escalate_error, response_payload
from mex.admin.label_var import label_var
from mex.admin.locale_service import LocaleService
from mex.admin.models import EditorValue, SearchResult, ValueLabelCheckboxItem
from mex.admin.pagination_component import PaginationStateMixin
from mex.admin.search.models import (
    FieldDescriptor,
    RefFilter,
    SearchPrimarySource,
)
from mex.admin.state import State
from mex.admin.transform import transform_models_to_search_results
from mex.admin.utils import (
    resolve_editor_values_in_background,
    resolve_identifier,
)
from mex.admin.value_label_select import ValueLabelSelectItem
from mex.common.backend_api.connector import BackendApiConnector, ReferenceFilter
from mex.common.exceptions import EmptySearchResultError, MExError
from mex.common.fields import (
    REFERENCE_FIELDS_BY_CLASS_NAME,
    STRINGIFIED_TYPES_BY_FIELD_BY_CLASS_NAME,
)
from mex.common.models import MERGED_MODEL_CLASSES, MergedPrimarySource
from mex.common.transform import ensure_prefix
from mex.common.types import IDENTIFIER_PATTERN

# The primary source filter has its own sidebar card, so this field is left out of
# the generic reference filter and both are combined for the backend request.
HAD_PRIMARY_SOURCE_FIELD = "hadPrimarySource"


def _build_had_primary_source_filters(
    had_primary_sources: dict[str, SearchPrimarySource],
) -> list[ReferenceFilter]:
    if identifiers := [
        identifier
        for identifier, primary_source in had_primary_sources.items()
        if primary_source.checked
    ]:
        return [
            ReferenceFilter(field=HAD_PRIMARY_SOURCE_FIELD, identifiers=identifiers)
        ]
    return []


def _is_identifier(value: str | None) -> bool:
    """Whether the value is a well-formed identifier, e.g. not half-typed."""
    return bool(value and re.match(IDENTIFIER_PATTERN, value))


def _apply_identifier(editor_value: EditorValue, identifier: str) -> None:
    """Set the identifier of a reference filter value and reset its resolved text.

    Well-formed identifiers get a link and are resolved in the background, anything
    else is shown verbatim once the value is no longer being edited.
    """
    identifier = identifier.strip()
    editor_value.identifier = identifier or None
    if _is_identifier(identifier):
        editor_value.href = f"/item/{identifier}"
        editor_value.text = None
    else:
        editor_value.href = None
        editor_value.text = identifier or None


def _build_reference_filters(refs: Sequence[RefFilter]) -> list[ReferenceFilter]:
    """Build the backend reference filters for the given reference filter rows.

    Blank and malformed values are dropped, because a freshly added value row is
    empty and a half-typed identifier would be rejected by the backend.

    Args:
        refs: The reference filter rows as shown in the sidebar.

    Returns:
        Reference filters for all rows that have at least one identifier.
    """
    reference_filters = []
    for ref in refs:
        identifiers = [
            val.identifier for val in ref.values if _is_identifier(val.identifier)
        ]
        if identifiers:
            reference_filters.append(
                ReferenceFilter(
                    field=FieldDescriptor.from_json(ref.field_descriptor_json).field,
                    identifiers=identifiers,
                )
            )
    return reference_filters


class SearchState(State, PaginationStateMixin):
    """State management for the search page."""

    results: list[SearchResult] = []
    query_string: str = ""
    entity_types: dict[str, bool] = {k.stemType: False for k in MERGED_MODEL_CLASSES}

    had_primary_sources: dict[str, SearchPrimarySource] = {}
    refs: list[RefFilter] = []
    is_loading: bool = True
    search_duration_seconds: float = 0.0
    _locale_service = LocaleService.get()

    @rx.var
    def label_entity_types(self) -> list[ValueLabelCheckboxItem]:
        """Get entity types with value, label and checked."""
        return sorted(
            [
                ValueLabelCheckboxItem(
                    label=self._locale_service.get_ui_label(self.current_locale, key),
                    value=key,
                    checked=self.entity_types[key],
                )
                for key in self.entity_types
            ],
            key=lambda x: x.label,
        )

    @rx.var
    def all_fields_for_entity_types(self) -> list[ValueLabelSelectItem]:
        """Get the reference fields for the currently selected entity types.

        The `hadPrimarySource` field is omitted, because it has its own filter.

        Returns:
            The reference fields for the selected entity types.
        """
        selected_entity_types = [k for k, v in self.entity_types.items() if v] or list(
            self.entity_types
        )

        items: dict[str, FieldDescriptor] = {}
        for entity_type in selected_entity_types:
            extracted_class_name = ensure_prefix(entity_type, "Extracted")
            for field in REFERENCE_FIELDS_BY_CLASS_NAME[extracted_class_name]:
                if field == HAD_PRIMARY_SOURCE_FIELD:
                    continue
                entry = items.setdefault(field, FieldDescriptor(field, set(), set()))
                entry.labels.add(
                    self._locale_service.get_field_label(
                        self.current_locale, entity_type, field
                    )
                )
                entry.value_types.update(
                    STRINGIFIED_TYPES_BY_FIELD_BY_CLASS_NAME[extracted_class_name][
                        field
                    ]
                )

        return sorted(
            [
                ValueLabelSelectItem(
                    label=" / ".join(sorted(item.labels)), value=item.to_json()
                )
                for item in items.values()
            ],
            key=lambda x: x.label,
        )

    @rx.var
    def current_results_length(self) -> int:
        """Return the number of current search results."""
        return len(self.results)

    @rx.event
    def load_search_params(self) -> Generator[EventSpec | None]:
        """Load url params into the state."""
        router: RouterData = self.get_value("router")
        parsed_url = urlparse(router.url)
        params = parse_qs(parsed_url.query)
        current_page = params["page"][0] if "page" in params else 1
        self.set_current_page(current_page)
        yield None
        self.query_string = " ".join(params.get("q", ""))
        type_params = params.get("entityType", [])
        type_params = type_params if isinstance(type_params, list) else [type_params]
        self.entity_types = {
            k.stemType: k.stemType in type_params for k in MERGED_MODEL_CLASSES
        }
        had_primary_source_params = params.get("hadPrimarySource", [])
        had_primary_source_params = (
            had_primary_source_params
            if isinstance(had_primary_source_params, list)
            else [had_primary_source_params]
        )
        for primary_source_identifier in had_primary_source_params:
            self.had_primary_sources[primary_source_identifier].checked = True

    @rx.event
    def push_search_params(self) -> Generator[EventSpec | None]:
        """Push a new browser history item with updated search parameters."""
        yield self.push_url_params(
            {
                "q": self.query_string,
                "page": self.current_page,
                "entityType": [k for k, v in self.entity_types.items() if v],
                "hadPrimarySource": [
                    k for k, v in self.had_primary_sources.items() if v.checked
                ],
            }
        )

    @rx.event
    def set_entity_type(
        self,
        index: str,
        value: bool,  # noqa: FBT001
    ) -> None:
        """Set the entity type for filtering and refresh the results."""
        self.entity_types[index] = value

    @rx.event
    def set_had_primary_source(
        self,
        index: str,
        value: bool,  # noqa: FBT001
    ) -> None:
        """Set the entity type for filtering and refresh the results."""
        self.had_primary_sources[index].checked = value

    def _refresh_on_ref_filter_change(
        self, before: list[ReferenceFilter]
    ) -> Generator[list[EventCallback[()]]]:
        """Refresh the results, if the effective reference filters have changed.

        Blank identifier rows are not sent to the backend, so adding, removing or
        re-targeting a filter without any identifiers does not trigger a search.

        Args:
            before: The reference filters as built before the change.
        """
        if _build_reference_filters(self.refs) != before:
            yield [
                SearchState.go_to_first_page,
                SearchState.push_search_params,
                SearchState.refresh,
                SearchState.resolve_identifiers,
            ]

    @rx.event
    def add_ref_filter(self, field_descriptor_json: str) -> None:
        """Add a reference filter with one empty identifier being edited.

        Args:
            field_descriptor_json: The field (FieldDescriptor, as json serialized str)
                to filter on.
        """
        if not field_descriptor_json:
            return
        field_data = FieldDescriptor.from_json(field_descriptor_json)
        self.refs.append(
            RefFilter(
                field_descriptor_json=field_descriptor_json,
                field_label=" / ".join(sorted(field_data.labels)),
                field_value_types=sorted(field_data.value_types),
                values=[EditorValue(being_edited=True)],
            )
        )

    @rx.event
    def remove_ref_filter(self, index: int) -> Generator[list[EventCallback[()]]]:
        """Remove a reference filter.

        Args:
            index: The index of ref filter to remove.
        """
        before = _build_reference_filters(self.refs)
        if index < len(self.refs):
            self.refs.pop(index)
        yield from self._refresh_on_ref_filter_change(before)

    @rx.event
    def add_ref_filter_value(self, index: int) -> None:
        """Add an empty identifier being edited to a reference filter.

        Args:
            index: The index of the reference filter to update.
        """
        if index < len(self.refs):
            self.refs[index].values.append(EditorValue(being_edited=True))

    @rx.event
    def set_ref_filter_value(
        self, index: int, val_index: int, value: str
    ) -> Generator[list[EventCallback[()]]]:
        """Set the identifier of a reference filter value.

        Args:
            index: The index of the reference filter to update.
            val_index: The index of the value to update.
            value: The new identifier.
        """
        before = _build_reference_filters(self.refs)
        if index < len(self.refs) and val_index < len(self.refs[index].values):
            _apply_identifier(self.refs[index].values[val_index], value)
        yield from self._refresh_on_ref_filter_change(before)

    @rx.event
    def select_ref_filter_value(
        self, index: int, val_index: int, value: str
    ) -> Generator[list[EventCallback[()]] | EventCallback[()]]:
        """Set the identifier of a reference filter value and stop editing it.

        Args:
            index: The index of the reference filter to update.
            val_index: The index of the value to update.
            value: The identifier selected in the search dialog.
        """
        before = _build_reference_filters(self.refs)
        if index < len(self.refs) and val_index < len(self.refs[index].values):
            editor_value = self.refs[index].values[val_index]
            _apply_identifier(editor_value, value)
            editor_value.being_edited = False
        yield from self._refresh_on_ref_filter_change(before)
        yield SearchState.resolve_ref_filter_values_in_background

    @rx.event
    def toggle_ref_filter_value_editing(
        self, index: int, val_index: int
    ) -> Generator[EventCallback[()]]:
        """Toggle editing of a reference filter value.

        Args:
            index: The index of the reference filter to update.
            val_index: The index of the value to toggle.
        """
        if index < len(self.refs) and val_index < len(self.refs[index].values):
            editor_value = self.refs[index].values[val_index]
            editor_value.being_edited = not editor_value.being_edited
            if not editor_value.being_edited:
                yield SearchState.resolve_ref_filter_values_in_background

    @rx.event
    def remove_ref_filter_value(
        self, index: int, val_index: int
    ) -> Generator[list[EventCallback[()]]]:
        """Remove a value from a reference filter.

        Args:
            index: The index of the reference filter to update.
            val_index: The index of the value to remove.
        """
        before = _build_reference_filters(self.refs)
        if index < len(self.refs):
            values = self.refs[index].values
            if val_index < len(values):
                values.pop(val_index)
        yield from self._refresh_on_ref_filter_change(before)

    @rx.event(background=True)
    async def resolve_ref_filter_values_in_background(self) -> None:
        """Resolve the identifiers of reference filter values to their titles.

        Identifiers typed by hand may not exist, so these show the bare identifier
        instead of failing the whole resolution.
        """

        def unresolved() -> list[EditorValue]:
            return [
                value
                for ref in self.refs
                for value in ref.values
                if value.href and value.identifier and not value.text
            ]

        async with self:
            identifiers = {value.identifier for value in unresolved()}
        for identifier in identifiers:
            try:
                text = await asyncio.to_thread(resolve_identifier, str(identifier))
            except EmptySearchResultError, RequestException:
                text = str(identifier)
            async with self:
                for value in unresolved():
                    if value.identifier == identifier:
                        value.text = text

    @rx.event
    def handle_submit(self, form_data: dict[str, Any]) -> None:
        """Handle the form submit."""
        self.query_string = form_data["query_string"]

    @rx.event
    def scroll_to_top(self) -> Generator[EventSpec]:
        """Scroll the page to the top."""
        yield rx.call_script("window.scrollTo({top: 0, behavior: 'smooth'});")

    @rx.event
    def resolve_identifiers(self) -> Generator[EventSpec | EventCallback[()]]:
        """Resolve identifiers to human readable display values.

        Background events start right away and do not wait for the events queued
        before them, so they are yielded from here once those have been processed.
        """
        yield SearchState.resolve_identifiers_in_background
        yield SearchState.resolve_ref_filter_values_in_background

    @rx.event(background=True)
    async def resolve_identifiers_in_background(self) -> None:
        """Resolve identifiers to human readable display values."""
        await resolve_editor_values_in_background(
            self,
            lambda: (preview for result in self.results for preview in result.preview),
        )

    @rx.event
    async def refresh(self) -> AsyncGenerator[EventSpec | EventCallback[()] | None]:
        """Refresh the search results."""
        connector = BackendApiConnector.get()
        entity_type = [
            ensure_prefix(k, "Merged") for k, v in self.entity_types.items() if v
        ]
        reference_filters = [
            *_build_had_primary_source_filters(self.had_primary_sources),
            *_build_reference_filters(self.refs),
        ]

        skip = self.limit * (self.current_page - 1)
        self.is_loading = True
        yield None
        start_time = time.monotonic()
        try:
            response = await asyncio.to_thread(
                connector.fetch_preview_items,
                query_string=self.query_string,
                entity_type=entity_type,
                reference_filters=reference_filters or None,
                skip=skip,
                limit=self.limit,
            )
        except RequestException as exc:
            self.search_duration_seconds = time.monotonic() - start_time
            self.is_loading = False
            self.results = []
            yield SearchState.set_total(0)
            yield SearchState.set_current_page(1)
            for event in escalate_error(
                "backend", "error fetching merged items", response_payload(exc)
            ):
                yield event
        else:
            self.search_duration_seconds = time.monotonic() - start_time
            self.is_loading = False
            self.results = transform_models_to_search_results(response.items)
            yield SearchState.set_total(response.total)

    @rx.event
    async def get_available_primary_sources(self) -> AsyncGenerator[EventSpec]:
        """Get all available primary sources."""
        connector = BackendApiConnector.get()
        maximum_number_of_primary_sources = 100
        try:
            primary_sources_response = await asyncio.to_thread(
                connector.fetch_preview_items,
                entity_type=[ensure_prefix(MergedPrimarySource.stemType, "Merged")],
                skip=0,
                limit=maximum_number_of_primary_sources,
            )
        except RequestException as exc:
            for event in escalate_error(
                "backend", "error fetching primary sources", response_payload(exc)
            ):
                yield event
        else:
            available_primary_sources = transform_models_to_search_results(
                primary_sources_response.items
            )
            if len(available_primary_sources) == maximum_number_of_primary_sources:
                msg = (
                    f"Cannot handle more than {maximum_number_of_primary_sources} "
                    "primary sources."
                )
                raise MExError(msg)
            search_primary_sources = [
                SearchPrimarySource(
                    identifier=source.identifier,
                    title=source.title[0].text or "",
                    checked=False,
                )
                for source in available_primary_sources
            ]
            self.had_primary_sources = {
                str(source.identifier): source
                for source in sorted(
                    search_primary_sources, key=lambda source: source.title.lower()
                )
            }

    @label_var(label_id="search.search_input.placeholder")
    def label_search_input_placeholder(self) -> None:
        """Label for search_input.placeholder."""

    @label_var(label_id="search.entitytype_filter.title")
    def label_entitytype_filter_title(self) -> None:
        """Label for entitytype_filter.title."""

    @label_var(label_id="search.primarysource_filter.title")
    def label_primarysource_filter_title(self) -> None:
        """Label for primarysource_filter.title."""

    @label_var(label_id="search.reference_filter.title")
    def label_reference_filter_title(self) -> None:
        """Label for reference_filter.title."""

    @label_var(label_id="search.reference_filter.remove_filter")
    def label_reference_filter_remove_filter(self) -> None:
        """Label for reference_filter.remove_filter."""

    @label_var(label_id="search.reference_filter.add_filter_placeholder")
    def label_reference_filter_add_filter_placeholder(self) -> None:
        """Label for reference_filter.add_filter_placeholder."""

    @label_var(label_id="search.reference_filter.add_value")
    def label_reference_filter_add_value(self) -> None:
        """Label for reference_filter.add_value."""

    @label_var(label_id="rules.additive_rule.remove_button_prefix")
    def label_reference_filter_remove_value_prefix(self) -> None:
        """Label for removing a value, shared with the edit page."""

    @label_var(
        label_id="search.result_summary.format",
        deps=[
            "current_results_length",
            "total",
            "current_page",
            "limit",
            "search_duration_seconds",
        ],
    )
    def label_result_summary_format(self) -> list[float]:
        """Label for result_summary.format."""
        # the range is 1-based and inclusive, but collapses to 0-0 without results
        first_item = self.skip + 1 if self.current_results_length else 0
        return [
            first_item,
            self.skip + self.current_results_length,
            self.total,
            self.search_duration_seconds,
        ]
