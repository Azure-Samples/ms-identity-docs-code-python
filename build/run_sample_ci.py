"""Install exactly one example and its test tools in a fresh venv."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import venv

from check_sample import ROOT, arguments, report


def run(sample, output):
    scratch = Path(tempfile.mkdtemp(prefix=".sample-ci-", dir=ROOT / "build"))
    try:
        venv.EnvBuilder(with_pip=True).create(scratch)
        python = scratch / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run([str(python), "-m", "pip", "--disable-pip-version-check", "install", "--no-input",
                        "-r", str(ROOT / sample / "requirements.txt"),
                        "-r", str(ROOT / "build" / "requirements-ci.txt")], check=True)
        return subprocess.call([str(python), str(ROOT / "build" / "check_sample.py"),
                                sample, "--results", str(output.parent)])
    except Exception as exc:
        print("FAIL: dependency-install ({})".format(type(exc).__name__), file=sys.stderr)
        report(output, sample, [("dependency-install", "could not prepare isolated environment")])
        return 1
    finally:
        # Windows scanners sometimes keep native wheels open after pytest exits.
        for attempt in range(6):
            try:
                shutil.rmtree(scratch)
                break
            except PermissionError:
                if attempt == 5:
                    if os.name != "nt":
                        raise
                    print("Windows still has the disposable environment open; remove {} after use.".format(scratch),
                          file=sys.stderr)
                    break
                time.sleep(2)


if __name__ == "__main__":
    sys.exit(run(*arguments()))
