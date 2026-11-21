from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.directory.csv_import import HEADER, parse_people_csv
from neuroproctor.modules.directory.models import PersonCreate, SupportWrite

VALID = (
    "external_subject,kind,display_name,reference\nsynthetic-1,student,Synthetic Student,SYN_1\n"
)


def test_csv_valid_unicode_and_quoted_name() -> None:
    result = parse_people_csv(VALID.replace("Synthetic Student", '"Synthetic, Student"'))
    assert len(result) == 1 and result[0].display_name == "Synthetic, Student"
    assert result[0].external_subject == "synthetic-1"
    assert parse_people_csv(VALID.replace("Synthetic Student", "طالب"))[0].display_name == "طالب"


@pytest.mark.parametrize(
    "data",
    [
        "",
        ",".join(HEADER),
        VALID.replace("reference", "institution_id"),
        VALID + "synthetic-1,student,Duplicate,SYN_2\n",
        VALID + "synthetic-2,student,Duplicate,SYN_1\n",
        VALID.replace("student", "university_admin"),
        VALID.replace("Synthetic Student", '"unclosed'),
        VALID.replace("Synthetic Student", '"two\nlines"'),
        VALID.replace("Synthetic Student", "=1+1"),
        VALID.replace("Synthetic Student", "@formula"),
        VALID.replace("Synthetic Student", "\u202econcealed"),
        VALID.replace("synthetic-1", "../../subject"),
        VALID.replace("SYN_1", "small-lowercase"),
        VALID.replace("SYN_1", "x" * 100),
        VALID.replace("Synthetic Student", "x" * 121),
        VALID + "extra,staff,Name,REF,extra\n",
        VALID.replace("Synthetic Student", "\x00name"),
        "x" * 48001,
        "طالب" * 16000,
        ",".join(HEADER) + "\n" + "".join(f"sub{i},student,Name,SYN_{i}\n" for i in range(51)),
    ],
    ids=lambda data: f"malformed_size_{len(data)}",
)
def test_invalid_csv_is_bounded_and_never_reflects_cells(data: str) -> None:
    with pytest.raises(ApiError) as error:
        parse_people_csv(data)
    assert error.value.code == "CSV_INVALID" and error.value.status_code == 422
    assert error.value.message == "CSV does not match the bounded import contract"


@pytest.mark.parametrize(
    "extra", ["institution_id", "role", "is_admin", "email", "password", "requires_support"]
)
def test_person_mass_assignment_rejected(extra: str) -> None:
    with pytest.raises(ValidationError):
        PersonCreate.model_validate(
            {
                "external_subject": "synthetic",
                "kind": "student",
                "display_name": "Synthetic",
                "reference": "SYN_1",
                extra: "untrusted",
            }
        )


def test_support_booleans_are_strict_and_no_medical_notes() -> None:
    for bad in ({"requires_support": "true"}, {"diagnosis": "not collected"}):
        with pytest.raises(ValidationError):
            SupportWrite.model_validate(
                {
                    "requires_support": False,
                    "supervised_alternative": False,
                    "expected_revision": 0,
                    **bad,
                }
            )


def test_directory_openapi_contract() -> None:
    schema = (
        TestClient(create_app(Settings(environment="test", oidc_issuer=None)))
        .get("/openapi.json")
        .json()
    )
    paths = {p for p in schema["paths"] if p.startswith("/api/v1/directory/")}
    assert paths == {
        "/api/v1/directory/institution",
        "/api/v1/directory/people",
        "/api/v1/directory/people/{person_id}",
        "/api/v1/directory/people/{person_id}/support",
        "/api/v1/directory/rosters",
        "/api/v1/directory/rosters/{roster_id}",
        "/api/v1/directory/rosters/{roster_id}/members",
        "/api/v1/directory/rosters/{roster_id}/members/{person_id}",
        "/api/v1/directory/imports",
    }
    shapes = schema["components"]["schemas"]
    assert set(shapes["PersonCreate"]["properties"]) == {
        "external_subject",
        "kind",
        "display_name",
        "reference",
    }
    assert shapes["PersonCreate"]["additionalProperties"] is False
    assert not {"requires_support", "supervised_alternative", "external_subject"} & set(
        shapes["Person"]["properties"]
    )


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/institution"),
        ("PUT", "/institution"),
        ("DELETE", "/institution"),
        ("GET", "/people"),
        ("POST", "/people"),
        ("GET", f"/people/{uuid4()}"),
        ("PATCH", f"/people/{uuid4()}"),
        ("DELETE", f"/people/{uuid4()}"),
        ("GET", f"/people/{uuid4()}/support"),
        ("PUT", f"/people/{uuid4()}/support"),
        ("GET", "/rosters"),
        ("POST", "/rosters"),
        ("GET", f"/rosters/{uuid4()}"),
        ("PATCH", f"/rosters/{uuid4()}"),
        ("DELETE", f"/rosters/{uuid4()}"),
        ("GET", f"/rosters/{uuid4()}/members"),
        ("PUT", f"/rosters/{uuid4()}/members/{uuid4()}"),
        ("DELETE", f"/rosters/{uuid4()}/members/{uuid4()}"),
        ("POST", "/imports"),
    ],
)
def test_each_directory_route_denies_without_identity(method: str, path: str) -> None:
    result = TestClient(create_app(Settings(environment="test", oidc_issuer=None))).request(
        method, f"/api/v1/directory{path}"
    )
    assert result.status_code in (401, 503)
    if result.status_code == 503:
        assert result.json()["code"] == "OIDC_NOT_CONFIGURED"
    else:
        assert result.json()["code"] in ("AUTHENTICATION_REQUIRED", "OIDC_NOT_CONFIGURED")
