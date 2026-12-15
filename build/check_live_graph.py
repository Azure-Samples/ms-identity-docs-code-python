"""Called only in the approved lab; do not print Graph, MSAL, or tenant data."""
import os
from pathlib import Path
import sys
from uuid import UUID


def verify():
    sys.path.insert(0, str(Path(os.environ["LIVE_DIR"]).resolve()))
    from cli import get_application

    tenant, client, object_id = (str(UUID(os.environ[key])) for key in
                                 ("LAB_TENANT", "LAB_CLIENT", "LAB_OBJECT"))
    application = get_application({
        "authority": "https://login.microsoftonline.com/" + tenant,
        "client_id": client, "client_secret": os.environ["LAB_SECRET"], "client_objectid": object_id})
    if str(UUID(application["id"])) != object_id or str(UUID(application["appId"])) != client:
        raise ValueError("unexpected Graph application")


if __name__ == "__main__":
    verify()
