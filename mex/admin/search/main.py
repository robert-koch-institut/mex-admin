import reflex as rx

from mex.admin.component_option_helper import build_pagination_for_state_options
from mex.admin.components import render_value
from mex.admin.layout import page
from mex.admin.models import EditorValue, ValueLabelCheckboxItem
from mex.admin.search.models import RefFilter, SearchPrimarySource
from mex.admin.search.state import SearchState
from mex.admin.search_reference_dialog import search_reference_dialog
from mex.admin.search_results_component import (
    SearchResultsComponentOptions,
    SearchResultsListItemOptions,
    SearchResultsListOptions,
    search_results_component,
)
from mex.admin.value_label_select import value_label_select

# events to run after any filter change, to update the url and the results
REFRESH_EVENTS = [
    SearchState.go_to_first_page,
    SearchState.push_search_params,
    SearchState.refresh,
    SearchState.resolve_identifiers,
]


def search_input() -> rx.Component:
    """Render a search input element that will trigger the results to refresh."""
    return rx.card(
        rx.form.root(
            rx.hstack(
                rx.box(
                    rx.input(
                        default_value=SearchState.query_string,
                        max_length=100,
                        name="query_string",
                        placeholder=SearchState.label_search_input_placeholder,
                        type="text",
                        custom_attrs={"data-testid": "search-input"},
                    ),
                    style=rx.Style(flex=1),
                ),
                rx.button(
                    rx.icon("search"),
                    type="submit",
                    variant="surface",
                    disabled=SearchState.is_loading,
                    custom_attrs={"data-testid": "search-button"},
                ),
                align="stretch",
            ),
            on_submit=[
                SearchState.handle_submit,
                SearchState.go_to_first_page,
                SearchState.push_search_params,
                SearchState.refresh,
                SearchState.resolve_identifiers,
            ],
        ),
    )


def entity_type_choice(choice: ValueLabelCheckboxItem) -> rx.Component:
    """Render a single checkbox for filtering by entity type."""
    return rx.checkbox(
        choice.label,
        checked=choice.checked,
        on_change=[
            SearchState.set_entity_type(choice.value),
            *REFRESH_EVENTS,
        ],
        disabled=SearchState.is_loading,
        custom_attrs={"data-testid": f"entity-type-{choice.value}"},
    )


def entity_type_filter() -> rx.Component:
    """Render checkboxes for filtering the search results by entity type."""
    return rx.card(
        rx.text(
            SearchState.label_entitytype_filter_title,
            style=rx.Style(
                marginBottom="var(--space-4)",
                userSelect="none",
            ),
        ),
        rx.vstack(
            rx.foreach(
                SearchState.label_entity_types,
                entity_type_choice,
            ),
            custom_attrs={"data-testid": "entity-types"},
        ),
        style=rx.Style(width="100%"),
    )


def primary_source_choice(choice: tuple[str, SearchPrimarySource]) -> rx.Component:
    """Render a single checkbox for filtering by primary source."""
    return rx.checkbox(
        choice[1].title,
        checked=choice[1].checked,
        on_change=[
            SearchState.set_had_primary_source(choice[0]),
            *REFRESH_EVENTS,
        ],
        disabled=SearchState.is_loading,
        custom_attrs={"data-testid": f"primary-source-filter-{choice[0]}"},
    )


def primary_source_filter() -> rx.Component:
    """Render checkboxes for filtering the search results by primary source."""
    return rx.card(
        rx.text(
            SearchState.label_primarysource_filter_title,
            style=rx.Style(
                marginBottom="var(--space-4)",
                userSelect="none",
            ),
        ),
        rx.vstack(
            rx.foreach(
                SearchState.had_primary_sources,
                primary_source_choice,
            ),
            custom_attrs={"data-testid": "primary-source-filter"},
        ),
        style=rx.Style(width="100%"),
    )


def ref_filter_value_input(
    ref: RefFilter, index: int, val: EditorValue, val_index: int
) -> rx.Component:
    """Render an identifier input with a search dialog, like on the edit page."""
    return rx.hstack(
        rx.input(
            placeholder="Identifier",
            value=rx.cond(val.identifier, val.identifier, ""),  # type: ignore[arg-type, type-var]
            on_change=lambda value: SearchState.set_ref_filter_value(
                index, val_index, value
            ),
            style=rx.Style(margin="calc(-1 * var(--space-1))", width="100%"),
            custom_attrs={"data-testid": f"filter-ref-{index}-value-{val_index}-value"},
        ),
        search_reference_dialog(
            field_label=ref.field_label,
            reference_types=ref.field_value_types,
            on_identifier_selected=lambda value: SearchState.select_ref_filter_value(
                index, val_index, value
            ),
        ),
        align="center",
        style=rx.Style(flex="1", min_width="0"),
    )


def ref_filter_value_edit_button(
    index: int, val_index: int, val: EditorValue
) -> rx.Component:
    """Render a button for toggling the editing of a reference filter value."""
    return rx.icon_button(
        rx.cond(
            val.being_edited,
            rx.icon("pencil-off", height="1rem", width="1rem"),
            rx.icon("pencil", height="1rem", width="1rem"),
        ),
        variant="soft",
        size="1",
        on_click=SearchState.toggle_ref_filter_value_editing(index, val_index),
        custom_attrs={"data-testid": f"filter-ref-{index}-value-{val_index}-edit"},
    )


