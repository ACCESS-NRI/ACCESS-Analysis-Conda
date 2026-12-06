"""Exercise the real shell scripts with a small, local environment fixture."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class ShebangBuildTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        repository = Path(__file__).resolve().parents[1]
        self.scripts = self.root / "repo" / "scripts"
        shutil.copytree(repository / "scripts", self.scripts)
        shutil.copytree(repository / "modules", self.root / "repo" / "modules")
        config = self.root / "repo" / "environments" / "analysis3"
        config.mkdir(parents=True)
        config.joinpath("config.sh").write_text("export FULLENV=analysis3-26.12\n")
        config.joinpath("environment.yml").write_text("name: analysis3\n")
        config.joinpath("build_inner.sh").write_text('touch "${TEST_HOOK_RAN}"\n')

        self.base = self.root / "base"
        installation = self.base / "apps" / "med_conda"
        installation.joinpath("bin").mkdir(parents=True)
        installation.joinpath("envs").mkdir()
        mamba = installation / "bin" / "micromamba"
        mamba.write_text(
            '#!/bin/bash\nif [[ "$1 $2" == "env export" ]]; then\n'
            "    printf 'name: analysis3\ndependencies: [python]\n'\nfi\nexit 0\n"
        )
        mamba.chmod(0o755)
        self.jobfs = self.root / "jobfs"
        physical = self.jobfs / "squashfs-root" / "opt" / "conda" / "analysis3-26.12"
        physical.joinpath("bin").mkdir(parents=True)
        physical.joinpath("conda-meta").mkdir()
        physical.joinpath("conda-meta", "history").write_text("old history\n")
        physical.joinpath("bin", "python").symlink_to(sys.executable)
        self.command = physical / "bin" / "mkfigs-run"
        self.command.write_text(
            "#!/jobfs/old-job/squashfs-root/opt/conda/analysis3-26.12/bin/python\n"
            "print('works')\n"
        )
        self.command.chmod(0o755)
        installation.joinpath("envs", "analysis3-26.12").symlink_to(physical)
        self.base.joinpath("apps", "med_conda_scripts", "overrides").mkdir(parents=True)
        self.base.joinpath("modules", "conda").mkdir(parents=True)
        self.staging = self.root / "admin" / "staging"
        self.staging.mkdir(parents=True)
        self.hook = self.root / "hook-ran"
        self.marker_name = "deployed.analysis3.shebangs-changed"
        self.env = {
            **os.environ,
            "CONDA_ENVIRONMENT": "analysis3",
            "SCRIPT_DIR": str(self.scripts),
            "CONDA_BASE": str(self.base),
            "CONDA_INSTALLATION_PATH": str(installation),
            "CONDA_TEMP_PATH": str(self.jobfs),
            "ADMIN_DIR": str(self.root / "admin"),
            "BUILD_STAGE_DIR": str(self.staging),
            # Prevent the build's cache setup from touching home-directory links.
            "PBS_JOBFS": "",
            "TEST_HOOK_RAN": str(self.hook),
        }

    def run_script(self, script, *arguments):
        return subprocess.run(
            ["bash", str(self.scripts / script), *arguments],
            env=self.env, cwd=self.scripts, capture_output=True, text=True,
        )

    def test_identical_packages_still_repair_and_run_build_hook(self):
        result = self.run_script("build.sh", "--inner", "--update")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.hook.exists(), result.stdout + result.stderr)
        self.assertTrue(self.scripts.joinpath(self.marker_name).exists())
        self.assertEqual(
            self.scripts.joinpath("deployed.analysis3.yml").read_bytes(),
            self.scripts.joinpath("deployed.analysis3.old.yml").read_bytes(),
        )
        self.assertNotIn(b"/jobfs/old-job", self.command.read_bytes())

        self.hook.unlink()
        result = self.run_script("build.sh", "--inner", "--update")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("No changes detected", result.stdout)
        self.assertFalse(self.hook.exists())
        self.assertFalse(self.scripts.joinpath(self.marker_name).exists())

    def test_staged_repairs_bypass_test_and_deploy_no_change_gates(self):
        # Stop immediately after the gate, before any image or deployment work.
        boundary = self.root / "stop-after-gate.sh"
        boundary.write_text("function mkdir() { exit 42; }\n")
        self.env["BASH_ENV"] = str(boundary)
        for script in ("test.sh", "deploy.sh"):
            for repaired in (False, True):
                with self.subTest(script=script, repaired=repaired):
                    for name in ("deployed.analysis3.yml", "deployed.analysis3.old.yml"):
                        self.staging.joinpath(name).write_text("unchanged packages\n")
                    marker = self.staging / self.marker_name
                    if repaired:
                        marker.write_text("mkfigs-run\n")
                    else:
                        marker.unlink(missing_ok=True)
                    result = self.run_script(script)
                    self.assertEqual(
                        result.returncode, 42 if repaired else 0,
                        result.stdout + result.stderr,
                    )


if __name__ == "__main__":
    unittest.main()
