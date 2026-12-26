from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError

from mex.admin.models import LANGUAGE_VALUE_NONE, EditorValue
from mex.admin.rules.models import (
    EditorField,
    EditorPrimarySource,
    InputConfig,
    PublishTarget,
    SuggestionChip,
    ValidationMessage,
)
from mex.admin.rules.transform import (
    _get_primary_source_id_from_model,
    _transform_editor_value_to_model_value,
    _transform_fields_to_additive,
    _transform_fields_to_preventive,
    _transform_fields_to_subtractive,
    _transform_model_to_editor_primary_sources,
    _transform_model_to_input_config,
    _transform_model_values_to_editor_values,
    get_required_mergeable_field_names,
    transform_fields_to_rule_set,
    transform_fields_to_suggestion_payload,
    transform_models_to_fields,
    transform_publish_targets_to_workflow,
    transform_suggestion_response,
    transform_validation_error_to_messages,
    transform_workflow_to_publish_targets,
)
from mex.common.fields import MERGEABLE_FIELDS_BY_CLASS_NAME
from mex.common.models import (
    MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
    MEX_PRIMARY_SOURCE_STABLE_TARGET_ID,
    AdditiveActivity,
    AdditiveContactPoint,
    AdditivePerson,
    AdditiveResource,
    AnyAdditiveModel,
    AnyExtractedModel,
    AnyMergedModel,
    AnyPreventiveModel,
    AnyRuleModel,
    AnySubtractiveModel,
    AnyWorkflowModel,
    ExtractedContactPoint,
    ExtractedPerson,
    ExtractedResource,
    MergedConsent,
    MergedContactPoint,
    PreventivePerson,
    SubtractiveActivity,
    SubtractiveConsent,
    SubtractivePerson,
    WorkflowContactPoint,
)
from mex.common.models.person import EmailStr
from mex.common.types import (
    AccessRestriction,
    ConsentStatus,
    ConsentType,
    Frequency,
    Identifier,
    License,
    Link,
    LinkLanguage,
    MergedActivityIdentifier,
    MergedContactPointIdentifier,
    MergedPersonIdentifier,
    MergedPrimarySourceIdentifier,
    PublishingTarget,
    ResourceCreationMethod,
    TemporalEntityPrecision,
    Text,
    TextLanguage,
    Theme,
    Year,
    YearMonthDayTime,
)


def _strip_uids(obj: object) -> object:
    """Drop the generated editor value uids from a model dump."""
    if isinstance(obj, dict):
        return {k: _strip_uids(v) for k, v in obj.items() if k != "uid"}
    if isinstance(obj, list):
        return [_strip_uids(v) for v in obj]
    return obj


def _dump_without_uids(model: BaseModel) -> object:
    """Dump a model without the generated editor value uids."""
    return _strip_uids(model.model_dump())


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (
            ExtractedContactPoint(
                email="info@rki.de",
                hadPrimarySource=MergedPrimarySourceIdentifier(
                    "gGdOIbDIHRt35He616Fv5q"
                ),
                identifierInPrimarySource="info",
            ),
            MergedPrimarySourceIdentifier("gGdOIbDIHRt35He616Fv5q"),
        ),
        (
            MergedContactPoint(
                identifier=MergedContactPointIdentifier("t35He616Fv5qxGdOIbDiHR"),
                email="info@rki.de",
            ),
            MEX_PRIMARY_SOURCE_STABLE_TARGET_ID,
        ),
        (
            AdditiveContactPoint(
                email="example@rki.de",
            ),
            MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
        ),
    ],
)
def test_get_primary_source_id_from_model(
    model: AnyExtractedModel | AnyMergedModel | AnyRuleModel,
    expected: MergedPrimarySourceIdentifier,
) -> None:
    primary_source_id = _get_primary_source_id_from_model(model)
    assert primary_source_id == expected


