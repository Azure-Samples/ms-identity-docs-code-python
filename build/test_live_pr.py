import io
import os
import sys
import unittest
from unittest.mock import Mock, patch

import check_live_graph
import live_pr


class StatusTest(unittest.TestCase):
    repo = "owner/lab"
    sha = "a" * 40

    def setUp(self):
        variables = dict(BUILD_REPOSITORY_NAME=self.repo, EXPECTED_REPOSITORY=self.repo,
                         PR_NUMBER="42", PR_SHA=self.sha, BUILD_SOURCEBRANCH="refs/heads/main",
                         BUILD_REASON="Manual", SYSTEM_COLLECTIONURI="https://dev.azure.com/owner/",
                         SYSTEM_TEAMPROJECTID="project", BUILD_BUILDID="123")
        self.enter(patch.dict(os.environ, variables, clear=True))
        self.api = self.enter(patch.object(live_pr, "api"))
        self.token = self.enter(patch.object(live_pr, "app_token", return_value="fixture"))

    def enter(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def pr(self, repo, sha):
        return dict(state="open", base=dict(ref="main", repo=dict(full_name=self.repo)),
                    head=dict(sha=sha, repo=dict(full_name=repo)))

    def test_fork_and_stale_heads_cannot_register(self):
        for repo, sha in [("elsewhere/lab", self.sha), (self.repo, "b" * 40)]:
            with self.subTest(repo=repo, sha=sha):
                self.api.return_value = self.pr(repo, sha)
                with self.assertRaises(ValueError):
                    live_pr.main("pending")
                self.token.assert_not_called()

    def test_only_successful_run_on_unchanged_head_can_post_success(self):
        for result, sha, success in [("Succeeded", self.sha, True), ("Succeeded", "b" * 40, False),
                                     ("Failed", self.sha, False), ("Canceled", self.sha, False),
                                     ("Skipped", self.sha, False), ("SucceededWithIssues", self.sha, False)]:
            with self.subTest(result=result, sha=sha), patch.dict(os.environ, LIVE_RESULT=result):
                self.api.return_value = self.pr(self.repo, sha)
                if success:
                    live_pr.main("finish")
                else:
                    with self.assertRaises(RuntimeError):
                        live_pr.main("finish")
                endpoint, _, status = self.api.call_args.args
                self.assertEqual(endpoint, "/repos/owner/lab/statuses/" + self.sha)
                self.assertEqual(status["state"], "success" if success else "failure")

    def test_reconcile_requires_matching_pending_run_and_actual_failure(self):
        target = "https://dev.azure.com/owner/project/_build/results?buildId=100"
        self.api.return_value = {"statuses": [dict(context="sample-ci/protected-graph",
                                                  state="pending", target_url=target)]}
        with patch.dict(os.environ, ORIGINAL_BUILD="100", BUILD_READ_TOKEN="fixture", SYSTEM_DEFINITIONID="7"):
            for result in ("succeeded", "canceled"):
                details = '{"definition":{"id":7},"status":"completed","result":"%s"}' % result
                with patch.object(live_pr, "urlopen", return_value=io.BytesIO(details.encode())):
                    if result == "succeeded":
                        with self.assertRaises(ValueError):
                            live_pr.main("reconcile")
                        self.token.assert_not_called()
                    else:
                        live_pr.main("reconcile")
                        posted = self.api.call_args.args[2]
                        self.assertEqual((posted["state"], posted["target_url"]), ("failure", target))


class GraphAssertionTest(unittest.TestCase):
    def test_graph_response_must_match_both_lab_ids(self):
        tenant = "00000000-0000-0000-0000-000000000001"
        client = "00000000-0000-0000-0000-000000000002"
        obj = "00000000-0000-0000-0000-000000000003"
        cli = Mock()
        with patch.dict(os.environ, LIVE_DIR=".", LAB_TENANT=tenant, LAB_CLIENT=client,
                        LAB_OBJECT=obj, LAB_SECRET="fixture"), patch.dict(sys.modules, cli=cli), patch.object(sys, "path", list(sys.path)):
            cli.get_application.return_value = {"id": obj, "appId": client}
            check_live_graph.verify()
            for other in ({"id": tenant, "appId": client}, {"id": obj, "appId": tenant}):
                cli.get_application.return_value = other
                with self.assertRaises(ValueError):
                    check_live_graph.verify()
