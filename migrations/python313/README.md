# analysis3 27.01: Python 3.13 migration

Prepared on 7 December 2026 against the 26.12 environment at
`a9b8826c9b4e7ef705cb1eba194d7e504749e62f`. The proposed environment is in
`environments/analysis3`; its release configuration builds **27.01**, with
**26.12** as the stable alias when deployed. No production deployment has
been performed as part of this preparation.

## Publication blocker

The complete environment was solved and installed using a locally rebuilt
`pys2index` 0.1.5. Its old S2/Abseil dependencies prevented the Python 3.13
TensorFlow and geospatial stack from solving together. The recipe here
builds against **s2geometry 0.14.0** and **libabseil 20260107.1** and replaces
the removed C++ `uint64` alias with `std::uint64_t`.

The draft manifest selects the `accessnri` channel for this package. The
lock preserves the tested artifact's metadata and checksum, with its local
URL replaced by the intended publication URL:

```text
https://conda.anaconda.org/accessnri/linux-64/pys2index-0.1.5-py313hf03539f_8.conda
SHA-256: e8e99583c72ac7d078ad4399701bb636bf4f719599a8c6871795736b287aba5a
```

**That URL returned HTTP 404 on 7 December 2026.** Publication is still
required: a passing `pixi lock --check` verifies manifest consistency, not
artifact availability. Do not merge or start the normal Gadi build until
this dependency is available. The PR build workflow also runs for drafts;
draft status alone does not prevent it from attempting the build.

Publish the exact tested artifact through the approved package release
process, or rebuild using the included recipe:

```bash
conda-build migrations/python313/pys2index-recipe --no-anaconda-upload \
  -c conda-forge \
  -e migrations/python313/pys2index-recipe/conda_build_config.yaml \
  --output-folder /tmp/analysis3-pys2index-channel
```

The recipe includes the upstream source checksum, patches, Linux build
variants, and six upstream tests. A rebuild can have a different checksum
or build string. If the published artifact differs, update the dependency
pin and regenerate the lock and export before repeating runtime validation.
The package binary is not committed to this repository.

## Environment and validation

See the [release notes](../../environments/analysis3/README.md) for the
changes from 26.12. The full lock contains **1,513 Conda package records**
and **23 PyPI records**. The generated environment exports 1,512 pinned
Conda packages, the exporter's `pip` entry and 23 PyPI packages, omitting
`_x86_64-microarch-level` as in the existing build process.

The candidate was solved using Pixi **0.86.0**, targeting Linux x86-64 and
glibc 2.28. The monthly preparation workflow uses the same Pixi version.
After package publication, check and regenerate the export with:

```bash
CONDA_OVERRIDE_CUDA=12.9 pixi run --as-is \
  --manifest-path environments/analysis3/pixi.toml rebuild-env
python3 environments/analysis3/check_broken_packages.py
```

The checks below used the complete installed candidate and the exact local
package artifact identified above. Moving its URL to the publication target
does not change the selected package versions, builds or checksums.

| Check | Result |
| --- | --- |
| pys2index package build | Six upstream tests passed |
| Full Conda and PyPI solve/install | Passed locally and in an isolated Gadi installation |
| Manifest/lock and normalized export | Passed |
| Broken-channel packages | Only the explicitly requested `pygamma_n` |
| Scientific and upstream pys2index tests | 41 passed locally and on Gadi |
| PyTorch, TensorFlow and pys2index in both import orders | Passed locally and on a Gadi V100 |
| V100 PyTorch matrix multiplication/autograd and CuPy | Passed |
| NCI OpenMPI 5.0.8 / UCX 1.18.1 replacements | 41 tests, two-rank MPI and native parallel NetCDF passed |
| `pip check` | Failed; see below |

The NCI test reproduced the existing build's library replacements in PBS
job-local storage, including GNU Fortran MPI. It asserted that the loaded
MPI library came from `/apps/openmpi/5.0.8`, rather than relying only on
`LD_LIBRARY_PATH`. Python netCDF4 and h5py retain the serial builds selected
in 26.12; parallel NetCDF was tested through the native C library.

The [validation status](validation/status.json) records the completed Gadi
jobs. Full execution logs are retained with the local migration evidence;
the portable test sources are included here. In an activated candidate:

```bash
python -m pytest -q migrations/python313/test_scientific_stack.py \
  migrations/python313/test_s2pointindex.py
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

- Publish and verify the rebuilt `pys2index` artifact and its checksum.
- Run the normal staged Gadi container build for **27.01**. The earlier
  isolated Gadi install was not this production container build.
- Verify launchers, Jupyter and representative ACCESS analysis workflows.
- Review the metadata conflicts, netCDF4 warning and changes in numerical
  libraries, compilers and GUI support described in the release notes.

The repository's PR test job is currently disabled. A successful build alone
does not cover the workflow checks above. Merging invokes the existing
push-to-main deployment workflow and advances the module aliases.
