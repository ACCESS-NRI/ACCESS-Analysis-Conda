"""Exercise a maintenance deployment with stale staged release aliases."""

import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest


@unittest.skipUnless(shutil.which("rsync"), "rsync is required")
class MaintenanceDeployTests(unittest.TestCase):
    def test_updates_target_without_restoring_aliases_or_other_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public, admin, snapshot, scripts = [root / name for name in ("public", "admin", "snapshot", "scripts")]
            stage = admin / "staging"
            stage.mkdir(parents=True)
            scripts.mkdir()

            def write(base, name, contents):
                path = base / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents)

            def link(base, name, target):
                path = base / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(target)

            envs = "apps/med_conda/envs/"
            wrappers = "apps/med_conda_scripts/"
            for base, stable, unstable in [(public, "26.12", "27.01"), (snapshot, "26.11", "26.12")]:
                link(base, envs + "analysis3", "analysis3-" + stable)
                link(base, envs + "analysis3-unstable", "analysis3-" + unstable)
                link(base, wrappers + "analysis3.d", "analysis3-" + stable + ".d")
                link(base, wrappers + "analysis3-unstable.d", "analysis3-" + unstable + ".d")
                write(base, "modules/conda/.modulerc", stable + " " + unstable)
            write(public, envs + "analysis3-26.12.sqsh", "old image")
            write(public, envs + "analysis3-27.01.sqsh", "unrelated image")
            write(public, wrappers + "analysis3-26.12.d/bin/obsolete", "old launcher")
            link(snapshot, envs + "analysis3-26.12", "/opt/conda/analysis3-26.12")
            link(snapshot, envs + "analysis3-25.01", "/opt/conda/analysis3-25.01")
            write(snapshot, "modules/conda/.analysis3-26.12", "new module data")
            write(snapshot, "modules/conda/.analysis3-25.01", "retired module data")
            write(snapshot, wrappers + "analysis3-26.12.d/bin/python", "new launcher")
            with tarfile.open(stage / "conda_base.analysis3-26.12.tar", "w") as archive:
                archive.add(snapshot / "apps", arcname="apps")
                archive.add(snapshot / "modules", arcname="modules")
            write(stage, "analysis3-26.12.sqsh.tmp", "new image")
            write(stage, "deployed.analysis3-26.12.old.yml", "parcels=4.0.3")
            write(stage, "deployed.analysis3-26.12.yml", "parcels=4.0.4")
            write(scripts, "functions.sh", "")
            write(scripts, "install_config.sh", f'''export CONDA_BASE={public}
export ADMIN_DIR={admin}
export BUILD_STAGE_DIR={stage}
export APPS_SUBDIR=apps CONDA_INSTALL_BASENAME=med_conda MODULE_SUBDIR=modules MODULE_NAME=conda
export SCRIPT_SUBDIR=apps/med_conda_scripts
export ENVIRONMENT=analysis3 FULLENV=analysis3-26.12 PRESERVE_RELEASE_ALIASES=true
''')
            deploy = Path(__file__).resolve().parents[1] / "scripts/deploy.sh"
            subprocess.run(
                ["bash", str(deploy)],
                env={**os.environ, "SCRIPT_DIR": str(scripts), "CONDA_ENVIRONMENT": "analysis3-26.12", "BUILD_STAGE_DIR": str(stage)},
                check=True, capture_output=True, text=True,
            )
            self.assertEqual((public / (envs + "analysis3-26.12.sqsh")).read_text(), "new image")
            self.assertEqual((admin / "analysis3-26.12.sqsh.bak").read_text(), "old image")
            self.assertEqual((public / (envs + "analysis3-27.01.sqsh")).read_text(), "unrelated image")
            self.assertEqual((public / "modules/conda/.modulerc").read_text(), "26.12 27.01")
            for prefix, suffix in [(envs, ""), (wrappers, ".d")]:
                self.assertEqual(os.readlink(public / (prefix + "analysis3" + suffix)), "analysis3-26.12" + suffix)
                self.assertEqual(os.readlink(public / (prefix + "analysis3-unstable" + suffix)), "analysis3-27.01" + suffix)
            self.assertFalse((public / (envs + "analysis3-25.01")).is_symlink())
            self.assertFalse((public / "modules/conda/.analysis3-25.01").exists())
            self.assertFalse((public / (wrappers + "analysis3-26.12.d/bin/obsolete")).exists())
            self.assertEqual((public / (wrappers + "analysis3-26.12.d/bin/python")).read_text(), "new launcher")


if __name__ == "__main__":
    unittest.main()
