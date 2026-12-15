"""Fill the repository PR template for a validated automated dependency update."""

import os
from pathlib import Path


def render(env):
    sample = env["SAMPLE"]
    body = Path(".github/PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")
    replacements = [
        ("* ...", f"* Update the direct identity dependency in `{sample}` to {env['VERSION']}."),
        ("[ ] No", "[x] No"),
        ("[ ] Other... Please describe:", "[x] Other... Please describe: dependency maintenance"),
        ("[repo-address]", f"https://github.com/{env['GITHUB_REPOSITORY']}.git"),
        ("[repo-name]", env["GITHUB_REPOSITORY"].split("/")[1]),
        ("[branch-name]", env["BRANCH"]),
        ("\nnpm install", ""),
        ("```\n```", f"```\npython build/run_sample_ci.py {sample} --results test-results\n```\n"
                     f"Passed on Python 3.8 and 3.11 in the [validation run]({env['RUN_URL']})."),
        ("* ...", "* Confirm the PR head receives independent sample CI and protected live results."),
    ]
    for placeholder, value in replacements:
        if placeholder not in body:
            raise ValueError(f"PR template changed: missing {placeholder!r}")
        body = body.replace(placeholder, value, 1)
    return body + (f"\nBase `{env['GITHUB_SHA']}`; candidate `{env['CANDIDATE']}`. "
                   f"[Release and source evidence]({env['RUN_URL']}). Human review required.")


if __name__ == "__main__":
    print(render(os.environ))
