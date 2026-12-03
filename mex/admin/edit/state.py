import asyncio
from collections.abc import AsyncGenerator, Generator
from urllib.parse import parse_qs, urlparse

import reflex as rx
from reflex.event import EventCallback, EventSpec
from requests import RequestException

from mex.admin.exceptions import escalate_error, response_payload
from mex.admin.label_var import label_var
from mex.admin.models import SearchResult
from mex.admin.rules.state import RuleState
from mex.admin.transform import transform_models_to_search_results
from mex.admin.utils import resolve_editor_value
from mex.common.backend_api.connector import BackendApiConnector, ReferenceFilter
from mex.common.logging import logger
from mex.common.models import WORKFLOW_MODEL_CLASSES_BY_NAME
from mex.common.types import PublishingTarget


class EditState(RuleState):
    """State for the edit component."""

    is_deleting: bool = False
    is_loading_superseded_by_backward: bool = True
    superseded_by_backward: list[SearchResult] = []

    @rx.event
    def resolve_superseded_by_backward(
        self,
    ) -> Generator[EventSpec | EventCallback[()]]:
        """Load the superseding items for the current item.

        Background events start right away and do not wait for the events queued
        before them, so they are yielded from here once those have been processed.
        """
        yield EditState.resolve_superseded_by_backward_in_background

    @rx.event(background=True)
    async def resolve_superseded_by_backward_in_background(self) -> None:
        """Load the superseding items for the current item."""
        async with self:
            self.superseded_by_backward = []
            self.is_loading_superseded_by_backward = True
            # the card is not rendered when the item itself failed to load
            item_id = "" if self.load_error else self.item_id

        results: list[SearchResult] = []
        if item_id:
            connector = BackendApiConnector.get()
            try:
                results = await asyncio.to_thread(
                    lambda: transform_models_to_search_results(
                        connector.fetch_preview_items(
                            query_string="",
                            entity_type=[],
                            reference_filters=[
                                ReferenceFilter(
                                    field="supersededBy", identifiers=[item_id]
                                )
                            ],
                        ).items
                    )
                )
            except RequestException as ex:
                logger.error(
                    "%s - %s: %s",
                    "backend",
                    "error fetching superseding items",
                    response_payload(ex),
                    exc_info=False,
                )

        for result in results:
            for preview in result.preview:
                if preview.identifier and not preview.text:
                    await resolve_editor_value(preview)

        async with self:
            self.superseded_by_backward = results
            self.is_loading_superseded_by_backward = False

    @rx.event
    def toggle_publish_target(self, publish_target_id: str) -> None:
        """Toggle the given publish target by id."""
        if self.workflow_rule:
            target = PublishingTarget(publish_target_id)
            forbidden = list(self.workflow_rule.forbiddenPublishingTarget)
            if target in forbidden:
                forbidden.remove(target)
            else:
                forbidden.append(target)
            cls = WORKFLOW_MODEL_CLASSES_BY_NAME[f"Workflow{self.stem_type}"]
            self.workflow_rule = cls.model_validate(
                {"forbiddenPublishingTarget": forbidden}
            )

    @rx.event
    async def delete_reset(self) -> AsyncGenerator[EventSpec | None]:
        """Delete the merged item or reset its rules."""
        self.is_deleting = True
        yield None

        if self.item_id:
            connector = BackendApiConnector.get()
            # TODO(ND): use user auth for backend requests (stop-gap MX-1616)
            try:
                if self.delete_reset_mode == "delete":
                    await asyncio.to_thread(
                        connector.delete_merged_item,
                        self.item_id,
                        include_rule_set=True,
                    )
                else:
                    await asyncio.to_thread(connector.delete_rule_set, self.item_id)
            except RequestException as exc:
                self.is_deleting = False
                for event in escalate_error(
                    "backend", "error deleting item", response_payload(exc)
                ):
                    yield event
                return

            # drop local edits, they would be re-applied on the next refresh
            yield EditState.delete_local_state  # type: ignore[misc]

            if self.delete_reset_mode == "delete":
                yield rx.redirect("/")
                yield rx.toast.success(
                    title=self.label_delete_rules_success_toast_title,
                    description=self.label_delete_rules_success_toast_text,
                    class_name="editor-toast",
                    close_button=True,
                    dismissible=True,
                    duration=5000,
                )
            elif self.delete_reset_mode == "reset":
                yield rx.redirect(f"/item/{self.item_id}")
                yield rx.toast.success(
                    title=self.label_reset_rules_success_toast_title,
                    description=self.label_reset_rules_success_toast_text,
                    class_name="editor-toast",
                    close_button=True,
                    dismissible=True,
                    duration=5000,
                )

        self.is_deleting = False

    @rx.event
    def show_submit_success_toast_on_redirect(self) -> Generator[EventSpec]:
        """Show a success toast when the saved param is set."""
        parsed_url = urlparse(self.router.url)
        # `saved` is set as a valueless flag, which `parse_qs` drops by default
        params = parse_qs(parsed_url.query, keep_blank_values=True)
        if "saved" in params:
            yield EditState.show_submit_success_toast  # type: ignore[misc]
            params.pop("saved")
            if event := self.push_url_params(params):
                yield event

    @label_var(label_id="edit.publish_targets")
    def label_publish_targets(self) -> None:
        """Label for publish_targets."""

    @label_var(label_id="edit.discard_changes.button")
    def label_discard_changes_button(self) -> None:
        """Label for discard_changes.button."""

    @label_var(label_id="edit.discard_changes_dialog.title")
    def label_discard_changes_dialog_title(self) -> None:
        """Label for discard_changes_dialog.title."""

    @label_var(label_id="edit.discard_changes_dialog.description")
    def label_discard_changes_dialog_description(self) -> None:
        """Label for discard_changes_dialog.description."""

    @label_var(label_id="edit.discard_changes_dialog.cancel_button")
    def label_discard_changes_dialog_cancel_button(self) -> None:
        """Label for discard_changes_dialog.cancel_button."""

    @label_var(label_id="edit.discard_changes_dialog.discard_button")
    def label_discard_changes_dialog_discard_button(self) -> None:
        """Label for discard_changes_dialog.discard_button."""

    @label_var(label_id="edit.reset_rules.button")
    def label_reset_rules_button(self) -> None:
        """Label for reset_rules.button."""

    @label_var(label_id="edit.delete_rules.button")
    def label_delete_rules_button(self) -> None:
        """Label for delete_rules.button."""

    @label_var(label_id="edit.delete_rules.success_toast_title")
    def label_delete_rules_success_toast_title(self) -> None:
        """Label for delete_rules.success_toast_title."""

    @label_var(label_id="edit.delete_rules.success_toast_text")
    def label_delete_rules_success_toast_text(self) -> None:
        """Label for delete_rules.success_toast_text."""

    @label_var(label_id="edit.delete_rules_dialog.title")
    def label_delete_rules_dialog_title(self) -> None:
        """Label for delete_rules_dialog.title."""

    @label_var(label_id="edit.delete_rules_dialog.description")
    def label_delete_rules_dialog_description(self) -> None:
        """Label for delete_rules_dialog.description."""

    @label_var(label_id="edit.delete_rules_dialog.confirm_button")
    def label_delete_rules_dialog_confirm_button(self) -> None:
        """Label for delete_rules_dialog.confirm_button."""

    @label_var(label_id="edit.reset_rules_dialog.title")
    def label_reset_rules_dialog_title(self) -> None:
        """Label for reset_rules_dialog.title."""

    @label_var(label_id="edit.reset_rules_dialog.description")
    def label_reset_rules_dialog_description(self) -> None:
        """Label for reset_rules_dialog.description."""

    @label_var(label_id="edit.reset_rules_dialog.confirm_button")
    def label_reset_rules_dialog_confirm_button(self) -> None:
        """Label for reset_rules_dialog.confirm_button."""

    @label_var(label_id="edit.delete_reset_dialog.cancel_button")
    def label_delete_reset_dialog_cancel_button(self) -> None:
        """Label for delete_reset_dialog.cancel_button."""

    @label_var(label_id="edit.reset_rules.success_toast_title")
    def label_reset_rules_success_toast_title(self) -> None:
        """Label for reset_rules.success_toast_title."""

    @label_var(label_id="edit.reset_rules.success_toast_text")
    def label_reset_rules_success_toast_text(self) -> None:
        """Label for reset_rules.success_toast_text."""

    @label_var(label_id="edit.field_supersededBy.label")
    def label_field_superseded_by_label(self) -> None:
        """Label for field_supersededBy.label."""

    @label_var(label_id="edit.field_supersededBy.description")
    def label_field_superseded_by_description(self) -> None:
        """Label for field_supersededBy_description."""

    @label_var(label_id="edit.field_supersededBy.empty")
    def label_field_superseded_by_empty(self) -> None:
        """Label for field_supersededBy_empty."""

    @label_var(label_id="edit.load_error.not_found")
    def label_load_error_not_found(self) -> None:
        """Label for load_error.not_found."""

    @label_var(label_id="edit.load_error.backend")
    def label_load_error_backend(self) -> None:
        """Label for load_error.backend."""
