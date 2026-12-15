import runpy
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.mark.parametrize("approved", [True, False])
def test_device_flow_calls_me_only_with_a_token(approved, capsys):
    flow = {"message": "Follow fixture instructions", "device_code": "fixture"}
    with patch("msal.PublicClientApplication") as factory, patch("requests.get") as get:
        client = factory.return_value
        client.initiate_device_flow.return_value = flow
        client.acquire_token_by_device_flow.return_value = (
            {"access_token": "fixture-token"} if approved else {"error": "access_denied"})
        runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
        client.initiate_device_flow.assert_called_once_with(scopes=["User.Read"])
        client.acquire_token_by_device_flow.assert_called_once_with(flow)
        assert flow["message"] in capsys.readouterr().out
        if approved:
            get.assert_called_once_with("https://graph.microsoft.com/v1.0/me",
                                        headers={"Authorization": "Bearer fixture-token"})
        else:
            get.assert_not_called()
