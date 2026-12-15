"""Trusted control-plane helper. Never import or execute a candidate here."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import Request, urlopen


def validated(name, pattern):
    value = os.environ[name]
    if not re.fullmatch(pattern, value):
        raise ValueError("invalid " + name)
    return value


def api(path, token=None, body=None):
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if body is None else json.dumps(body).encode()
    request = Request("https://api.github.com" + path, headers=headers, data=data)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def app_token(repo):
    def b64(data):
        return base64.urlsafe_b64encode(data).rstrip(b"=")

    now = int(time.time())
    header = b64(b'{"alg":"RS256","typ":"JWT"}')
    claims = b64(json.dumps(dict(iat=now - 60, exp=now + 480, iss=os.environ["STATUS_APP_ID"])).encode())
    message = header + b"." + claims
    # Keep the key and installation token out of argv, files and the build log.
    with os.fdopen(os.memfd_create("status-key"), "wb") as key:
        key.write(base64.b64decode(os.environ["STATUS_APP_KEY_B64"], validate=True))
        key.flush()
        key.seek(0)
        fd = key.fileno()
        signature = subprocess.run(["openssl", "dgst", "-sha256", "-sign", "/dev/fd/" + str(fd)],
                                   pass_fds=(fd,), input=message, capture_output=True, check=True).stdout
    jwt = (message + b"." + b64(signature)).decode()
    installation = api("/repos/" + repo + "/installation", jwt)["id"]
    return api("/app/installations/{}/access_tokens".format(installation), jwt, {
        "repositories": [repo.split("/")[1]], "permissions": {"statuses": "write"}})["token"]


def current(repo, number, sha):
    data = api("/repos/{}/pulls/{}".format(repo, number))
    return (data["state"] == "open" and data["base"]["ref"] == "main"
            and data["base"]["repo"]["full_name"].lower() == repo.lower()
            and data["head"]["repo"]["full_name"].lower() == repo.lower() and data["head"]["sha"] == sha)


def main(mode):
    repo = validated("BUILD_REPOSITORY_NAME", r"[\w.-]+/[\w.-]+")
    if (repo.lower() != os.environ["EXPECTED_REPOSITORY"].lower()
            or os.environ["BUILD_SOURCEBRANCH"] != "refs/heads/main"
            or os.environ["BUILD_REASON"] != "Manual"):
        raise ValueError("not a trusted manual run")
    number = validated("PR_NUMBER", r"[1-9][0-9]*")
    sha = validated("PR_SHA", r"[0-9a-f]{40}")
    build_prefix = "{}{}/_build/results?buildId=".format(
        os.environ["SYSTEM_COLLECTIONURI"], os.environ["SYSTEM_TEAMPROJECTID"])
    if mode == "prepare":
        if not current(repo, number, sha):
            raise ValueError("PR head changed")
        base = "https://raw.githubusercontent.com/{}/{}/cli-access-protected-api/".format(repo, sha)
        dest = Path(os.environ["LIVE_DIR"])
        dest.mkdir(exist_ok=False)
        with urlopen(base + "cli.py", timeout=30) as response:
            code = response.read(65536)
        # Reject changes to executable code until promoted to the trusted baseline.
        if code != Path("cli-access-protected-api/cli.py").read_bytes():
            raise ValueError("unapproved CLI source")
        with urlopen(base + "requirements.txt", timeout=30) as response:
            manifest = response.read(4096)
            if response.read(1) or not re.fullmatch(rb"msal==[0-9]+\.[0-9]+\.[0-9]+[\r\n]*", manifest):
                raise ValueError("unexpected CLI manifest")
        (dest / "cli.py").write_bytes(code)
        (dest / "requirements.txt").write_bytes(manifest)
        return
    if mode == "verify":
        if not current(repo, number, sha):
            raise ValueError("PR head changed")
        return
    if mode == "pending":
        if not current(repo, number, sha) or api("/repos/{}/commits/main".format(repo))["sha"] != os.environ["BUILD_SOURCEVERSION"]:
            raise ValueError("not the current PR head/trusted main")
        state = "pending"
    elif mode == "finish":
        state = "failure"
        if os.environ["LIVE_RESULT"] == "Succeeded":
            try:
                if current(repo, number, sha):
                    state = "success"
            except Exception:
                pass  # An unverifiable head must still receive a terminal failure.
    elif mode == "reconcile":
        # Hard cancellation can prevent even an always() reporter from starting.
        original = validated("ORIGINAL_BUILD", r"[1-9][0-9]*")
        status = api("/repos/{}/commits/{}/status".format(repo, sha))
        latest = next(s for s in status["statuses"] if s["context"] == "sample-ci/protected-graph")
        if latest["state"] != "pending" or latest["target_url"] != build_prefix + original:
            raise ValueError("not the indicated pending run")
        url = "{}{}/_apis/build/builds/{}?api-version=7.1".format(
            os.environ["SYSTEM_COLLECTIONURI"], os.environ["SYSTEM_TEAMPROJECTID"], original)
        req = Request(url, headers={"Authorization": "Bearer " + os.environ["BUILD_READ_TOKEN"]})
        with urlopen(req, timeout=30) as response:
            build = json.load(response)
        if (str(build["definition"]["id"]) != os.environ["SYSTEM_DEFINITIONID"]
                or build["status"] != "completed" or build["result"] not in ("failed", "canceled", "partiallySucceeded")):
            raise ValueError("original run is not a terminal non-success of this pipeline")
        state = "failure"
    else:
        raise ValueError("unknown mode")
    token = app_token(repo)
    build_url = build_prefix + (original if mode == "reconcile" else os.environ["BUILD_BUILDID"])
    api("/repos/{}/statuses/{}".format(repo, sha), token, {
        "state": state, "context": "sample-ci/protected-graph", "target_url": build_url,
        "description": {"pending": "Awaiting protected Graph verification", "success": "Graph check passed",
                        "failure": "Graph check did not pass"}[state]})
    if state == "failure" and mode != "reconcile":
        raise RuntimeError("live verification failed")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:
        sys.exit("Protected PR operation failed: " + type(exc).__name__)
