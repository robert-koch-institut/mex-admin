# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

### Changes

- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.5.0
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.4.0
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.3.1
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.2.0
- upgrade reflex to 0.12
- add upper bound to mex-common dependency

### Deprecated

### Removed

### Fixed

### Security

## [4.9.0] - 2026-12-03

### Added

- add support for text and link union fields

### Changes

- upgrade mex-common to 4.0.0
- upgrade mex-model to 5.2.2
- upgrade reflex to 0.11
- move the reference filter from the advanced search into the search sidebar and
  combine it with the primary source filter (`hadPrimarySource` is omitted from it)
- only refresh search results when the effective reference filters change

### Removed

- removed the advanced search page and its nav entry

### Fixed

- half-typed identifiers in the reference filter no longer break the search

## [4.8.0] - 2026-11-10

### Added

- add model config for the new `Location` stem type

### Changes

- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.1.0
- upgrade neo4j:2026.10.1
- upgrade mex-backend to 4.8.0
- upgrade mex-common to 3.6.1
- upgrade mex-model to 5.2.1
- upgrade to python 3.15
- update reflex to `>=0.10.1,<0.11`

### Removed

- disable unused redoc api documentation, swagger ui at `/docs` stays

### Fixed

- allow the api in the frontend csp under the hostname the frontend is opened
  with, because reflex swaps `localhost` for it (e.g. `127.0.0.1`)
- send an empty query string and entity type list on advanced searches, because
  mex-backend 4.8.0 rejects `null` for both and the edit, rules and advanced search
  pages failed with 422

### Security

- set security headers (CSP, HSTS, nosniff, referrer policy, frame options,
  cache control) on all api and frontend responses

## [4.7.0] - 2026-10-20

### Changes

- update reflex to `>=0.9.12,<0.10`

## [4.6.0] - 2026-10-07

### Added

- add `MEX_ADMIN_FRONTEND_HOST` to set the host for `admin-frontend`
- add `MEX_ADMIN_FRONTEND_DIRECTORY` to set the directory of the pre-built frontends

### Changes

- bump mex-backend to 4.6.1
- BREAKING: pre-build the frontend for `/` and `/admin` while building the docker image
  and serve it from python, so `admin-frontend` no longer installs bun or npm packages
  at runtime and `REFLEX_FRONTEND_PATH` must be one of `/` or `/admin`

### Removed

- remove curl and unzip from the docker image
- BREAKING: remove the combined `admin` entrypoint from the docker image, the image
  now starts `admin-frontend` by default (also used by `make run`)

### Fixed

- added missing greenlet dependency via `sqlalchemy[asyncio]`

## [4.5.1] - 2026-09-14

### Changes

- inline the MEx wordmark as an svg component, so it no longer depends on the
  assets path

## [4.5.0] - 2026-09-14

### Changes

- upgrade mex-common to 3.4.1 and mex-model to 5.1.4, which ships the missing
  `ResourceSeries` translations
- flatten the user menu dropdown into an inline user name and logout button,
  dropping the write-access user icon
- render the nav bar as a solid accent surface with the MEx wordmark logo
- assign a `library` icon to the `ResourceSeries` entity type, which fell back to the
  generic unknown-type icon

### Fixed

- add a frontend display config for the new `ResourceSeries` entity type, which made
  the create page crash with a `KeyError` when that type was selected
- fix a typo in the resource display config: `publicationCoverage` (no such field) is
  now `populationCoverage`, so that field renders as a textarea again

## [4.4.0] - 2026-09-09

### Changes

- set exact version for neo4j:2026.07.1
- upgrade mex-backend to 4.4.0
- upgrade mex-common to 3.4.0
- pin the app appearance to light mode
- rename `State.user_mex` to `State.user`, now that it is the only user
- rename the login page component `mex_login` to `index`, matching the other page
  modules, and inline the single-caller `login_form` helper into it
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.0.1
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.0.0
- trim the search and ingest roundtrip test down to the ldap aux provider, which the
  testing backend mocks; wikidata and orcid are covered in mex-backend

### Removed

- removed the GDPR consent micro-page, which now lives in its own repo (mex-consent):
  the `/consent` and `/login-ldap` routes, the LDAP login, the `mex.admin.consent`
  package and its assets, and the `consent.*` UI labels
- removed the `MEX_ADMIN_ASSETS_DIR` setting, which only located the consent markdowns
- removed the light/dark mode toggle from the nav bar and the login form
- the `requires_rki_infrastructure` marker, which only led to test rot

