"""Apply analysis3's existing NCI replacements only inside a PBS jobfs prefix."""
import os
from pathlib import Path
import sys

prefix = Path(sys.argv[1]).resolve()
jobfs = Path(os.environ["PBS_JOBFS"]).resolve()
if not prefix.is_relative_to(jobfs):
    raise SystemExit("This validation helper only writes inside the current PBS jobfs.")

# Match scripts/build.sh: replace regular files, preserving package symlinks.
for package in ("ucx/1.18.1", "openmpi/5.0.8"):
    for directory in ("bin", "etc", "lib", "include"):
        source = Path("/apps") / package / directory
        if not source.is_dir():
            continue
        for path in source.rglob("*"):
            if path.is_symlink() or not path.is_file():
                continue
            destination = prefix / directory / path.relative_to(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.unlink(missing_ok=True)
            destination.symlink_to(path)

# Match environments/analysis3/build_inner.sh's GNU Fortran MPI selection.
target = prefix / "lib/libmpi_mpifh.so.40.40.1"
target.unlink(missing_ok=True)
target.symlink_to("/apps/openmpi/5.0.8/lib/libmpi_mpifh_GNU.so.40.40.1")
assert (prefix / "lib/libmpi.so.40").resolve().is_relative_to("/apps/openmpi/5.0.8")
print("NCI MPI library:", (prefix / "lib/libmpi.so.40").resolve())
