#!/usr/bin/env python3
"""Find failed builds for this PR and cancel only their verified PBS jobs.

Collection runs on GitHub; cancellation runs as the existing Gadi CI user.
Keep the remote half compatible with Gadi's system Python 3.6.
"""
import base64
import getpass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import urlencode


FAILED = {"failure", "cancelled", "timed_out"}
JOB_ID = re.compile(r"[1-9][0-9]*\.gadi-pbs\Z")
ENVIRONMENT = re.compile(r"[A-Za-z0-9_-]+\Z")
SUBMISSION = re.compile(r"^\S+Z out: ([1-9][0-9]*\.gadi-pbs)\s*$", re.MULTILINE)


def command(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True, timeout=90)


def gh_api(endpoint, pages=False, raw=False):
    args = ["gh", "api", endpoint]
    if pages:
        args += ["--paginate", "--slurp"]
    result = command(args)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return result.stdout if raw else json.loads(result.stdout)


def find_candidates(repository, run_id, pr_number, environments, api=gh_api):
    if not all(ENVIRONMENT.fullmatch(env) for env in environments):
        raise ValueError("Invalid environment name")
    root = "repos/{}/actions".format(repository)
    current = api(root + "/runs/{}".format(run_id))
    query = urlencode({"branch": current["head_branch"], "event": "pull_request",
                       "status": "completed", "per_page": 100})
    pages = api(root + "/workflows/{}/runs?{}".format(current["workflow_id"], query),
                pages=True)
    job_endpoints = []
    for page in pages:
        for run in page["workflow_runs"]:
            if (run["id"] == run_id or run.get("conclusion") not in FAILED
                    or run.get("head_branch") != current["head_branch"]
                    or run.get("head_repository", {}).get("id") != current["head_repository"]["id"]
                    or not any(pr["number"] == pr_number for pr in run.get("pull_requests", []))):
                continue
            job_endpoints.append((run["id"], root + "/runs/{}/jobs?filter=all&per_page=100".format(run["id"])))
    # A retry of the same GitHub run can also leave a PBS job behind.
    for attempt in range(1, current.get("run_attempt", 1)):
        job_endpoints.append((run_id, root + "/runs/{}/attempts/{}/jobs?per_page=100".format(run_id, attempt)))
    expected_names = {"build ({}) / Build environment".format(env): env for env in environments}
    candidates = {}
    for previous_run, endpoint in job_endpoints:
        for page in api(endpoint, pages=True):
            for job in page["jobs"]:
                if job.get("conclusion") not in FAILED or job["name"] not in expected_names:
                    continue
                logs = api(root + "/jobs/{}/logs".format(job["id"]), raw=True)
                for job_id in SUBMISSION.findall(logs):
                    candidates[job_id] = {"job_id": job_id, "environment": expected_names[job["name"]],
                                          "run_id": previous_run}
    return list(candidates.values())


def pbs_job(job_id):
    result = command(["qstat", "-x", "-f", "-F", "json", job_id])
    if result.returncode:
        if re.search(r"Unknown Job Id|Unknown Job ID|Job has finished", result.stderr):
            return None
        raise RuntimeError("Cannot inspect {}: {}".format(job_id, result.stderr.strip()))
    jobs = json.loads(result.stdout).get("Jobs", {})
    return jobs.get(job_id)


def active(job):
    return job is not None and job.get("job_state") not in {"F", "X"}


def cancel_candidates(candidates, script_dir, owner=None, inspect=pbs_job,
                      run=command, sleep=time.sleep, clock=time.monotonic):
    owner = owner or getpass.getuser()
    pending = []
    # Validate the entire list before cancelling anything.
    for item in candidates:
        job_id, environment = item["job_id"], item["environment"]
        if not JOB_ID.fullmatch(job_id) or not ENVIRONMENT.fullmatch(environment):
            raise ValueError("Invalid PBS cleanup candidate")
        job = inspect(job_id)
        if not active(job):
            continue
        variables = job.get("Variable_List", {})
        if (job.get("Job_Owner", "").split("@")[0] != owner
                or job.get("Job_Name") != "build_" + environment
                or not isinstance(variables, dict)
                or variables.get("CONDA_ENVIRONMENT") != environment
                or os.path.normpath(variables.get("SCRIPT_DIR", "")) != os.path.normpath(script_dir)):
            raise RuntimeError("Refusing to cancel {}: owner, name or build directory does not match".format(job_id))
        if job.get("job_state") not in {"Q", "R", "H", "W", "T", "E"}:
            raise RuntimeError("Unexpected PBS state for {}".format(job_id))
        pending.append(item)
    for item in pending:
        job_id = item["job_id"]
        print("Cancelling {} from failed GitHub run {}".format(job_id, item["run_id"]), flush=True)
        result = run(["qdel", job_id])
        if result.returncode and active(inspect(job_id)):
            raise RuntimeError("Could not cancel {}: {}".format(job_id, result.stderr.strip()))
    deadline = clock() + 90
    while pending:
        pending = [item for item in pending if active(inspect(item["job_id"]))]
        if pending:
            if clock() >= deadline:
                raise RuntimeError("PBS jobs have not stopped; refusing to sync or start another build")
            sleep(2)
    print("No superseded PBS builds remain from the selected failed runs", flush=True)


def collect():
    environments = [item["environment"] for item in json.loads(os.environ["BUILD_MATRIX"])["include"]]
    candidates = find_candidates(os.environ["GITHUB_REPOSITORY"], int(os.environ["GITHUB_RUN_ID"]),
                                 int(os.environ["PR_NUMBER"]), environments)
    print(json.dumps(candidates, indent=2))
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        output.write("has_jobs={}\n".format("true" if candidates else "false"))
        output.write("jobs={}\n".format(base64.b64encode(json.dumps(candidates).encode()).decode()))
        output.write("program={}\n".format(base64.b64encode(Path(__file__).read_bytes()).decode()))


if __name__ == "__main__":
    if sys.argv[1:] == ["collect"]:
        collect()
    elif len(sys.argv) == 4 and sys.argv[1] == "cancel":
        cancel_candidates(json.loads(base64.b64decode(sys.argv[3])), sys.argv[2])
    else:
        raise SystemExit("Usage: cleanup_superseded_builds.py collect|cancel SCRIPT_DIR CANDIDATES_BASE64")