### Fixed

- success toast after creating an item, which was lost because the valueless `saved`
  query parameter was dropped by `parse_qs`

## [4.3.0] - 2026-08-31

### Changes

- set exact version for neo4j:2026.07.1
- upgrade mex-backend to 4.4.0
- upgrade mex-common to 3.4.0

## [4.2.0] - 2026-08-17

### Added

- added translation to advanced search entity type filter
- added read-only mode, view only - authz not enforced yet

### Changes

- show "delete item" on the edit page for items without rules and delete the merged item
  including its rule set, instead of only deleting the rule set
- update mex-backend to 4.3
- update merge page to comply with backend and new ADR
- bump mex-common to 3.2
- prioritize the first 10 pages in the pagination drop-down
- replace the language drop-down with a segmented DEU/ENG button

## [4.1.0] - 2026-08-07

### Added

- dedicated start page with a single search input, reachable via the app logo
- confirmation dialog before deleting or resetting rules

### Changes

- replace fixed sleeps in the integration tests with `expect()` waits on real signals
- thin out the page selection for searches with a lot of result pages
- move dynamic reference filtering out of the search sidebar into the advanced search
- picking a reference in the search dialog now closes the input and shows the title
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/1.5.0
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/1.4.0
- use docker-compose for starting services in CI testing
- run the dev server on ports 8030/8031

### Removed

- removed version hover card on the app logo, use service dashboards instead

### Fixed

- BREAKING: actually change MEX_BACKEND_API_USER_DATABASE to MEX_ADMIN_USER_DATABASE
- stale search results no longer flash on the search page
- search result cards now have a uniform fixed height
- show loading and not-found states on edit and create pages instead of an empty page
- Overflowing search results on consent page
- point reflex api and deploy urls at `localhost` instead of `0.0.0.0`
- fix the frontend and backend healthchecks in `compose.yaml`
- unquote json environment variables in `compose.yaml`

### Security

- pin the images in `compose.yaml` to sha digests

## [4.0.0] - 2026-07-29

### Changes

- rename mex-editor to mex-admin, at least on the surface: package, logo and settings
- BREAKING: the environment variable prefix changed from `MEX_EDITOR_` to `MEX_ADMIN_`

## [3.1.1] - 2026-07-22

### Changes

- update lock file and CI dependencies

## [3.1.0] - 2026-07-09

### Changes

- BREAKING: use MEX_EDITOR_USER_DATABASE instead of MEX_BACKEND_API_USER_DATABASE
- polish styling of consent page and ldap login page
- test search pages with appropriate reader user permissions

### Fixed

- disable buttons on consent page when clicking would have no effect

## [3.0.1] - 2026-07-06

### Fixed

- fix search page styling

## [3.0.0] - 2026-07-01

### Changes

- updated mex-backend to 4.0
- updated mex.common to version 3.0
- uses new backend endpoint for advanced reference filtering
- updated template to https://github.com/robert-koch-institut/mex-template/commit/1d816d
- change title to MEx Admin Editor to soft-launch admin renaming
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/1.3.0
- updated template to https://github.com/robert-koch-institut/mex-template/commit/0d8c47

## [2.0.0] - 2026-06-30

### Changes

- replaced switch to toggle all primary sources with new workflow publish targets
- updated template to https://github.com/robert-koch-institut/mex-template/commit/11612b
- updated mex.common to version 2.0

### Fixed

- fix consent test submit failing
- fix cookiecutter permissions
- fix layout on create page

## [1.9.0] - 2026-04-02

### Added

- forbid users to change their consent status from positive to negative

### Changes

- update mex-backend to 1.8
- update mex-common to 1.18
- updated template to https://github.com/robert-koch-institut/mex-template/commit/43f715
- use merged items endpoint for consent site search

## [1.8.0] - 2026-03-25

### Added

- shows final fields in the mex editor
- added manually an EditorField for identifierInPrimarySource in _transform_model_to_editor_primary_sources
- added into InputConfig allow_subtractive and allow_preventive

### Changes

- update mex-common to 1.17
- update mex-backend to 1.7.2
- adapted tests because identifierInPrimarySource is not in MERGEABLE_FIELDS
- Updated uv to 0.10.11
- Text is truncated/wrapped based on model.yaml (edit with textarea -> wrap; otherwise truncate)
- Layout mostly flexing now (flex layout)
- edit_button is always visible for additives
- updated neo4j to 2026.02

## [1.7.1] - 2026-03-09

