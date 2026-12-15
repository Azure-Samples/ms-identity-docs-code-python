import importlib.util
from functools import wraps
from pathlib import Path
from unittest.mock import patch

from jinja2.exceptions import TemplateNotFound
import pytest

# Note: This test file needs to be located in the same folder as the app.py
from app import app


def test_login_attempt_should_render_its_template():
    app.config.update(TESTING=True)  # Otherwise exceptions will not be thrown
    try:
        response = app.test_client().get("/")
        assert response.status_code < 400
    except TemplateNotFound:
        pytest.fail(
            "Template should be accessible, "
            "typically came from inside the Identity package.")


@pytest.mark.parametrize("token", [None, "fixture-token"])
def test_call_api_route(monkeypatch, token):
    # Substitute only the authentication decorator; dispatch the real Flask route.
    def login_required(view=None, *, scopes=None):
        def decorate(fn):
            @wraps(fn)
            def authenticated_view():
                return fn(context={"access_token": token})
            return authenticated_view
        return decorate(view) if view else decorate

    endpoint = "https://graph.microsoft.com/v1.0/me"
    monkeypatch.setenv("ENDPOINT", endpoint)
    spec = importlib.util.spec_from_file_location("app", Path(__file__).with_name("app.py"))
    module = importlib.util.module_from_spec(spec)
    with patch("identity.flask.Auth.login_required", new=staticmethod(login_required)), patch("requests.get") as get:
        spec.loader.exec_module(module)
        get.return_value.json.return_value = {"displayName": "fixture-user"}
        response = module.app.test_client().get("/call_api")
        assert response.status_code == 200
        if token:
            get.assert_called_once_with(endpoint, headers={"Authorization": "Bearer fixture-token"}, timeout=30)
            assert b"fixture-user" in response.data
        else:
            get.assert_not_called()
            assert b"Did you forget to set the SCOPE" in response.data