def ref_filter_value(
    ref: RefFilter, index: int, val: EditorValue, val_index: int
) -> rx.Component:
    """Render one identifier of a reference filter, like an additive value."""
    return rx.card(
        rx.hstack(
            rx.hstack(
                rx.cond(
                    val.being_edited,
                    ref_filter_value_input(ref, index, val, val_index),
                    rx.box(render_value(val), style=rx.Style(flex="1", min_width="0")),
                ),
                ref_filter_value_edit_button(index, val_index, val),
                align="center",
                style=rx.Style(flex="1", min_width="0"),
            ),
            rx.icon_button(
                rx.icon("circle-minus", height="1rem", width="1rem"),
                color_scheme="tomato",
                variant="soft",
                size="1",
                title=f"{SearchState.label_reference_filter_remove_value_prefix} "
                f"{ref.field_label}",
                on_click=SearchState.remove_ref_filter_value(index, val_index),
                custom_attrs={
                    "data-testid": f"filter-ref-{index}-value-{val_index}-remove"
                },
            ),
            align="center",
        ),
        variant="ghost",
        custom_attrs={"data-testid": f"filter-ref-{index}-value-{val_index}"},
        key=val.uid,
    )


def ref_filter(ref: RefFilter, index: int) -> rx.Component:
    """Render one reference filter with its field name, values and add button."""
    return rx.vstack(
        rx.hstack(
            rx.text(
                ref.field_label,
                weight="bold",
                class_name="truncate",
                title=ref.field_label,
                # flex children only shrink below their text width with min-width 0
                style=rx.Style(flex="1", min_width="0"),
                custom_attrs={"data-testid": f"ref-filter-{index}-field"},
            ),
            rx.icon_button(
                rx.icon("trash-2", height="1rem", width="1rem"),
                color_scheme="tomato",
                variant="soft",
                size="1",
                title=SearchState.label_reference_filter_remove_filter,
                aria_label=SearchState.label_reference_filter_remove_filter,
                on_click=SearchState.remove_ref_filter(index),
                style=rx.Style(flex_shrink="0"),
                custom_attrs={"data-testid": f"ref-filter-{index}-remove"},
            ),
            align="center",
            style=rx.Style(width="100%", min_width="0"),
            justify="between",
        ),
        rx.foreach(
            ref["values"],  # type: ignore[index]
            lambda val, val_index: ref_filter_value(ref, index, val, val_index),
        ),
        rx.box(
            rx.button(
                rx.icon("circle-plus", height="1rem", width="1rem"),
                SearchState.label_reference_filter_add_value,
                color_scheme="jade",
                variant="soft",
                size="1",
                class_name="truncate",
                style=rx.Style(max_width="100%"),
                on_click=SearchState.add_ref_filter_value(index),
                custom_attrs={"data-testid": f"ref-filter-{index}-add-value"},
            ),
            style=rx.Style(display="flex", justify_content="flex-end"),
        ),
        align="stretch",
        spacing="2",
        custom_attrs={"data-testid": f"ref-filter-{index}"},
        key=ref.uid,
    )


def reference_filter() -> rx.Component:
    """Render the generic reference filters (except for `hadPrimarySource`)."""
    return rx.card(
        rx.vstack(
            rx.text(
                SearchState.label_reference_filter_title,
                style=rx.Style(userSelect="none"),
            ),
            rx.foreach(SearchState.refs, ref_filter),
            # always empty, so picking a field adds a filter and resets the select
            value_label_select(
                items=SearchState.all_fields_for_entity_types,
                value="",
                placeholder=SearchState.label_reference_filter_add_filter_placeholder,
                on_change=SearchState.add_ref_filter,
                width="100%",
                custom_attrs={"data-testid": "add-reference-filter-select"},
                item_testid_prefix="ref-filter-",
            ),
            align="stretch",
            spacing="4",
        ),
        custom_attrs={"data-testid": "reference-filter"},
        style=rx.Style(width="100%"),
    )


def sidebar() -> rx.Component:
    """Render sidebar with a search input and checkboxes for filtering entity types."""
    return rx.vstack(
        search_input(),
        entity_type_filter(),
        primary_source_filter(),
        reference_filter(),
        spacing="4",
        align="stretch",
        custom_attrs={"data-testid": "search-sidebar"},
        # cap the width, so long field labels or titles truncate instead
        style=rx.Style(flex="0 0 300px", min_width="0", max_width="300px"),
    )


def search_results() -> rx.Component:
    """Render the search results with a summary, result list, and pagination."""
    # `is_hydrated` is only true once all on_load events have run. Without it, the
    # results of the previous visit would be painted from the hydrate delta before
    # the on_load `refresh` gets a chance to set `is_loading`.
    return rx.cond(
        SearchState.is_loading | ~SearchState.is_hydrated,
        rx.center(
            rx.spinner(size="3"),
            style=rx.Style(
                marginTop="var(--space-6)",
                width="100%",
            ),
        ),
        search_results_component(
            SearchState.results,
            SearchResultsComponentOptions(
                summary_text=SearchState.label_result_summary_format,
                list_options=SearchResultsListOptions(
                    item_options=SearchResultsListItemOptions(enable_title_href=True)
                ),
                pagination_options=build_pagination_for_state_options(
                    SearchState,
                    SearchState.push_search_params,
                ),
            ),
            style=rx.Style(
                flex=1,
                width="75%",
            ),
        ),
    )


def index() -> rx.Component:
    """Return the index for the search component."""
    return page(
        rx.hstack(
            sidebar(),
            search_results(),
            style=rx.Style(width="100%"),
            custom_attrs={"data-testid": "search-body"},
        )
    )
