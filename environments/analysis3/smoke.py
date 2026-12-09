import json
import os
import sys
import tempfile
from pathlib import Path

import netCDF4
import numpy as np
import parcels
import pyarrow.parquet as pq
import xarray as xr
import zarr

assert parcels.__version__ == "4.0.4", parcels.__version__
assert sys.version_info[:2] == (3, 13), sys.version
assert int(zarr.__version__.split(".")[0]) == 3

with tempfile.TemporaryDirectory(dir=os.environ.get("PBS_JOBFS")) as tmp:
    tmp = Path(tmp)
    ds = xr.Dataset(
        {
            "U": (("time", "lat", "lon"), np.ones((2, 3, 3), dtype=np.float32)),
            "V": (("time", "lat", "lon"), np.zeros((2, 3, 3), dtype=np.float32)),
        },
        coords={
            "time": np.array(["2026-01-01T00:00:00", "2026-01-01T01:00:00"], dtype="datetime64[s]"),
            "lat": [0.0, 1.0, 2.0],
            "lon": [0.0, 1.0, 2.0],
        },
    )
    ds.time.attrs["axis"] = "T"
    ds.lat.attrs.update(axis="Y", units="degrees_north", standard_name="latitude")
    ds.lon.attrs.update(axis="X", units="degrees_east", standard_name="longitude")
    sgrid = parcels.convert.copernicusmarine_to_sgrid(fields={"U": ds.U, "V": ds.V})
    fieldset = parcels.FieldSet.from_sgrid_conventions(sgrid)
    pset = parcels.ParticleSet(
        fieldset, x=[0.5, 1.5], y=[0.5, 1.5], t=ds.time.values[0]
    )
    output = tmp / "particles.parquet"
    with parcels.ParticleFile(output, outputdt=60.0) as particlefile:
        particlefile.set_metadata(fieldset.mesh)
        particlefile.set_time_interval(fieldset.time_interval)
        particlefile.write(pset, 0.0)
    table = pq.read_table(output)
    assert table.num_rows == 2, table
    np.testing.assert_allclose(table["x"].to_numpy(), [0.5, 1.5])
    np.testing.assert_allclose(table["y"].to_numpy(), [0.5, 1.5])
    frame = parcels.read_particlefile(output)
    assert len(frame) == 2, frame
    del pset

    ds.to_zarr(tmp / "fields.zarr", mode="w", consolidated=False, zarr_format=3)
    with xr.open_zarr(tmp / "fields.zarr", consolidated=False) as reopened:
        xr.testing.assert_allclose(ds, reopened.load())
    ds.to_netcdf(tmp / "fields.nc", engine="netcdf4")
    with xr.open_dataset(tmp / "fields.nc") as reopened:
        xr.testing.assert_allclose(ds, reopened.load())

print(json.dumps({
    "python": sys.version.split()[0],
    "parcels": parcels.__version__,
    "zarr": zarr.__version__,
    "xarray": xr.__version__,
    "netCDF4": netCDF4.__version__,
    "checks": ["SGRID FieldSet", "ParticleSet", "Parcels Parquet write/read", "Zarr 3 roundtrip", "NetCDF roundtrip"],
}))
print("PARCELS 4.0.4 RUNTIME VALIDATION PASSED")
