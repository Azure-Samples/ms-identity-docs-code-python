import azure.functions as func
import jwt
import pytest

from greeting import main


@pytest.mark.parametrize("claims,status", [
    ({"scp": "User.Read Greeting.Read"}, 200),
    ({"scp": "Greeting.Read.All"}, 403),
    ({"roles": ["Greeting.Read"]}, 403),
])
def test_handler_requires_exact_delegated_scope(claims, status):
    token = jwt.encode(claims, "test-fixture", algorithm="HS256")
    req = func.HttpRequest(method="GET", url="/api/greeting",
                           headers={"authorization": "Bearer " + token}, body=b"")
    result = main(req)
    assert result.status_code == status
    if status == 200:
        assert b"Hello, world." in result.get_body()
