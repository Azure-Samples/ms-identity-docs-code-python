from unittest.mock import patch

import pytest

import cli


@pytest.mark.parametrize("cached", [True, False])
def test_reads_own_graph_application(cached):
    config = dict(client_id="sample", client_secret="fixture", authority="authority",
                  client_objectid="object-id")
    token = {"access_token": "fixture-token"}
    scopes = ["https://graph.microsoft.com/.default"]
    with patch.object(cli, "ConfidentialClientApplication") as factory, patch.object(cli.requests, "get") as get:
        client = factory.return_value
        client.acquire_token_silent.return_value = token if cached else None
        client.acquire_token_for_client.return_value = token
        get.return_value.json.return_value = {"id": "object-id"}
        assert cli.get_application(config) == {"id": "object-id"}
        factory.assert_called_once_with(client_id="sample", client_credential="fixture", authority="authority")
        client.acquire_token_silent.assert_called_once_with(scopes=scopes, account=None)
        if cached:
            client.acquire_token_for_client.assert_not_called()
        else:
            client.acquire_token_for_client.assert_called_once_with(scopes=scopes)
        get.assert_called_once_with("https://graph.microsoft.com/v1.0/applications/object-id",
                                    headers={"Authorization": "Bearer fixture-token"}, timeout=30)
        get.return_value.raise_for_status.assert_called_once_with()


def test_failed_acquisition_never_calls_graph():
    with patch.object(cli, "ConfidentialClientApplication") as factory, patch.object(cli.requests, "get") as get:
        factory.return_value.acquire_token_silent.return_value = None
        factory.return_value.acquire_token_for_client.return_value = {"error": "invalid_client"}
        with pytest.raises(RuntimeError, match="Graph access token"):
            cli.get_application(cli.config)
        get.assert_not_called()
