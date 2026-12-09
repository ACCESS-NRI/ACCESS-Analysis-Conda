# analysis3 environment

## Changes proposed for 27.01

The next environment uses **Python 3.13.18** and updates the scientific
Python stack. On deployment, `analysis3` will point to **26.12** and
`analysis3-unstable` will point to **27.01**.

Parcels is updated to **4.0.4**. The build checks its Parquet output and
Zarr 3 and NetCDF round trips in the staged Python 3.13 image.

| Package | 26.12 | 27.01 candidate |
| --- | --- | --- |
| Python | 3.12.13 | 3.13.18 |
| NumPy | 2.4.6 | 2.5.5 |
| SciPy | 1.17.1 | 1.18.1 |
| pandas | 2.3.3 | 2.3.3 |
| Matplotlib | 3.10.9 | 3.11.2 |
| scikit-image | 0.26.0 | 0.26.0 |
| scikit-learn | 1.8.0 | 1.9.1 |
| Dask / distributed | 2026.1.2 | 2026.11.0 |
| xarray | 2026.1.0 | 2026.12.0 |
| IPython | 9.15.0 | 9.19.1 |
| NetworkX | 3.6.1 | 3.7 |
| Zarr | 3.2.1 | 3.4.2 |
| PyTorch | 2.5.1 / CUDA 12.4 | 2.12.0 / CUDA 12.9 |
| TensorFlow (CPU) | 2.19.1 | 2.21.0 |

pandas remains below 3 because the ACCESS intake stack and `pcmdi_metrics`
require it. PyTorch now comes from conda-forge with a required CUDA build;
the `pytorch` channel and `pytorch-cuda` metapackage are removed. V100 GPU
checks passed for the selected build. OpenMPI **5.0.8** and UCX **1.18.1**
continue to match the existing NCI library replacements.

Other changes to review include **OpenBLAS replacing MKL**, **OpenCV 5.0
using a headless build**, **xclim 1.0.1**, **GDAL 3.12.2**, **Rasterio 1.5.0**,
and **PyArrow 24**. OpenCV GUI functions require a different build.
The GCC compiler package moves from 15.2 to 14.4 and Eigen from 5.0.1 to
3.4.0 as part of the compatible dependency solution.

**`pys2index` is temporarily omitted from 27.01.** ESMValTool's AERONET and
NOAA GML surface-flask CO₂, CH₄ and N₂O CMORizers require it to order stations
using S2 cell IDs. Converting those raw observations is therefore unavailable
in 27.01; use `conda/analysis3-26.12` for those conversions. Diagnostics that
consume already-converted data do not require this CMORization step. The
now-unused `s2geometry` dependency is also removed. No custom package
publication is required for this candidate.

**This is a draft release pending staged build and workflow validation.**
The targeted runtime tests, known metadata conflicts and remaining release
checks are in the
[Python 3.13 migration notes](../../migrations/python313/README.md).

## Changes in 26.12

The build repairs Python command launchers that still point into a temporary
build directory, including `mkfigs-*`, `LavaVu`, `esgdrs`, and `esgmapfile`
([#527](https://github.com/ACCESS-NRI/ACCESS-Analysis-Conda/issues/527)).
Repairs also run when updating an existing image without package changes, and
the repaired image is staged for testing and deployment. Existing installations
need to be rebuilt and deployed to receive the fix.

Sectionate requires **0.3.5 or later**, fixing incorrect transports across
the MOM tripolar grid fold, including Arctic latitude sections
([#525](https://github.com/ACCESS-NRI/ACCESS-Analysis-Conda/issues/525)).
PROJ requires **9.6.0 or later** for the Spilhaus projection used by PyGMT
([#521](https://github.com/ACCESS-NRI/ACCESS-Analysis-Conda/issues/521));
the environment already resolves PROJ 9.7.1.

Parcels is upgraded to **4.0.3**, with Zarr 3 support. Parcels 4 changes the
kernel and FieldSet APIs and writes trajectory output in Parquet format.
Existing Parcels workflows should follow the
[upstream migration guide](https://github.com/Parcels-code/Parcels/blob/v4.0.3/docs/user_guide/v4-migration.md).

**NCL is no longer included.** ESMValTool 2.15 retains Python and R support
through the `esmvaltool-python` and `esmvaltool-r` packages. Standalone NCL
scripts, ESMValTool diagnostics written in NCL, and NCL-based CMORization
scripts require an NCL-capable environment. The `esmvaltool` module alias
still follows the stable analysis3 release; after it advances to 26.12,
it will also provide Python and R support only.

For workflows requiring NCL, use the versioned `conda/analysis3-26.11`
module. That release is pinned in `retention.json` so automated retirement
keeps it available alongside newer analysis3 releases.

## How to solve the conda environment with pixi


### Importing a conda environment into pixi 

> [!IMPORTANT]
> This should only be necessary to generate a pixi.toml. If it already exists, skip this section

1. Install pixi, if you don't already have it.

2. Import the conda environment into a pixi project:
```bash

pixi init
pixi import environment.yml --format=conda-env
```

*You now have a pixi project, which you can solve. Pixi uses the `rattler` solver, which is apparently quite a lot better than `mamba` (N.B Wolf Vollprecht wrote both, and I think he's focussing primarily on `rattler` now).*

### Updating the pixi environment

Do not directly modify `environment.yml` - we are going to totally rebuild it.
Instead, you want to modify `pixi.toml`.

For package requests that specify a minimum version, use `>=` constraints
in `pixi.toml` rather than exact pins. The lockfile and generated
`environment.yml` still record exact versions for reproducible builds.

You can either:

- edit `pixi.toml` directly, or
- use pixi commands such as:

```bash
pixi add <package>
pixi remove <package>
```

If you need to target a specific dependency group or channel, adjust the command accordingly and let pixi update `pixi.toml` for you.

Once you've added/removed whatever you were after, rebuild the environment.

### Rebuilding the conda environment from pixi

Once you've updated `pixi.toml`, use the task:

```bash
pixi run rebuild-env
```

That task handles the lock/update flow and regenerates `environment.yml` for you.

On macOS, add `--as-is`:

```bash
pixi run --as-is rebuild-env
```

The workspace only targets `linux-64`, so a plain `pixi run` fails with `unsupported-platform`
when it tries to activate the environment. `--as-is` skips that activation; the task itself only
needs the `pixi` binary and `grep`, and it renders `linux-64` explicitly, so the output is
byte-identical to a Linux run.

If you wanted to use pixi shell at this point, instead of creating a pixi environment, you could do:
```bash
pixi shell
```

You can verify package versions in the pixi environment with:
```bash
pixi run python
```
```python
import blah_package
blah.__version__
```
or however you might want to do it.

Then submit a PR to this repo. In theory everything will build just fine. If not, ask chatGPT for help.

### Updating the environment

1. At this point, `environment.yml` is going to be an absolute nightmare, because *every* package will be pinned. So if you want to update a package,
you'll want to edit `pixi.toml` instead. The pixi docs explain how to do this.
