# analysis3-26.12 maintenance environment

This definition updates the existing `conda/analysis3-26.12` installation to
**Parcels 4.0.4**. It preserves all other package records from the final 26.12
definition at commit `a9b8826`, including Python 3.12 and Zarr 3.

The normal `environments/analysis3` definition now builds 27.01. Keeping the
maintenance definition separate lets the standard GitHub PR build and
merge-triggered deployment update 26.12 without changing 27.01, moving module
aliases, or running release retirement. The staged image is tested before the
build completes: Python and Jupyter launchers, Parcels imports and Parquet
output, and Zarr 3 and NetCDF round trips.

Edit `pixi.toml`, use `pixi update parcels --no-install`, and run
`pixi run --as-is rebuild-env` to regenerate the lock and Conda export.