### Changes

- update lock file

### Fixed

- set build dir in docker file
- fix reflex build

## [1.7.0] - 2026-03-06

### Changes

- bump python to 3.14
- upgrade reflex to 0.8.27
- updated template to https://github.com/robert-koch-institut/mex-template/commit/0c16a6
- use dynamic primary source title for ingest tabs
- updated template to https://github.com/robert-koch-institut/mex-template/commit/81bc5b
- change the docker build to multi-stage build
- change primary source of rules from mex to mex-editor
- moved pytest rerun config from toml to makefile

### Removed

- disable reflex ssr
- get rid off nest-asyncio in tests

## [1.6.1] - 2026-03-05

### Changes

- make consent markdown path configurable via `MEX_EDITOR_ASSETS_DIR`

## [1.6.0] - 2026-03-04

### Added

- consent page filters items based on person

### Changes

- added supersededBy-backward fields in the edit page
- consent page UI clean up
- renamed 'locale' folder to 'i18n'
- change the docker build to multi-stage build
- change primary source of rules from mex to mex-editor
- moved pytest rerun config from toml to makefile

### Fixed

- fixed settings logging on startup and in tests
- fixed separate entrypoint configuration

## [1.5.1] - 2026-02-25

### Fixed

- fixed width of search and advanced-search result lists
- fixed redirect target after login screen interception

## [1.5.0] - 2026-02-24

### Added

- New page for advanced searching, including complex reference filter
- Translations for entity types
- Button on edit page to reset or delete rules
- Warn about unsaved changes when logging out
- pytest-retry since tests often failing on github (we belief due to low system/cpu performance in CI)

### Changes

- upgrade reflex to 0.8.15
- use pydantic v2 BaseModel instead of rx.Base
- other rerun lib for pytest
- updated mex-common to 1.16.0
- updated template to https://github.com/robert-koch-institut/mex-template/commit/81bc5b

### Removed

- all custom scripts due to reflex docs

## [1.4.1] - 2026-02-04

### Fixed

- fix uv export command

## [1.4.0] - 2026-02-04

### Added

- Component to display search results

### Changes

- use merged-person-from-login connector method
- updated template to https://github.com/robert-koch-institut/mex-template/commit/33ca3a
- bump python to 3.13
- updated template to https://github.com/robert-koch-institut/mex-template/commit/ad26e4
- bump common to 1.13.2
- switch package manager from pdm to uv

## [1.3.1] - 2026-01-14

### Changes

- update reflex env vars to use `REFLEX_` prefix in dockerfile

### Fixed

- fix application specifier for new uvicorn version

## [1.3.0] - 2026-01-14

### Added

- LocalStorage to store drafts and edits local on browser side.
- add cve scanning of frontend dependencies
- Dialog to search for entities by name and entity-type.
- Decorator for localized labels that creates a `ComputedVar[str]` that depends on
  `State.current_locale` and calls locale_service.get_text with a `label_id`
- Localized labels for every page, component and layout

### Changes

- upgrade reflex to version 0.7.14
- fix and/or evade type checking issues with reflex event handlers
- use pytest base_url plugin to make editor url configurable for testing
- updated template to https://github.com/robert-koch-institut/mex-template/commit/2039340
- updated template to https://github.com/robert-koch-institut/mex-template/commit/c5ff3e
- updated template to https://github.com/robert-koch-institut/mex-template/commit/7c3e75
- Using href navigation instead of navigation via code (`page.navigate()`).
- Refactored pagination into state mixin and component with options.
- Removed .mo files and converting .po files at runtime with polib
- tests:
  - Increased global expect timeout (to 10,000)
  - replaced all locators thats searched for localized strings with data_test_id searches
  - replaced localized string compares with regexs
- change failed login alert type from browser dialog to toast

### Removed

- Dialogs for navigating away while having changes on create or edit page.
- dropped npm support in favor of bun

### Fixed

- fixed bun cache options for windows
- fix broken unit tests and flaky additional title test

## [1.2.0] - 2025-11-28

### Added

- consent microsite with ldap auth to allow granting/revoking user info publishing
- CustomSelect-Component that has items with value and label instead of simple strings
- add caching for playwright browsers and node-modules to testing workflow

### Changes

