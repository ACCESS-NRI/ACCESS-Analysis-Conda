from types import SimpleNamespace
import unittest

from scripts.cleanup_superseded_builds import cancel_candidates, find_candidates


class CleanupBuildTests(unittest.TestCase):
    def setUp(self):
        self.candidate = {"job_id": "186190661.gadi-pbs", "environment": "analysis3", "run_id": 655}
        self.job = {
            "Job_Name": "build_analysis3", "Job_Owner": "xp65_ci@gadi-login-01", "job_state": "Q",
            "Variable_List": {"SCRIPT_DIR": "/scratch/iq82/repo/scripts", "CONDA_ENVIRONMENT": "analysis3"},
        }
        self.cancelled = []

    def cancel(self, args):
        self.cancelled.append(args)
        return SimpleNamespace(returncode=0, stderr="")

    def test_cancels_verified_job_and_waits_until_finished(self):
        states = iter([self.job, dict(self.job, job_state="E"), dict(self.job, job_state="F")])
        sleeps = []
        cancel_candidates([self.candidate], "/scratch/iq82/repo/scripts", owner="xp65_ci",
                          inspect=lambda _: next(states), run=self.cancel, sleep=sleeps.append)
        self.assertEqual(self.cancelled, [["qdel", "186190661.gadi-pbs"]])
        self.assertEqual(sleeps, [2])

    def test_missing_and_finished_jobs_are_not_cancelled(self):
        for job in (None, dict(self.job, job_state="F")):
            cancel_candidates([self.candidate], "/scratch/iq82/repo/scripts", owner="xp65_ci",
                              inspect=lambda _: job, run=self.cancel)
        self.assertEqual(self.cancelled, [])

    def test_refuses_owner_name_environment_and_directory_mismatches(self):
        changes = [
            ("Job_Owner", "someone_else@host"), ("Job_Name", "another_build"),
            ("Variable_List", {"SCRIPT_DIR": "/different/repo/scripts", "CONDA_ENVIRONMENT": "analysis3"}),
            ("Variable_List", {"SCRIPT_DIR": "/scratch/iq82/repo/scripts", "CONDA_ENVIRONMENT": "another"}),
        ]
        for key, value in changes:
            with self.subTest(key=key, value=value), self.assertRaisesRegex(RuntimeError, "Refusing"):
                cancel_candidates([self.candidate], "/scratch/iq82/repo/scripts", owner="xp65_ci",
                                  inspect=lambda _: dict(self.job, **{key: value}), run=self.cancel)
        self.assertEqual(self.cancelled, [])

    def test_validates_all_jobs_before_any_cancellation(self):
        second = dict(self.candidate, job_id="186190662.gadi-pbs")
        states = iter([self.job, dict(self.job, Job_Owner="another@host")])
        with self.assertRaisesRegex(RuntimeError, "Refusing"):
            cancel_candidates([self.candidate, second], "/scratch/iq82/repo/scripts", owner="xp65_ci",
                              inspect=lambda _: next(states), run=self.cancel)
        self.assertEqual(self.cancelled, [])

    def test_refuses_unvalidated_identifiers(self):
        with self.assertRaises(ValueError):
            cancel_candidates([dict(self.candidate, job_id="186190661.gadi-pbs; echo bad")],
                              "/scratch/iq82/repo/scripts", inspect=lambda _: self.job, run=self.cancel)
        self.assertEqual(self.cancelled, [])

    def test_failed_deletion_stops_retry(self):
        with self.assertRaisesRegex(RuntimeError, "Could not cancel"):
            cancel_candidates([self.candidate], "/scratch/iq82/repo/scripts", owner="xp65_ci",
                              inspect=lambda _: self.job,
                              run=lambda _: SimpleNamespace(returncode=159, stderr="Unauthorized Request"))

    def test_does_not_continue_while_job_remains_active(self):
        times = iter([0, 91])
        with self.assertRaisesRegex(RuntimeError, "refusing to sync"):
            cancel_candidates([self.candidate], "/scratch/iq82/repo/scripts", owner="xp65_ci",
                              inspect=lambda _: self.job, run=self.cancel, clock=lambda: next(times))

    def test_collects_only_failed_builds_for_same_pr_and_repository(self):
        root = "repos/owner/repo/actions"
        current = {"workflow_id": 42, "head_branch": "codex/analysis3", "head_repository": {"id": 7},
                   "run_attempt": 2}
        previous = dict(current, id=200, conclusion="failure", pull_requests=[{"number": 534}])
        others = [dict(previous, id=201, pull_requests=[{"number": 535}]),
                  dict(previous, id=202, head_repository={"id": 8}),
                  dict(previous, id=203, conclusion="success")]
        requests = []

        def api(endpoint, pages=False, raw=False):
            requests.append(endpoint)
            if endpoint == root + "/runs/300":
                return current
            if "/workflows/42/runs?" in endpoint:
                return [{"workflow_runs": [previous] + others}]
            if endpoint in (root + "/runs/200/jobs?filter=all&per_page=100",
                            root + "/runs/300/attempts/1/jobs?per_page=100"):
                return [{"jobs": [
                    {"id": 10, "name": "build (analysis3) / Build environment", "conclusion": "failure"},
                    {"id": 11, "name": "setup", "conclusion": "failure"},
                    {"id": 12, "name": "build (analysis3) / Build environment", "conclusion": "success"},
                ]}]
            if endpoint == root + "/jobs/10/logs":
                return ("2026-12-07T03:23:14Z out: 186190661.gadi-pbs\n"
                        "2026-12-07T03:23:15Z out: 999.gadi-pbs; echo bad\n")
            self.fail("Unexpected API request: " + endpoint)

        result = find_candidates("owner/repo", 300, 534, ["analysis3"], api=api)
        self.assertEqual(result, [dict(self.candidate, run_id=300)])
        self.assertFalse(any("/runs/201/" in path or "/runs/202/" in path for path in requests))


if __name__ == "__main__":
    unittest.main()
