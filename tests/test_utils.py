import asyncio
import concurrent.futures
import threading
import time
from collections.abc import Coroutine
from types import TracebackType
from typing import Self
from unittest.mock import MagicMock, patch

import pytest
from requests import RequestException
from starlette import status

from mex.admin.models import EditorValue
from mex.admin.settings import AdminSettings
from mex.admin.utils import (
    load_settings,
    replace_url_params,
    resolve_editor_value,
    resolve_editor_values_in_background,
    resolve_identifier,
)
from mex.common.exceptions import EmptySearchResultError, MExError
from mex.common.models import AnyExtractedModel, ExtractedPrimarySource


def run_async[T](coro: Coroutine[object, object, T]) -> T:
    """Run a coroutine in a separate thread with a fresh event loop."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


@pytest.mark.integration
@pytest.mark.usefixtures("load_dummy_data")
def test_resolve_identifier(
    dummy_data_by_identifier_in_primary_source: dict[str, AnyExtractedModel],
) -> None:
    dummy_primary_source = dummy_data_by_identifier_in_primary_source["ps-1"]
    assert isinstance(dummy_primary_source, ExtractedPrimarySource)
    returned = resolve_identifier(dummy_primary_source.stableTargetId)
    assert returned == dummy_primary_source.title[0].value

    resolve_identifier.cache_clear()

    with pytest.raises(EmptySearchResultError):
        resolve_identifier("IdentifierDoesNotExist")


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(None, id="no response"),
        pytest.param(
            MagicMock(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR),
            id="server error",
        ),
    ],
)
def test_resolve_identifier_reraises_non_404(response: MagicMock | None) -> None:
    resolve_identifier.cache_clear()
    connector = MagicMock()
    connector.get_preview_item.side_effect = RequestException(response=response)
    with (
        patch("mex.admin.utils.BackendApiConnector.get", return_value=connector),
        pytest.raises(RequestException),
    ):
        resolve_identifier("000000000012345")
    resolve_identifier.cache_clear()


def test_load_settings() -> None:
    settings = load_settings()
    assert isinstance(settings, AdminSettings)
    # the store was reset, so a second call returns the same fresh singleton
    assert AdminSettings.get() is settings


@pytest.mark.integration
@pytest.mark.usefixtures("load_dummy_data")
def test_resolve_editor_value(
    dummy_data_by_identifier_in_primary_source: dict[str, AnyExtractedModel],
) -> None:
    dummy_primary_source = dummy_data_by_identifier_in_primary_source["ps-1"]
    assert isinstance(dummy_primary_source, ExtractedPrimarySource)
    editor_value = EditorValue(
        identifier=dummy_primary_source.stableTargetId,
    )
    expected = EditorValue(
        identifier=dummy_primary_source.stableTargetId,
        text=dummy_primary_source.title[0].value,
    )
    run_async(resolve_editor_value(editor_value))
    assert editor_value == expected

    with pytest.raises(MExError):
        run_async(resolve_editor_value(EditorValue(identifier=None)))


class ReloadingState:
    """Stand-in for a background task state, that reloads on every `async with`."""

    def __init__(self, stored: list[EditorValue]) -> None:
        self.stored = stored
        self.values = [value.model_copy() for value in stored]
        self.locked = False
        self.entered = 0

    async def __aenter__(self) -> Self:
        """Lock and reload the values from the store."""
        self.locked = True
        self.entered += 1
        self.values = [value.model_copy() for value in self.stored]
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Persist the values to the store and unlock."""
        self.stored = self.values
        self.locked = False


def test_resolve_editor_values_in_background() -> None:
    state = ReloadingState(
        [
            EditorValue(identifier="id-1"),
            EditorValue(identifier="id-2", text="Already Resolved"),
            EditorValue(text="Plain Text"),
            EditorValue(identifier="id-1"),
        ]
    )

    def resolve(identifier: str) -> str:
        assert not state.locked, "resolved while holding the state lock"
        return f"Resolved {identifier}"

    with patch("mex.admin.utils.resolve_identifier", side_effect=resolve) as mocked:
        run_async(resolve_editor_values_in_background(state, lambda: state.values))

    mocked.assert_called_once_with("id-1")
    assert state.stored == [
        EditorValue(identifier="id-1", text="Resolved id-1"),
        EditorValue(identifier="id-2", text="Already Resolved"),
        EditorValue(text="Plain Text"),
        EditorValue(identifier="id-1", text="Resolved id-1"),
    ]
    assert state.entered == 2  # collect identifiers, then write back once


def test_resolve_editor_values_in_background_batches_write_back() -> None:
    identifiers = [f"id-{i}" for i in range(30)]
    state = ReloadingState([EditorValue(identifier=i) for i in identifiers])

    with patch(
        "mex.admin.utils.resolve_identifier", side_effect=lambda i: f"Resolved {i}"
    ) as mocked:
        run_async(resolve_editor_values_in_background(state, lambda: state.values))

    assert sorted(call.args[0] for call in mocked.call_args_list) == sorted(identifiers)
    assert state.entered == 2
    assert [value.text for value in state.stored] == [
        f"Resolved {i}" for i in identifiers
    ]


def test_resolve_editor_values_in_background_respects_parallelization(
    settings: AdminSettings,
) -> None:
    settings.backend_api_parallelization = 3
    state = ReloadingState([EditorValue(identifier=f"id-{i}") for i in range(12)])
    lock = threading.Lock()
    running = 0
    peak = 0

    def resolve(identifier: str) -> str:
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.02)
        with lock:
            running -= 1
        return f"Resolved {identifier}"

    with patch("mex.admin.utils.resolve_identifier", side_effect=resolve):
        run_async(resolve_editor_values_in_background(state, lambda: state.values))

    assert peak == 3
    assert all(value.text for value in state.stored)


def test_resolve_editor_values_in_background_nothing_to_resolve() -> None:
    state = ReloadingState([EditorValue(identifier="id-1", text="Done")])

    with patch("mex.admin.utils.resolve_identifier") as mocked:
        run_async(resolve_editor_values_in_background(state, lambda: state.values))

    mocked.assert_not_called()
    assert state.entered == 1


def test_resolve_editor_values_in_background_failure() -> None:
    state = ReloadingState(
        [
            EditorValue(identifier="id-ok"),
            EditorValue(identifier="id-broken"),
        ]
    )

    def resolve(identifier: str) -> str:
        if identifier == "id-broken":
            raise EmptySearchResultError(identifier)
        return f"Resolved {identifier}"

    with (
        patch("mex.admin.utils.resolve_identifier", side_effect=resolve),
        pytest.raises(EmptySearchResultError, match="id-broken"),
    ):
        run_async(resolve_editor_values_in_background(state, lambda: state.values))

    assert state.stored == [
        EditorValue(identifier="id-ok", text="Resolved id-ok"),
        EditorValue(identifier="id-broken"),
    ]


@pytest.mark.parametrize(
    ("url", "params", "expected"),
    [
        (
            "/",
            {},
            "/",
        ),
        (
            "/thing/123",
            {"some-param": "foo"},
            "/thing/123?some-param=foo",
        ),
        (
            "https://foo.bar/some/things.php?old=param&good=nope#title",
            {"good": ["yes", "totally"]},
            "https://foo.bar/some/things.php?good=yes&good=totally#title",
        ),
    ],
)
def test_replace_url_params(
    url: str,
    params: dict[str, int | str | list[int | str]],
    expected: str,
) -> None:
    new_url = replace_url_params(url, params)
    assert new_url == expected