- updated template to https://github.com/robert-koch-institut/mex-template/commit/a67c71
- updated template to https://github.com/robert-koch-institut/mex-template/commit/6009e2
- Field of the ReferenceFilter is now translated
- Initial language now picking from available languages instead of hard coded value
- updated template to https://github.com/robert-koch-institut/mex-template/commit/3c389d
- Increased global expect timeout (to 15,000) for tests
- Using the field label for new/remove additive value button
- renaming the field_name function to field_name_card
- editor tests use backend-testing entrypoint
- prefer using enum names over just raw strings in tests
- change external test marker to requires_rki_infrastructure

### Fixed

- Page numbers on search and ingest page

## [1.1.0] - 2025-10-10

### Added

- badge with '+ additional titles' if there is more than one title present
- allow to toggle all primary sources back on within the edit page
- ingest button of already imported items are always deactivated

### Changes

- run local test browser in headed mode with higher resolution
- update reflex to 0.7.3

### Removed

- removed warning when the create or edit browser window/tab is closed or navigated away

## [1.0.2] - 2025-10-07

### Fixed

- use locale files from mex-model

## [1.0.1] - 2025-10-07

### Changes

- bump mex-common to 1.5.1 and mex-model to 4.2.1

## [1.0.0] - 2025-10-06

### Added

- submit button is disabled and contains a spinner while submitting
- localization (label and description only) for "de" and "en"
- warning when a page reflex navigates and there are still changes on the current page
- added a switch to toggle all primary sources and values in the edit page
- added textareas for fields listed in mex/editor/models.yaml
- warning when the create or edit browser window/tab is closed or navigated away
- new filter for reference field filtering
- tab to switch between new reference field filter and the old had primary source filter

### Changes

- bump cookiecutter template to b18156

### Fixed

- fix badge default for link and text
- fix title of edit page to be equal to search snippet

## [0.22.0] - 2025-07-31

### Added

- infobox to ingest page for "ldap" and "wikidata"
- new type for aux_provider instead of str
- 'None' as language selection for `Link` and `Text`
- add string input mask for `Resource.temporal` field

### Changes

- type of aux provider from `str` to `AuxProvider`
- prepare reflex update
- de-duplicate pagination component
- de-duplicate ingestion roundtrip tests

### Removed

- remove edit toggle button for non-identifier fields

### Fixed

- fix service readiness checks
- use more of the available space for rule input fields

## [0.21.0] - 2025-07-22

### Added

- entity type selection triggers search in merged view

### Changes

- resolve identifiers in merge view

### Fixed

- fix editing for link fields without a title value
- only show allowed precisions in temporal field drop-down

## [0.20.0] - 2025-07-08

### Added

- new page to search and select merged and extracted items
- highlight required fields in edit view with a red asterisk
- add support for logging-in with ENTER key

### Changes

- set is_loading to True on_load for search and ingest states

## [0.19.0] - 2025-06-25

### Added

- add ldap authentication

### Changes

- consent preview uses direct field isIndicatedAtTime as title

## [0.18.1] - 2025-06-19

### Changes

- rename aux-search component to ingest, matching naming in backend

### Fixed

- fix transparency of overlay containers

## [0.18.0] - 2025-06-17

### Changes

- install mex-common and mex-artificial from pypi

## [0.17.0] - 2025-06-16

### Added

- import artificial data helper and use in test
- page to create new rule-set in editor
- new rules module containing shared code of create and edit pages
- button for switching between rendered and input view for additive field values

## [0.16.0] - 2025-05-22

### Added

- allow editing for identifier fields

### Changes

- bump cookiecutter template to ed5deb
- BREAKING: set mex-backend compatibility to 0.37.1

## [0.15.0] - 2025-04-29

### Added

- import artificial data helper and use in test

### Changes

- update mex-common to 0.59.1

## [0.14.0] - 2025-04-15

### Added

- create InputConfig for all fields, not just mex primary source
- add `badge_default`, `badge_titles` and fine grained edit control to input config
- allow editing for vocabulary fields and harmonize with link/text language editing
- allow editing for integer fields
- show spinner while loading search results
- show validation errors in table format

### Changes

- update mex-common to 0.58.0

### Fixed

- fixed editing for temporal fields by showing select menu for precisions

## [0.13.0] - 2025-04-14

### Added

- search and import ldap persons
- resolve identifiers in search and edit view to their preferred title attributes
- resolve identifiers in primary source search filter to their preferred title attribute

### Changes

- apply ruff TC006 by quoting type expressions in `typing.cast` calls
- search initiation now requires hitting enter or clicking the search button

## [0.12.0] - 2025-03-13

### Added

- implement editing for text and link fields

## [0.11.2] - 2025-03-12