def test_get_primary_source_id_from_model_error() -> None:
    with pytest.raises(RuntimeError, match="Cannot get primary source ID for model"):
        _get_primary_source_id_from_model(Text(value="won't work"))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("model", "field_name", "subtractive", "expected"),
    [
        (
            MergedConsent(
                identifier=MergedContactPointIdentifier.generate(),
                hasConsentStatus=ConsentStatus.VALID_FOR_PROCESSING,
                hasDataSubject=MergedPersonIdentifier.generate(),
                isIndicatedAtTime=YearMonthDayTime("2022-09-30T20:48:35Z"),
            ),
            "hasConsentStatus",
            SubtractiveConsent(),
            [
                EditorValue(
                    text="ConsentStatus",
                    badge=ConsentStatus.VALID_FOR_PROCESSING.name,
                )
            ],
        ),
        (
            ExtractedPerson(
                identifierInPrimarySource="example",
                hadPrimarySource=MergedPrimarySourceIdentifier.generate(),
                fullName=["Example, Name", "Dr. Example"],
            ),
            "fullName",
            SubtractivePerson(),
            [
                EditorValue(text="Example, Name"),
                EditorValue(text="Dr. Example"),
            ],
        ),
        (
            AdditiveActivity(
                succeeds=[
                    MergedActivityIdentifier("gGdOIbDIHRt35He616Fv5q"),
                ]
            ),
            "succeeds",
            SubtractiveActivity(
                isPartOfActivity=[MergedActivityIdentifier("doesNotMatter000000000")]
            ),
            [
                EditorValue(
                    href="/item/gGdOIbDIHRt35He616Fv5q",
                    identifier="gGdOIbDIHRt35He616Fv5q",
                ),
            ],
        ),
        (
            AdditiveActivity(
                documentation=[
                    Link(
                        url="http://example",
                        title="Example Homepage",
                        language=LinkLanguage.EN,
                    ),
                    Link(url="http://pavyzdys"),
                ]
            ),
            "documentation",
            SubtractiveActivity(
                documentation=[
                    Link(
                        url="http://example",
                        title="Example Homepage",
                        language=LinkLanguage.EN,
                    ),
                ]
            ),
            [
                EditorValue(
                    text="Example Homepage",
                    badge=LinkLanguage.EN.name,
                    href="http://example",
                    external=True,
                    enabled=False,
                ),
                EditorValue(
                    href="http://pavyzdys", external=True, badge=LANGUAGE_VALUE_NONE
                ),
            ],
        ),
    ],
    ids=["single value", "list", "irrelevant subtractive", "subtractive applied"],
)
def test_transform_model_values_to_editor_values(
    model: AnyExtractedModel | AnyMergedModel | AnyAdditiveModel,
    field_name: str,
    subtractive: AnySubtractiveModel,
    expected: list[EditorValue],
) -> None:
    editor_value = _transform_model_values_to_editor_values(
        model, field_name, subtractive
    )
    assert editor_value == expected


