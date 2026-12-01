import asyncio
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from functools import lru_cache
from typing import Any
from urllib.parse import urlencode, urlparse, urlunparse

from requests import RequestException
from starlette import status

from mex.admin.models import EditorValue
from mex.admin.settings import AdminSettings
from mex.admin.transform import transform_models_to_title
from mex.common.backend_api.connector import BackendApiConnector
from mex.common.exceptions import EmptySearchResultError, MExError
from mex.common.settings import SETTINGS_STORE


@lru_cache(maxsize=5000)
def resolve_identifier(identifier: str) -> str:
    """Resolve identifiers to human readable display values."""
    connector = BackendApiConnector.get()
    try:
        item = connector.get_preview_item(identifier)
    except RequestException as exc:
        if (
            exc.response is not None
            and exc.response.status_code == status.HTTP_404_NOT_FOUND
        ):
            msg = f"No item found for identifier '{identifier}'"
            raise EmptySearchResultError(msg) from exc
        raise
    title = transform_models_to_title([item])[0]
    return f"{title.text}"


async def resolve_editor_value(editor_value: EditorValue) -> None:
    """Resolve editor text values to human readable display values."""
    if editor_value.identifier:
        editor_value.text = await asyncio.to_thread(
            resolve_identifier, editor_value.identifier
        )
    else:
        msg = f"Cannot resolve editor value: {editor_value}"
        raise MExError(msg)


async def resolve_editor_values_in_background(
    state: AbstractAsyncContextManager[Any],
    get_editor_values: Callable[[], Iterable[EditorValue]],
) -> None:
    """Resolve unresolved editor values of a state from within a background task.

    Identifiers are resolved outside of the state context, to keep the state
    unlocked, with up to `backend_api_parallelization` requests at the same time.
    The resolved texts are written back in one go, because every `async with state`
    reloads the state from the state manager and sends a delta to the browser,
    which re-renders everything that depends on the changed vars.
    Editor values must be looked up again after entering the context to be updated.

    Identifiers that fail to resolve stay unresolved; once all others have been
    written back, the first error is re-raised.
    """
    async with state:
        identifiers = list(
            dict.fromkeys(
                value.identifier
                for value in get_editor_values()
                if value.identifier and not value.text
            )
        )
    if not identifiers:
        return

    settings = AdminSettings.get()
    semaphore = asyncio.Semaphore(settings.backend_api_parallelization)

    async def resolve(identifier: str) -> str:
        async with semaphore:
            return await asyncio.to_thread(resolve_identifier, identifier)

    outcomes = await asyncio.gather(
        *(resolve(identifier) for identifier in identifiers), return_exceptions=True
    )
    texts = {
        identifier: outcome
        for identifier, outcome in zip(identifiers, outcomes, strict=True)
        if isinstance(outcome, str)
    }
    if texts:
        async with state:
            for value in get_editor_values():
                if value.identifier in texts and not value.text:
                    value.text = texts[value.identifier]
    for outcome in outcomes:
        if isinstance(outcome, BaseException):
            raise outcome


def load_settings() -> AdminSettings:
    """Reset the settings store and fetch the admin settings."""
    SETTINGS_STORE.reset()
    return AdminSettings.get()


def replace_url_params(
    url: str,
    params: Mapping[str, int | str | Sequence[int | str]],
) -> str:
    """Replace the parameters of a given url."""
    current_url = urlparse(url)
    query = urlencode(params, doseq=True)
    # yes, `_replace` looks private but is actually official API
    # docs.python.org/3/library/collections.html#collections.somenamedtuple
    return urlunparse(current_url._replace(query=query))
