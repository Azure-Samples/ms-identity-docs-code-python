"""Plan one direct identity update. Unsupported evidence is a blocker, not consent."""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

from packaging.specifiers import SpecifierSet
from packaging.version import Version


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "Azure-Samples/ms-identity-docs-code-python"
FORK = "hossnrabbit/ms-identity-docs-code-python"
MSAL = ("msal", "AzureAD/microsoft-authentication-library-for-python")
SAMPLES = {
    "cli-access-protected-api": MSAL,
    "console-app-device-code": MSAL,
    "protect-function-app": ("pyjwt", "jpadilla/pyjwt"),
    "django-web-app": ("ms_identity_python", "Azure-Samples/ms-identity-python"),
    "flask-web-app": ("ms_identity_python", "Azure-Samples/ms-identity-python"),
}
TARGETS = ("3.8.20", "3.11.0")


class Blocked(ValueError):
    pass


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def pages(path):
    page = 1
    while True:
        rows = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        yield from rows
        if len(rows) < 100:
            return
        page += 1


def manifest(sample):
    return sample + "/requirements.txt"


def pin(document, package):
    lines = re.findall(r"(?im)^" + re.escape(package) + r"(?=[^a-z0-9_-]|$)[^\r\n]*", document)
    if len(lines) != 1:
        raise Blocked(f"expected exactly one direct {package} requirement")
    match = re.fullmatch(re.escape(package) + r"==([0-9]+(?:\.[0-9]+){1,3})", lines[0], re.I)
    if not match:
        raise Blocked(f"{package}: not an exact stable release pin (branch archives need owner migration)")
    return match[1]


def expected(document, package, candidate):
    old = pin(document, package)
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", candidate) or Version(candidate) <= Version(old):
        raise Blocked("invalid candidate or non-upgrade")
    return re.sub(r"(?im)^(" + re.escape(package + "==") + ")" + re.escape(old) + r"(?=\r?$)",
                  lambda m: m[1] + candidate, document)


def check_context(repo, base):
    meta = api("repos/" + repo)
    if repo != UPSTREAM and not (
        repo == FORK and os.getenv("FORK_VALIDATION_REPOSITORY") == FORK
        and meta.get("parent", {}).get("full_name") == UPSTREAM
    ):
        raise Blocked("repository is not authorized")
    branch = meta["default_branch"]
    if (os.environ["GITHUB_REF"] != "refs/heads/" + branch
            or api(f"repos/{repo}/commits/{branch}")["sha"] != base
            or git("rev-parse", "HEAD").decode().strip() != base):
        raise Blocked("trusted default branch has moved or checkout does not match dispatch")
    return branch


def overlaps(repo, branch, sample):
    for pr in pages(f"repos/{repo}/pulls?state=open&base={branch}"):
        path = f"repos/{repo}/pulls/{pr['number']}"
        files = list(pages(path + "/files"))
        if len(files) != api(path)["changed_files"]:
            raise Blocked("incomplete PR file evidence")
        if any(manifest(sample) in (f["filename"], f.get("previous_filename")) for f in files):
            return pr["html_url"]
    return None


def feed(package):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/json", timeout=30) as response:
        return json.load(response)


def latest(data):
    versions = []
    for text, files in data["releases"].items():
        version = Version(text)
        if not (version.is_prerelease or version.is_devrelease or version.local) and any(
            not f["yanked"] for f in files
        ):
            versions.append((version, text))
    if not versions:
        raise Blocked("no non-yanked stable release")
    return max(versions)[1]


def decide(sample, document, overlap, load=feed, lookup=api):
    package, source = SAMPLES[sample]
    if overlap:
        return {"status": "skip", "overlap": overlap}
    old = pin(document, package)
    data = load(package)
    version = latest(data)
    info = data["info"]
    homepage = "https://github.com/" + source
    if (info["name"].lower() != package or info["version"] != version
            or homepage.lower() not in {u.lower().rstrip("/") for u in info["project_urls"].values()}):
        raise Blocked("PyPI release and source identity do not agree")
    tag = ("v" if package == "msal" else "") + version
    ref = lookup("repos/" + source + "/git/ref/tags/" + tag)
    if ref["ref"] != "refs/tags/" + tag or not re.fullmatch("[0-9a-f]{40}", ref["object"]["sha"]):
        raise Blocked("missing exact source tag")
    evidence = {"current": old, "version": version, "source": homepage + "/tree/" + tag,
                "tag_object": ref["object"]["sha"], "release": f"https://pypi.org/project/{package}/{version}/"}
    if Version(old) == Version(version):
        return dict(evidence, status="skip")
    expected(document, package, version)
    spec = info["requires_python"]
    if not spec or not all(v in SpecifierSet(spec) for v in TARGETS):
        raise Blocked(f"{evidence['release']} ({evidence['source']}) Requires-Python={spec!r}; "
                      f"cannot preserve {TARGETS}. A separately reviewed migration is required.")
    return dict(evidence, status="update")


def verify(sample, base, candidate):
    path = manifest(sample)
    changes = git("diff", "--name-only", base).decode().splitlines()
    if (changes != [path] or git("diff", "--summary", base).strip()
            or git("ls-files", "--others", "--exclude-standard").strip()):
        raise Blocked("candidate contains unexpected paths")
    validate_change(git("show", f"{base}:{path}"), (ROOT / path).read_bytes(), SAMPLES[sample][0], candidate)
    git("diff", "--check", base)


def validate_change(before, after, package, candidate):
    old, new = before.splitlines(True), after.splitlines(True)
    if len(old) != len(new):
        raise Blocked("unexpected line count")
    differences = [(a, b) for a, b in zip(old, new) if a != b]
    if len(differences) != 1:
        raise Blocked("expected one changed line")
    a, b = differences[0]
    prior = pin(before.decode(), package)
    if (Version(prior) >= Version(candidate) or pin(after.decode(), package) != candidate
            or b != a.replace(prior.encode(), candidate.encode())):
        raise Blocked("unexpected change to manifest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["plan", "apply", "verify", "guard"])
    parser.add_argument("sample", choices=SAMPLES)
    parser.add_argument("--version")
    args = parser.parse_args()
    base = os.environ["GITHUB_SHA"]
    path = ROOT / manifest(args.sample)
    document = path.read_bytes().decode()
    if args.command == "apply":
        path.write_bytes(expected(document, SAMPLES[args.sample][0], args.version).encode())
    elif args.command == "verify":
        verify(args.sample, base, args.version)
    else:
        repo = os.environ["GITHUB_REPOSITORY"]
        branch = check_context(repo, base)
        overlap = overlaps(repo, branch, args.sample)
        original = git("show", f"{base}:{manifest(args.sample)}").decode()
        result = decide(args.sample, original, overlap)
        print(json.dumps(result))
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            print("```json", json.dumps(result, indent=2), "```", sep="\n", file=summary)
        if args.command == "guard":
            if result["status"] != "update" or result["version"] != args.version:
                raise Blocked("candidate no longer eligible")
            verify(args.sample, base, args.version)
        else:
            with open(os.environ["GITHUB_OUTPUT"], "a") as out:
                print("status=" + result["status"], "version=" + result.get("version", ""), sep="\n", file=out)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"BLOCKED: {error}")