@pytest.mark.parametrize(
    (
        "entity_type",
        "stem_type",
        "field_name",
        "expected",
    ),
    [
        pytest.param(
            "AdditiveActivity",
            "Activity",
            "fundingProgram",
            InputConfig(
                editable_text=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="string field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "created",
            InputConfig(
                badge_default="year",
                badge_options=[e.value for e in TemporalEntityPrecision],
                badge_titles=["TemporalEntityPrecision"],
                editable_badge=True,
                editable_text=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="temporal entity field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "temporal",
            InputConfig(
                editable_text=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="temporal or string field",
        ),
        pytest.param(
            "AdditiveContactPoint",
            "ContactPoint",
            "email",
            InputConfig(editable_text=True, allow_additive=True),
            id="email field",
        ),  # stopgap: MX-1766
        pytest.param(
            "AdditivePerson",
            "Person",
            "affiliation",
            InputConfig(
                editable_identifier=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="reference field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "license",
            InputConfig(
                badge_default=License[
                    "CREATIVE_COMMONS_ATTRIBUTION_4_0_INTERNATIONAL"
                ].name,
                badge_options=[
                    License.CREATIVE_COMMONS_ATTRIBUTION_4_0_INTERNATIONAL.name
                ],
                badge_titles=["License"],
                editable_badge=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="vocabulary field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "documentation",
            InputConfig(
                badge_options=[
                    LinkLanguage.DE.name,
                    LinkLanguage.EN.name,
                    LinkLanguage.FR.name,
                    LinkLanguage.ES.name,
                    LinkLanguage.RU.name,
                    LANGUAGE_VALUE_NONE,
                ],
                badge_default=LANGUAGE_VALUE_NONE,
                badge_titles=["LinkLanguage"],
                editable_href=True,
                editable_badge=True,
                editable_text=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="link field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "hasLegalBasis",
            InputConfig(
                badge_options=[
                    TextLanguage.DE.name,
                    TextLanguage.EN.name,
                    TextLanguage.FR.name,
                    TextLanguage.ES.name,
                    TextLanguage.RU.name,
                    LANGUAGE_VALUE_NONE,
                ],
                badge_default=LANGUAGE_VALUE_NONE,
                editable_href=True,
                editable_badge=True,
                editable_text=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
                text_or_link=True,
            ),
            id="text or link field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "keyword",
            InputConfig(
                badge_options=[
                    TextLanguage.DE.name,
                    TextLanguage.EN.name,
                    TextLanguage.FR.name,
                    TextLanguage.ES.name,
                    TextLanguage.RU.name,
                    LANGUAGE_VALUE_NONE,
                ],
                badge_default=LANGUAGE_VALUE_NONE,
                badge_titles=["TextLanguage"],
                editable_badge=True,
                editable_text=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="text field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "alternativeTitle",
            InputConfig(
                badge_options=[
                    TextLanguage.DE.name,
                    TextLanguage.EN.name,
                    TextLanguage.FR.name,
                    TextLanguage.ES.name,
                    TextLanguage.RU.name,
                    LANGUAGE_VALUE_NONE,
                ],
                badge_default=LANGUAGE_VALUE_NONE,
                badge_titles=["TextLanguage"],
                editable_badge=True,
                editable_text=True,
                allow_additive=True,
                render_textarea=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="text area field",
        ),
        pytest.param(
            "AdditiveResource",
            "Resource",
            "minTypicalAge",
            InputConfig(
                editable_text=True,
                allow_additive=True,
                allow_subtractive=True,
                allow_preventive=True,
            ),
            id="integer field",
        ),
        pytest.param(
            "AdditiveResource", "Resource", "unknown", InputConfig(), id="unknown field"
        ),
        pytest.param(
            "ExtractedPerson",
            "Person",
            "identifierInPrimarySource",
            InputConfig(
                editable_text=False,
                editable_badge=False,
                editable_identifier=False,
                editable_href=False,
                allow_additive=False,
                allow_subtractive=False,
                allow_preventive=False,
            ),
            id="final field identifierInPrimarySource",
        ),
    ],
)
def test_transform_model_to_input_config(
    entity_type: str,
    stem_type: str,
    field_name: str,
    expected: InputConfig,
) -> None:
    input_config = _transform_model_to_input_config(
        field_name,
        entity_type,
        stem_type,
        True,  # noqa: FBT003
    )
    assert input_config == expected


@pytest.mark.parametrize(
    ("extracted_items", "is_present"),
    [
        ([], False),
        (
            [
                ExtractedPerson(
                    fullName=["Test Person"],
                    identifierInPrimarySource="person-000",
                    hadPrimarySource=MEX_PRIMARY_SOURCE_STABLE_TARGET_ID,
                )
            ],
            True,
        ),
    ],
)
def test_id_shown_with_extracted_items(
    extracted_items: list[AnyExtractedModel], *, is_present: bool
) -> None:
    editor_fields = transform_models_to_fields(
        extracted_items=extracted_items,
        additive=AdditivePerson(),
        subtractive=SubtractivePerson(),
        preventive=PreventivePerson(),
    )

    field_names = [field.name for field in editor_fields]

    if is_present:
        assert "identifierInPrimarySource" in field_names
    else:
        assert "identifierInPrimarySource" not in field_names


@pytest.mark.parametrize(
    (
        "model",
        "subtractive",
        "preventive",
        "expected_given_name",
        "expected_family_name",
    ),
    [
        (
            ExtractedPerson(
                fullName=["Test Person"],
                identifierInPrimarySource="example",
                hadPrimarySource=MergedPrimarySourceIdentifier("primarySourceId"),
                givenName=["Example"],
            ),
            SubtractivePerson(),
            PreventivePerson(),
            [
                EditorPrimarySource(
                    name=EditorValue(
                        identifier="primarySourceId",
                        href="/item/primarySourceId",
                    ),
                    identifier=MergedPrimarySourceIdentifier("primarySourceId"),
                    editor_values=[EditorValue(text="Example")],
                    input_config=InputConfig(),
                    enabled=True,
                )
            ],
            [
                EditorPrimarySource(
                    name=EditorValue(
                        identifier="primarySourceId",
                        href="/item/primarySourceId",
                    ),
                    identifier=MergedPrimarySourceIdentifier("primarySourceId"),
                    editor_values=[],
                    input_config=InputConfig(),
                    enabled=True,
                )
            ],
        ),
        (
            ExtractedPerson(
                fullName=["Test Person"],
                identifierInPrimarySource="given-family",
                hadPrimarySource=MergedPrimarySourceIdentifier("primarySourceId"),
                givenName=["Given", "Gegeben"],
                familyName=["Family"],
            ),
            SubtractivePerson(
                givenName=["Gegeben"],
            ),
            PreventivePerson(
                familyName=[MergedPrimarySourceIdentifier("primarySourceId")]
            ),
            [
                EditorPrimarySource(
                    name=EditorValue(
                        identifier="primarySourceId",
                        href="/item/primarySourceId",
                    ),
                    identifier=MergedPrimarySourceIdentifier("primarySourceId"),
                    editor_values=[
                        EditorValue(text="Given"),
                        EditorValue(
                            text="Gegeben",
                            enabled=False,
                        ),
                    ],
                    input_config=InputConfig(),
                    enabled=True,
                )
            ],
            [
                EditorPrimarySource(
                    name=EditorValue(
                        identifier="primarySourceId",
                        href="/item/primarySourceId",
                    ),
                    identifier=MergedPrimarySourceIdentifier("primarySourceId"),
                    editor_values=[EditorValue(text="Family")],
                    input_config=InputConfig(),
                    enabled=False,
                )
            ],
        ),
    ],
    ids=["without rules", "with rules"],
)
def test_transform_model_to_editor_primary_sources(
    model: AnyExtractedModel | AnyAdditiveModel,
    subtractive: AnySubtractiveModel,
    preventive: AnyPreventiveModel,
    expected_given_name: list[EditorPrimarySource],
    expected_family_name: list[EditorPrimarySource],
) -> None:
    given_name = EditorField(
        name="givenName", primary_sources=[], is_required=False, value_type=["str"]
    )
    family_name = EditorField(
        name="familyName", primary_sources=[], is_required=False, value_type=["str"]
    )
    fields_by_name = {"givenName": given_name, "familyName": family_name}

    _transform_model_to_editor_primary_sources(
        fields_by_name, model, subtractive, preventive
    )

    assert given_name.primary_sources == expected_given_name
    assert family_name.primary_sources == expected_family_name


def test_transform_models_to_fields() -> None:
    editor_fields = transform_models_to_fields(
        [
            ExtractedPerson(
                fullName=["Test Person"],
                email=["person000@rki.de"],
                hadPrimarySource=MEX_PRIMARY_SOURCE_STABLE_TARGET_ID,
                identifierInPrimarySource="person-000",
            )
        ],
        additive=AdditivePerson(givenName=["Good"]),
        subtractive=SubtractivePerson(givenName=["Bad"]),
        preventive=PreventivePerson(memberOf=[MEX_PRIMARY_SOURCE_STABLE_TARGET_ID]),
    )
    # identifierInPrimarySource is NOT in MERGEABLE_FIELDS_BY_CLASS_NAME and has to be added
    assert len(editor_fields) == len(MERGEABLE_FIELDS_BY_CLASS_NAME["MergedPerson"]) + 1
    fields_by_name = {f.name: f for f in editor_fields}
    assert _dump_without_uids(fields_by_name["givenName"]) == {
        "is_required": False,
        "value_type": ["str"],
        "name": "givenName",
        "primary_sources": [
            {
                "name": {
                    "text": None,
                    "identifier": f"{MEX_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                    "badge": None,
                    "being_edited": False,
                    "href": f"/item/{MEX_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                    "external": False,
                    "enabled": True,
                },
                "identifier": f"{MEX_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                "input_config": {
                    "badge_default": None,
                    "badge_options": [],
                    "badge_titles": [],
                    "editable_href": False,
                    "editable_badge": False,
                    "editable_identifier": False,
                    "editable_text": False,
                    "allow_additive": False,
                    "render_textarea": False,
                    "allow_subtractive": True,
                    "allow_preventive": True,
                    "text_or_link": False,
                },
                "editor_values": [],
                "enabled": True,
            },
            {
                "name": {
                    "text": None,
                    "identifier": MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
                    "badge": None,
                    "being_edited": False,
                    "href": f"/item/{MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                    "external": False,
                    "enabled": True,
                },
                "identifier": MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
                "input_config": {
                    "badge_default": None,
                    "badge_options": [],
                    "badge_titles": [],
                    "editable_href": False,
                    "editable_badge": False,
                    "editable_identifier": False,
                    "editable_text": True,
                    "allow_additive": True,
                    "render_textarea": False,
                    "allow_subtractive": True,
                    "allow_preventive": True,
                    "text_or_link": False,
                },
                "editor_values": [
                    {
                        "text": "Good",
                        "badge": None,
                        "being_edited": False,
                        "href": None,
                        "identifier": None,
                        "external": False,
                        "enabled": True,
                    }
                ],
                "enabled": True,
            },
        ],
    }
    assert _dump_without_uids(fields_by_name["memberOf"]) == {
        "is_required": False,
        "value_type": ["MergedOrganizationalUnit"],
        "name": "memberOf",
        "primary_sources": [
            {
                "name": {
                    "text": None,
                    "identifier": f"{MEX_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                    "badge": None,
                    "being_edited": False,
                    "href": f"/item/{MEX_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                    "external": False,
                    "enabled": True,
                },
                "identifier": f"{MEX_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                "input_config": {
                    "badge_default": None,
                    "badge_options": [],
                    "badge_titles": [],
                    "editable_href": False,
                    "editable_badge": False,
                    "editable_identifier": False,
                    "editable_text": False,
                    "allow_additive": False,
                    "render_textarea": False,
                    "allow_subtractive": True,
                    "allow_preventive": True,
                    "text_or_link": False,
                },
                "editor_values": [],
                "enabled": False,
            },
            {
                "name": {
                    "text": None,
                    "identifier": MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
                    "badge": None,
                    "being_edited": False,
                    "href": f"/item/{MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID}",
                    "external": False,
                    "enabled": True,
                },
                "identifier": MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
                "input_config": {
                    "badge_default": None,
                    "badge_options": [],
                    "badge_titles": [],
                    "editable_href": False,
                    "editable_badge": False,
                    "editable_identifier": True,
                    "editable_text": False,
                    "allow_additive": True,
                    "render_textarea": False,
                    "allow_subtractive": True,
                    "allow_preventive": True,
                    "text_or_link": False,
                },
                "editor_values": [],
                "enabled": True,
            },
        ],
    }


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        (
            EditorField(
                name="unknownField",
                is_required=False,
                value_type=[],
                primary_sources=[
                    EditorPrimarySource(
                        enabled=True,
                        input_config=InputConfig(),
                        editor_values=[],
                        name=EditorValue(text="No Input Config"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource000000"),
                    )
                ],
            ),
            {},
        ),
        (
            EditorField(
                name="familyName",
                is_required=False,
                value_type=["str"],
                primary_sources=[
                    EditorPrimarySource(
                        enabled=True,
                        input_config=InputConfig(editable_text=True),
                        name=EditorValue(text="PS2"),
                        identifier=MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
                        editor_values=[
                            EditorValue(text="Duplicate"),
                            EditorValue(text="Duplicate"),
                        ],
                    ),
                ],
            ),
            {"familyName": ["Duplicate"]},
        ),
    ],
)
def test_transform_fields_to_additive(
    field: EditorField, expected: dict[str, object]
) -> None:
    additive = _transform_fields_to_additive([field], "Person")
    assert additive == expected


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        (
            EditorField(
                name="unknownField",
                is_required=False,
                value_type=[],
                primary_sources=[
                    EditorPrimarySource(
                        enabled=True,
                        input_config=InputConfig(),
                        editor_values=[],
                        name=EditorValue(text="Enabled Primary Source"),
                        identifier=MergedPrimarySourceIdentifier(
                            "enabledPrimarySourceId"
                        ),
                    )
                ],
            ),
            {},
        ),
        (
            EditorField(
                name="familyName",
                is_required=False,
                value_type=["str"],
                primary_sources=[
                    EditorPrimarySource(
                        enabled=True,
                        input_config=InputConfig(),
                        editor_values=[],
                        name=EditorValue(text="Enabled Primary Source"),
                        identifier=MergedPrimarySourceIdentifier(
                            "enabledPrimarySourceId"
                        ),
                    ),
                    EditorPrimarySource(
                        enabled=False,
                        input_config=InputConfig(),
                        editor_values=[],
                        name=EditorValue(text="Prevented Primary Source"),
                        identifier=MergedPrimarySourceIdentifier(
                            "preventedPrimarySrcId"
                        ),
                    ),
                ],
            ),
            {"familyName": ["preventedPrimarySrcId"]},
        ),
    ],
)
def test_transform_fields_to_preventive(
    field: EditorField, expected: dict[str, object]
) -> None:
    preventive = _transform_fields_to_preventive([field], "Person")
    assert preventive == expected


@pytest.mark.parametrize(
    ("editor_value", "field_name", "class_name", "stem_type", "expected"),
    [
        (
            EditorValue(
                text="Titel", badge=LinkLanguage.DE.name, href="https://beispiel"
            ),
            "documentation",
            "AdditiveResource",
            "Resource",
            Link(url="https://beispiel", language=LinkLanguage.DE, title="Titel"),
        ),
        (
            EditorValue(text="Beispiel Text", badge=TextLanguage.DE.name),
            "alternativeName",
            "AdditiveOrganization",
            "Organization",
            Text(language=TextLanguage.DE, value="Beispiel Text"),
        ),
        (
            EditorValue(text="Text", badge=LANGUAGE_VALUE_NONE),
            "alternativeTitle",
            "AdditivePrimarySource",
            "PrimarySource",
            Text(language=None, value="Text"),
        ),
        (
            EditorValue(
                text="Gesetz",
                badge=LinkLanguage.DE.name,
                href="https://gesetz",
                external=True,
            ),
            "hasLegalBasis",
            "AdditiveResource",
            "Resource",
            Link(url="https://gesetz", language=LinkLanguage.DE, title="Gesetz"),
        ),
        (
            EditorValue(text="Einwilligung", badge=TextLanguage.DE.name),
            "hasLegalBasis",
            "AdditiveResource",
            "Resource",
            Text(language=TextLanguage.DE, value="Einwilligung"),
        ),
        (
            EditorValue(text="Consent", badge=LANGUAGE_VALUE_NONE, href=""),
            "hasLegalBasis",
            "SubtractiveResource",
            "Resource",
            Text(language=None, value="Consent"),
        ),
        (
            EditorValue(text="Gesetz", badge=LANGUAGE_VALUE_NONE, external=True),
            "hasLegalBasis",
            "AdditiveResource",
            "Resource",
            "Gesetz",
        ),
        (
            EditorValue(text="ConsentType", badge=ConsentType.EXPRESSED_CONSENT.name),
            "hasConsentType",
            "AdditiveConsent",
            "Consent",
            ConsentType.EXPRESSED_CONSENT,
        ),
        (
            EditorValue(),
            "accrualPeriodicity",
            "AdditiveResource",
            "Resource",
            Frequency.TRIENNIAL,
        ),
        (
            EditorValue(text="2004", badge="year"),
            "start",
            "AdditiveActivity",
            "Activity",
            Year(2004),
        ),
        (
            EditorValue(text="Funds for Funding e.V."),
            "fundingProgram",
            "AdditiveActivity",
            "Activity",
            "Funds for Funding e.V.",
        ),
        (
            EditorValue(identifier="abcdefhijkglmno"),
            "hadPrimarySource",
            "ExtractedActivity",
            "Activity",
            "abcdefhijkglmno",
        ),
        (
            EditorValue(identifier="abcdefhijkglmno", text="foo"),
            "hadPrimarySource",
            "ExtractedActivity",
            "Activity",
            "abcdefhijkglmno",
        ),
    ],
    ids=[
        "link",
        "text",
        "textNoneLang",
        "textOrLink_link",
        "textOrLink_text",
        "textOrLink_emptyHref",
        "textOrLink_linkWithoutUrl",
        "vocab",
        "default_vocab",
        "temporal",
        "string",
        "identifier",
        "resolved_identifier",
    ],
)
def test_transform_editor_value_to_model_value(
    editor_value: EditorValue,
    field_name: str,
    class_name: str,
    stem_type: str,
    expected: object,
) -> None:
    input_config = _transform_model_to_input_config(
        field_name,
        class_name,
        stem_type,
        True,  # noqa: FBT003
    )
    assert input_config

    model_value = _transform_editor_value_to_model_value(
        editor_value,
        field_name,
        class_name,
        input_config,
    )
    assert model_value == expected


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        (
            EditorField(
                name="unknownField",
                is_required=False,
                value_type=[],
                primary_sources=[
                    EditorPrimarySource(
                        name=EditorValue(text="Primary Source 1"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource001"),
                        editor_values=[],
                        input_config=InputConfig(),
                        enabled=True,
                    )
                ],
            ),
            {},
        ),
        (
            EditorField(
                name="familyName",
                is_required=False,
                value_type=["str"],
                primary_sources=[
                    EditorPrimarySource(
                        name=EditorValue(text="Primary Source 1"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource001"),
                        editor_values=[
                            EditorValue(text="active", enabled=True),
                            EditorValue(text="inactive", enabled=False),
                        ],
                        input_config=InputConfig(),
                        enabled=True,
                    ),
                    EditorPrimarySource(
                        name=EditorValue(text="Primary Source 2"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource002"),
                        editor_values=[
                            EditorValue(text="inactive", enabled=False),
                            EditorValue(text="another inactive", enabled=False),
                        ],
                        input_config=InputConfig(),
                        enabled=True,
                    ),
                ],
            ),
            {"familyName": ["inactive", "another inactive"]},
        ),
    ],
)
def test_transform_fields_to_subtractive(
    field: EditorField, expected: dict[str, object]
) -> None:
    subtractive = _transform_fields_to_subtractive([field], "Person")
    assert subtractive == expected


def test_transform_fields_to_rule_set() -> None:
    rule_set_request = transform_fields_to_rule_set(
        "Person",
        [
            EditorField(
                name="givenName",
                is_required=False,
                value_type=["str"],
                primary_sources=[
                    EditorPrimarySource(
                        name=EditorValue(text="Enabled Primary Source"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource001"),
                        editor_values=[],
                        input_config=InputConfig(),
                        enabled=True,
                    ),
                    EditorPrimarySource(
                        name=EditorValue(text="Prevented Primary Source"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource002"),
                        editor_values=[],
                        enabled=False,
                        input_config=InputConfig(),
                    ),
                ],
            ),
            EditorField(
                name="familyName",
                is_required=False,
                value_type=["str"],
                primary_sources=[
                    EditorPrimarySource(
                        name=EditorValue(text="Primary Source 1"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource001"),
                        editor_values=[
                            EditorValue(text="active", enabled=True),
                            EditorValue(text="inactive", enabled=False),
                        ],
                        input_config=InputConfig(),
                        enabled=True,
                    ),
                    EditorPrimarySource(
                        name=EditorValue(text="Primary Source 2"),
                        identifier=MergedPrimarySourceIdentifier("PrimarySource002"),
                        editor_values=[
                            EditorValue(text="another inactive", enabled=False),
                        ],
                        input_config=InputConfig(),
                        enabled=True,
                    ),
                    EditorPrimarySource(
                        name=EditorValue(text="Primary Source 3"),
                        identifier=MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
                        editor_values=[
                            EditorValue(text="SomeName", enabled=True),
                        ],
                        input_config=InputConfig(editable_text=True),
                        enabled=True,
                    ),
                ],
            ),
        ],
    )
    assert rule_set_request.entityType == "PersonRuleSetRequest"
    assert rule_set_request.model_dump(exclude_defaults=True) == {
        "additive": {
            "familyName": ["SomeName"],
        },
        "subtractive": {
            "familyName": ["inactive", "another inactive"],
        },
        "preventive": {
            "givenName": ["PrimarySource002"],
        },
    }


def test_transform_validation_error_to_messages() -> None:
    messages = []
    try:
        AdditivePerson(email="OOPS")
    except ValidationError as error:
        messages = transform_validation_error_to_messages(error)
    else:
        pytest.fail("Expected validation to fail.")
    assert messages == [
        ValidationMessage(
            field_name="0",
            message=f"String should match pattern '{get_args(EmailStr)[1].metadata[0].pattern}'",
            input="OOPS",
        )
    ]


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (
            AdditiveResource(
                accessRestriction=AccessRestriction.OPEN,
                contact=[Identifier.generate(seed=999)],
                unitInCharge=[Identifier.generate(seed=999)],
                theme=[Theme.PUBLIC_HEALTH],
                title=[Text(value="Dummy resource")],
            ),
            [
                "accessRestriction",
                "contact",
                "resourceCreationMethod",
                "theme",
                "title",
                "unitInCharge",
            ],
        ),
        (
            ExtractedResource(
                identifierInPrimarySource="r1",
                resourceCreationMethod=[ResourceCreationMethod.OTHER],
                hadPrimarySource=Identifier.generate(seed=42),
                accessRestriction=AccessRestriction.OPEN,
                contact=[Identifier.generate(seed=999)],
                unitInCharge=[Identifier.generate(seed=999)],
                theme=[Theme.PUBLIC_HEALTH],
                title=[Text(value="Dummy resource")],
            ),
            [
                "accessRestriction",
                "contact",
                "resourceCreationMethod",
                "theme",
                "title",
                "unitInCharge",
            ],
        ),
        (
            ExtractedPerson(
                fullName=["Test Person"],
                email=["person000@rki.de"],
                hadPrimarySource=MEX_PRIMARY_SOURCE_STABLE_TARGET_ID,
                identifierInPrimarySource="person-000",
            ),
            ["fullName"],
        ),
    ],
)
def test_get_required_field_names(
    model: AnyExtractedModel | AnyAdditiveModel,
    expected: list[str],
) -> None:
    required = get_required_mergeable_field_names(model)
    assert expected == required


@pytest.mark.parametrize(
    ("workflow", "stem_type", "targets"),
    [
        (
            WorkflowContactPoint(
                forbiddenPublishingTarget=[
                    PublishingTarget.INVENIO,
                    PublishingTarget.DATENKOMPASS,
                ]
            ),
            "ContactPoint",
            [
                PublishTarget(
                    identifier=PublishingTarget.INVENIO.value,
                    label=PublishingTarget.INVENIO.name,
                    enabled=False,
                ),
                PublishTarget(
                    identifier=PublishingTarget.DATENKOMPASS.value,
                    label=PublishingTarget.DATENKOMPASS.name,
                    enabled=False,
                ),
            ],
        ),
        (
            WorkflowContactPoint(
                forbiddenPublishingTarget=[
                    PublishingTarget.INVENIO,
                ]
            ),
            "ContactPoint",
            [
                PublishTarget(
                    identifier=PublishingTarget.INVENIO.value,
                    label=PublishingTarget.INVENIO.name,
                    enabled=False,
                ),
                PublishTarget(
                    identifier=PublishingTarget.DATENKOMPASS.value,
                    label=PublishingTarget.DATENKOMPASS.name,
                    enabled=True,
                ),
            ],
        ),
        (
            WorkflowContactPoint(forbiddenPublishingTarget=[]),
            "ContactPoint",
            [
                PublishTarget(
                    identifier=PublishingTarget.INVENIO.value,
                    label=PublishingTarget.INVENIO.name,
                    enabled=True,
                ),
                PublishTarget(
                    identifier=PublishingTarget.DATENKOMPASS.value,
                    label=PublishingTarget.DATENKOMPASS.name,
                    enabled=True,
                ),
            ],
        ),
    ],
)
def test_workflow_to_publish_targets_and_vice_versa(
    workflow: AnyWorkflowModel | None, stem_type: str, targets: list[PublishTarget]
) -> None:
    assert transform_workflow_to_publish_targets(workflow) == targets
    assert transform_publish_targets_to_workflow(stem_type, targets) == workflow


def test_no_workflow_to_all_publish_targets_enabled() -> None:
    expected_targets = [
        PublishTarget(
            identifier=target.value,
            label=target.name,
            enabled=True,
        )
        for target in PublishingTarget
    ]
    assert transform_workflow_to_publish_targets(None) == expected_targets


def _suggestion_field(
    name: str,
    editor_values: list[EditorValue],
    input_config: InputConfig | None = None,
    primary_source_identifier: str = MEX_EDITOR_PRIMARY_SOURCE_STABLE_TARGET_ID,
    *,
    enabled: bool = True,
) -> EditorField:
    return EditorField(
        name=name,
        is_required=False,
        value_type=[],
        primary_sources=[
            EditorPrimarySource(
                name=EditorValue(text="Primary Source"),
                identifier=MergedPrimarySourceIdentifier(primary_source_identifier),
                editor_values=editor_values,
                input_config=input_config or InputConfig(),
                enabled=enabled,
            )
        ],
    )


def test_transform_fields_to_suggestion_payload() -> None:
    payload = transform_fields_to_suggestion_payload(
        "Resource",
        [
            _suggestion_field(
                "title", [EditorValue(text="Influenza", badge=LANGUAGE_VALUE_NONE)]
            ),
            # values from other primary sources count towards the draft, too
            _suggestion_field(
                "theme",
                [EditorValue(text="Theme", badge="PUBLIC_HEALTH")],
                primary_source_identifier="PrimarySource001",
            ),
            # disabled sources and values do not
            _suggestion_field(
                "keyword",
                [EditorValue(text="ignored")],
                primary_source_identifier="PrimarySource002",
                enabled=False,
            ),
            _suggestion_field(
                "alternativeTitle", [EditorValue(text="ignored", enabled=False)]
            ),
            # empty values that are still being typed are skipped
            _suggestion_field("description", [EditorValue(being_edited=True)]),
        ],
        exclude_identifier="bFQoRhcVH5DHUu",
    )

    assert payload == {
        "additive": {
            "$type": "AdditiveResource",
            "title": [{"value": "Influenza"}],
            "theme": ["https://mex.rki.de/item/theme-1"],
        },
        "excludeIdentifier": "bFQoRhcVH5DHUu",
        "limit": 3,
    }


def test_transform_fields_to_suggestion_payload_invalid() -> None:
    payload = transform_fields_to_suggestion_payload(
        "Resource",
        [
            _suggestion_field(
                "created",
                [EditorValue(text="not a date", badge="day")],
            )
        ],
        exclude_identifier=None,
    )

    assert payload is None


def test_transform_suggestion_response() -> None:
    chips = transform_suggestion_response(
        "Resource",
        {
            "entityType": "MergedResource",
            "cohortSize": 16,
            "neighbourhoodSize": 4,
            "suggestions": [
                {
                    "field": "theme",
                    "candidates": [
                        {
                            "value": "https://mex.rki.de/item/theme-11",
                            "confidence": 0.75,
                            "support": 12,
                        },
                        {
                            "value": "https://mex.rki.de/item/unknown-1",
                            "confidence": 0.5,
                            "support": 3,
                        },
                    ],
                    "sampleSize": 16,
                    "source": "cohort",
                },
                {
                    "field": "language",
                    "candidates": [],
                    "sampleSize": 0,
                    "source": "corpus",
                },
            ],
        },
    )

    assert chips == {
        "theme": [
            SuggestionChip(
                badge="INFECTIOUS_DISEASES_AND_EPIDEMIOLOGY",
                confidence=0.75,
                percent=75,
                support=12,
                sample_size=16,
            )
        ]
    }
