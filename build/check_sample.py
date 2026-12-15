"""Compile and test one sample using the already provisioned interpreter."""
import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    "cli-access-protected-api": {"test_reads_own_graph_application": 2, "test_failed_acquisition_never_calls_graph": 1},
    "console-app-device-code": {"test_device_flow_calls_me_only_with_a_token": 2},
    "django-web-app": {"test_login_attempt_should_render_its_template": 1, "test_anonymous_call_api_does_not_forward_to_graph": 1},
    "flask-web-app": {"test_login_attempt_should_render_its_template": 1, "test_call_api_route": 2},
    "protect-function-app": {"test_handler_requires_exact_delegated_scope": 3},
}


def report(path, sample, cases):
    suite = ET.Element("testsuite", name=sample, tests=str(len(cases)),
                      failures=str(sum(bool(failure) for _, failure in cases)))
    for name, failure in cases:
        case = ET.SubElement(suite, "testcase", classname=sample, name=name)
        if failure:
            ET.SubElement(case, "failure", message=failure)
    ET.ElementTree(suite).write(path, encoding="utf-8", xml_declaration=True)


def check(sample, output):
    cases = []
    phase = "environment"
    try:
        sample_dir = ROOT / sample
        if any((p / ".env").exists() for p in (sample_dir, *sample_dir.parents)):
            raise ValueError("use a clean checkout without dotenv files")
        # Do not let an owner's configured app or proxies bleed into test fixtures.
        env = {k: v for k, v in os.environ.items() if k.upper() in {
            "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "HOME", "USERPROFILE",
            "LOCALAPPDATA", "APPDATA", "LANG", "LC_ALL", "PYTHONDONTWRITEBYTECODE"}}
        phase = "dependency-check"
        subprocess.run([sys.executable, "-m", "pip", "check"], cwd=sample_dir, env=env, check=True)
        phase = "compile"
        subprocess.run([sys.executable, "-m", "compileall", "-q", "."], cwd=sample_dir, env=env, check=True)
        phase = "functional-tests"
        with tempfile.TemporaryDirectory(prefix="sample-test-", dir=ROOT) as scratch:
            raw = Path(scratch) / "tests.xml"
            extra = ["--ds=mysite.settings"] if sample == "django-web-app" else []
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", "--disable-socket",
                                     "--junitxml", str(raw), *extra], cwd=sample_dir, env=env)
            seen = Counter()
            for item in ET.parse(raw).iter("testcase"):
                name = item.get("name", "").split("[")[0]
                seen[name] += 1
                failed = any(item.find(tag) is not None for tag in ("error", "failure", "skipped"))
                cases.append((item.get("name", "test"), "failed or skipped" if failed else None))
            if any(seen[name] < minimum for name, minimum in REQUIRED[sample].items()) or not cases:
                raise ValueError("required tests missing")
            if result.returncode or any(failure for _, failure in cases):
                raise ValueError("required tests failed")
    except Exception as exc:
        print("FAIL: {} ({})".format(phase, type(exc).__name__), file=sys.stderr)
        cases.append((phase, "see credential-free job log"))
        report(output, sample, cases)
        return 1
    report(output, sample, cases)
    return 0


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", choices=REQUIRED)
    parser.add_argument("--results", type=Path, default=Path("test-results"))
    args = parser.parse_args()
    args.results.mkdir(parents=True, exist_ok=True)
    return args.sample, args.results.resolve() / (args.sample + ".xml")


if __name__ == "__main__":
    sys.exit(check(*arguments()))