### Changes

- update mex-common to 0.54.2
- fix some styles

### Removed

- remove `merged` page boilerplate, for now

## [0.11.1] - 2025-03-12

### Added

- show mex-editor and mex-backend versions when hovering over logo

## [0.11.0] - 2025-03-05

### Added

- button to import and ingest wikidata organizations
- add color mode toggle to login screen
- added new/remove buttons for additive rules for string fields
- add event handlers for adding/removing additive value input cards
- added text input field for email, string and temporal fields
- add event handler for setting string input values
- filter for hadPrimarySource
- add new entrypoints `editor-api` and `editor-frontend` for prod mode
- add new settings for ports, hosts and paths for prod mode execution

### Changes

- update mex-common to version 0.54.0
- combine EditState.editor_fields and EditState.fields
- update transformation logic to handle strings from additive rules
- BREAKING: change default ports to 8030/8031 for dockerfile

### Fixed

- fix redirect bug on 404 pages, by side-stepping add_page

## [0.10.0] - 2025-02-18

### Changes

- update mex-common to version 0.51.1
- pin mex-backend container version to 0.30.1
- update url parameters when search options change
- load url parameters on page load (i.e. when a link/bookmark is clicked)
- search parameters as state vars when switching editor components

## [0.9.0] - 2025-02-13

### Added

- aux extractor search for wikidata

### Changes

- update mex-common to version 0.49.3
- BREAKING: you must start the local dev mode simply with `pdm run editor` (no 2nd run)
- BREAKING: rename postfix_badge to render_badge (for consistency)
- simplify some styles and update look and feel to be more inline with mex-drop
- use more idiomatic variables for styling elements with colors or spacing

### Removed

- remove BackendIdentityProvider in favor of mex-common version
- remove identity_provider from EditorSettings in favor of mex-common setting
- remove EditorIdentityProvider enum in favor of mex-common enum
- remove dependency to reflex-chakra, use default checkboxes instead

### Fixed

- decorate state handlers with `@rx.event` to satisfy new reflex versions
- explicitly define cache strategies for vars with `@rx.var(cache=False)`

## [0.8.0] - 2025-01-22

### Added

- add toggles for preventive and subtractive rules
- add functionality to edit component for submitting rules
- add utility function to escalate errors to all consoles
- temporarily add BackendIdentityProvider (stop-gap MX-1763)

### Changes

- bump cookiecutter template to 57e9b7
- rename FixedX and EditableX classes to EditorX for consistency

### Removed

- drop dev-dependency to mex-backend, use the flush endpoint instead
- temporarily removed localization of temporals entity output

## [0.7.1] - 2025-01-15

- update mex-backend docker tag

## [0.7.0] - 2025-01-15

### Added

- redirect to original URL after login
- add icon identifiers to models.yaml and ModelConfig

## [0.6.0] - 2024-11-19

### Changes

- upgrade mex-common and model dependencies to v3
- overhaul and simplify margins and spaces
- move transform_models_to_fields from State to transform module
- use dedicated backend connector methods for edit and search
- use same rendering components for edit and search pages
- pop toasts when backend connector encounters errors
- scroll to top when pagination is triggered
- update dependency versions

### Fixed

- fix routing issues by moving the refresh handlers section from `on_mount` to `page.on_load`

## [0.5.0] - 2024-09-19

### Added

- implement simple search with pagination and entity type filtration

### Changes

- set fastapi, starlette and pydantic versions explicitly and update mex-common

## [0.4.0] - 2024-08-07

### Added

- implement a basic item view which will be expanded into the editing mode
- add model config YAML to store which fields to use for titles and previews
- add basic rendering functions for arbitrary models and types
- configure CI integration tests running against real backend and database
- implement integration tests for all four major pages in the editor

### Changes

- rework navigation bar to work with states instead of passing through literals
- update layout and styling on login form, merge page stub and search view

## [0.3.0] - 2024-07-29

### Added

- add login component and form
- add user menu in navbar with logout button
- setup authentication against locally configured users

### Changes

- re-organize state classes into individual modules

### Removed

- remove unused `mex.editor.transform.to_primitive`

## [0.2.1] - 2024-07-12

### Changes

- update dependency versions

## [0.2.0] - 2024-07-12

### Added

- add health check route to api

### Changes

- use production mode in dockerfile
- change default ports to 8030/8040

## [0.1.0] - 2024-06-14

### Changes

- switch tech stack to python, pydantic, fastapi and reflex
