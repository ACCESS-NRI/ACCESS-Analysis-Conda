# analysis3 27.01: Python 3.13 migration

Prepared on 7 December 2026 against the 26.12 environment at
`a9b8826c9b4e7ef705cb1eba194d7e504749e62f`. The proposed environment is in
`environments/analysis3`; its release configuration builds **27.01**, with
**26.12** as the stable alias when deployed. No production deployment has
been performed as part of this preparation.

## Temporary pys2index removal

`pys2index` is omitted from 27.01 to avoid a custom package build. Its
now-unused `s2geometry` dependency is also removed. Every remaining package
version, build, dependency and checksum is unchanged from the tested
Python 3.13 candidate. The manifest, lock and export contain no unpublished
package URL, and no package publication is needed for this release.

ESMValTool 2.15 uses `pys2index` in the
[AERONET formatter](https://github.com/ESMValGroup/ESMValTool/blob/v2.15.0/esmvaltool/cmorizers/data/formatters/datasets/aeronet.py#L391-L402)
and the shared
[NOAA GML surface-flask formatter](https://github.com/ESMValGroup/ESMValTool/blob/v2.15.0/esmvaltool/cmorizers/data/formatters/datasets/noaa_gml_surface_flask.py#L299-L315)
for CO₂, CH₄ and N₂O. Both obtain S2 cell IDs from station coordinates and
sort stations by those IDs when assembling output cubes. Removing the
package disables these raw-observation conversion workflows even though
it is not a declared dependency in the Conda lock. Use
`conda/analysis3-26.12` for these conversions. Diagnostics that consume
already-converted data do not need to run these formatters.

## Environment and validation

See the [release notes](../../environments/analysis3/README.md) for the
changes from 26.12. The full lock contains **1,511 Conda package records**
and **23 PyPI records**. The generated environment exports 1,510 pinned
Conda packages, the exporter's `pip` entry and 23 PyPI packages, omitting
`_x86_64-microarch-level` as in the existing build process.

The candidate was solved using Pixi **0.86.0**, targeting Linux x86-64 and
glibc 2.28. The monthly preparation workflow uses the same Pixi version.
The CPU-only Gadi build nodes advertise CUDA **12.9** through
`CONDA_OVERRIDE_CUDA`. An override of `12` advertises CUDA 12.0 and conflicts
with the locked FFmpeg constraint `__cuda >=12.4` when GPU packages are present.
The normal PBS build requests **150 GB of jobfs**: the first CUDA-corrected
build completed Conda and pip installation but exceeded its old 50 GB limit
during JupyterLab asset generation, using 56.94 GB at termination.
The next attempt spent the entire 120-minute SSH window queued in PBS and
never started. CI now allows 350 minutes for queueing and execution, and the
PBS execution request is two hours. Before a retry, CI cancels PBS jobs left by
failed attempts of the same PR, after checking their owner, environment and
script directory. Cleanup finishes before the shared Gadi checkout is synced.
Check and regenerate the export with:

```bash
CONDA_OVERRIDE_CUDA=12.9 pixi run --as-is \
  --manifest-path environments/analysis3/pixi.toml rebuild-env
python3 environments/analysis3/check_broken_packages.py
```

The original complete candidate was installed locally and on Gadi. Before
this removal, 41 scientific/upstream tests passed locally and on Gadi;
PyTorch/TensorFlow interoperability, V100 PyTorch/autograd and CuPy, and
NCI MPI/UCX checks also passed. These are earlier candidate results, not a
fresh Gadi validation of the environment with the two packages removed.

The current manifest/lock and normalized export checks pass, and only the
explicitly requested `pygamma_n` comes from the broken channel. Local
runtime checks passed with both removed packages' files temporarily absent
from the activated isolated candidate: **34 scientific tests** and both
PyTorch/TensorFlow import orders. The documented CMORizer failures were
confirmed. Zarr asynchronous I/O stalled inside the test sandbox; all 34
tests passed outside it in 2.66 seconds. Results and the exact validation
scope are recorded in [validation/status.json](validation/status.json).

The NCI test reproduced the existing build's library replacements in PBS
job-local storage, including GNU Fortran MPI. It asserted that the loaded
MPI library came from `/apps/openmpi/5.0.8`, rather than relying only on
`LD_LIBRARY_PATH`. Python netCDF4 and h5py retain the serial builds selected
in 26.12; parallel NetCDF was tested through the native C library.

The [validation status](validation/status.json) records the completed Gadi
jobs. Full execution logs are retained with the local migration evidence;
the portable test sources are included here. In an activated candidate:

```bash
python -m pytest -q migrations/python313/test_scientific_stack.py
python migrations/python313/compatibility_smoke.py --import-order torch-first
python migrations/python313/compatibility_smoke.py --import-order tensorflow-first
```

On an allocated GPU node, repeat both compatibility commands with
`--require-cuda`. `stage_nci_libraries.py` only modifies a prefix inside the
current `PBS_JOBFS`; use a disposable unpacked environment for NCI MPI
validation. `mpi_smoke.py` requires two MPI ranks, an output-file prefix and
`--require-nci` to assert the NCI library path. `netcdf_parallel_smoke.c`
provides the native parallel I/O check.

## Remaining release checks

`pip check` is **not clean**. The [recorded output](validation/pip-check.log)
includes pyGAM/SciPy, CuPy/NumPy and regional-mom6/NumPy constraints, missing
dependencies and legacy package metadata. Conda recipes permit combinations
that Python package metadata rejects. A pyGAM fit/predict test and CuPy GPU
matrix multiplication pass, but these targeted checks do not validate every
affected workflow. NumPy 2.5 also triggers a netCDF4 binary-size warning;
the NetCDF round-trip test passes.

Before merging:

- Run the normal staged Gadi container build for **27.01**. The earlier
  isolated Gadi install was not this production container build.
- Verify launchers, Jupyter and representative ACCESS analysis workflows.
- Review the metadata conflicts, netCDF4 warning and changes in numerical
  libraries, compilers and GUI support described in the release notes.

The repository's PR test job is currently disabled. A successful build alone
does not cover the workflow checks above. Merging invokes the existing
push-to-main deployment workflow and advances the module aliases.
