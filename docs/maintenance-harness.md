# Maintaining the Python identity samples

[Scenario inventory, sample tests and live lab](sample-ci.md). The reference
[harness](https://github.com/Azure-Samples/active-directory-aspnetcore-webapp-openidconnect-v2/blob/6d7240ee0aebf52c260a26e65c6d212d643468f1/docs/maintenance-harness.md),
[publisher](https://github.com/Azure-Samples/active-directory-aspnetcore-webapp-openidconnect-v2/blob/6d7240ee0aebf52c260a26e65c6d212d643468f1/.github/workflows/maintenance-update.yml)
and [pipeline](https://github.com/Azure-Samples/active-directory-aspnetcore-webapp-openidconnect-v2/blob/6d7240ee0aebf52c260a26e65c6d212d643468f1/build/azure-pipelines-sample-e2e.yml)
were inspected at `6d7240ee0aebf52c260a26e65c6d212d643468f1`. The Python
repository baseline was `main` at `148e8e92082845b627cc4bed4980eefbd9d27e54`.
Keep daily Dependabot checks; the updater skips even a differently titled PR
that touches the selected manifest. There were no root workflows, agent
instructions, lockfiles, or centralized sample test environments in that baseline.
Nested workflow files do not register as root GitHub Actions workflows.

## Operation

Manually dispatch **Plan and publish one identity update** on the protected
default branch and select one sample. No other dispatch ref or repository is
authorized. The planner uses read-only GitHub access for PR files, default SHA
and exact source tag. It compares all non-yanked stable PyPI releases using PEP
440 and checks project identity, source URL and Requires-Python. The web
wrappers use a moving `0.9` branch ZIP, not a versioned release; standalone
`identity` on PyPI is not evidence that these URLs should change. Block until
the owner reviews an immutable replacement and documents its migration.
`requests`, `Flask`, `python-dotenv` and `azure-functions` are not direct
identity packages. They are still resolved in each sample's own test job.

| Result | Next step |
|---|---|
| Current version or overlapping open PR | Skip without minting an App token. |
| Invalid pin, unavailable or inconsistent evidence, resolver/test failure, or narrower interpreter support | Stop. Inspect the failed job. Do not select an older release as if it were latest. |
| Valid newer release | Rebuild and test only the selected sample in isolated environments. Publish a one-line pin update after independent diff and evidence checks. |

Preserve the 3.8 compatibility lane as well as the newer 3.11 lane. If the
latest release drops one, link its release metadata, changelog and upstream
runtime policy in a **separate human-reviewed migration**. Decide how docs,
samples, CI and consumers change before enabling the new target. A temporary
fork baseline must not bypass this decision. There is no automatic merge,
approval, retries that modify tests, or cross-repository publish operation.

## Commissioning the publisher (repository owner)

1. In GitHub's installed Apps settings verify
   `id4s-sample-maintenance-automation` is installed for the **specific target
   repository**, with Contents and Pull requests read/write and Metadata read.
   Record the installation ID in the owner's deployment record. The public
   App profile or a bot-authored PR in another repository is not proof.
2. Before enabling the workflow, restrict the `maintenance-publisher`
   environment to the protected default branch, require owner review, and
   disallow self-approval/bypass. Review workflow changes before merging.
   Supply `MAINTENANCE_APP_CLIENT_ID` (variable) and
   `MAINTENANCE_APP_PRIVATE_KEY` (environment secret) via the approved store;
   never use a repository-wide key accessible to other jobs. Rotate/revoke in
   the App's key store. No PAT, copied organization secret, or `GITHUB_TOKEN`
   publishing fallback. Revoke the installation and environment access when
   decommissioning.
3. The trusted publisher reconstructs the validated delta from the dispatch
   SHA; it never downloads executable candidate artifacts. It checks the App
   identity and requests a short-lived token scoped to **one** repository.
   Only the new-branch push and PR creation use it. App publication triggers
   normal PR workflows. A non-fast-forward or existing branch is an error.
   If the second guard fails after push, review the run and its exact branch
   SHA before manually removing that disposable branch.

## Fork acceptance sequence

Open the **draft upstream implementation PR first**. Keep the upstream base
unchanged. An owner must separately review the implementation and authorize
its exact revision on the fork default branch; record both SHAs (and any
fork-only commits). Only `hossnrabbit/ms-identity-docs-code-python`, verified
as a fork of this repository, can opt in by setting the repository variable
`FORK_VALIDATION_REPOSITORY` to its own full name. All network write targets
are derived from the dispatch repository, never a dispatch input.

Do not install an upstream App key in a personal fork: an additional key for
the same multi-installation App is **not** installation-scoped. For the fork
only, use a separately owned, fork-only App installed exclusively on the test
repository. Set `FORK_VALIDATION_APP_SLUG` to its slug; the publisher checks
its owner, public client ID and returned slug, and rejects the upstream slug.
Use the same variable/secret **names**, not the same values. A restricted
token does not restrict a leaked signing key.
If that cannot be established, the fork publication leg is **BLOCKED**.
Never enable secrets on unreviewed PRs to obtain a green check.

With approved credentials, lab, and a compatible release: commit a reviewed
current pin on the fork test baseline; dispatch (expect skip). Set an older
compatible pin in a second reviewed baseline; dispatch again (expect exactly
one bot PR with fork base and fork head). Repeat against the same SHA (expect
overlap skip). A runtime-drop block is a valid safety result, not a successful
positive test. Capture run links, PR author, base/head SHAs, exact-head
check results including terminal failures, and live evidence in the original
draft. Close only disposable test PRs and remove only branches/credentials
created for that test after checking ownership. Do not merge either PR.

Offline planner tests (in a dedicated Python environment):

```shell
python -m pip install --require-hashes -r maintenance/requirements.txt
python -m unittest discover -s maintenance -v
```
