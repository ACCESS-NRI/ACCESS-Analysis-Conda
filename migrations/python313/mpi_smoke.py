"""Run with two MPI ranks; check MPI and the existing serial Python I/O bindings."""
import json
import sys
from pathlib import Path

import h5py
from mpi4py import MPI
import netCDF4
from netCDF4 import Dataset
import numpy as np

comm = MPI.COMM_WORLD
if "--require-nci" in sys.argv:
    maps = Path("/proc/self/maps").read_text()
    assert "/apps/openmpi/5.0.8/lib/libmpi.so" in maps, MPI.Get_library_version()
assert comm.size == 2, f"Expected two ranks, got {comm.size}"
assert comm.allreduce(comm.rank + 1) == 3
base = sys.argv[1]
if comm.rank == 0:
    with Dataset(base + ".nc", "w") as dataset:
        dataset.createDimension("rank", comm.size)
        dataset.createVariable("rank", "i4", ("rank",))[:] = [0, 1]
    with Dataset(base + ".nc") as dataset:
        np.testing.assert_array_equal(dataset["rank"][:], [0, 1])
comm.Barrier()
if not h5py.get_config().mpi:
    if comm.rank == 0:
        print(json.dumps({"mpi": MPI.Get_library_version(), "ranks": comm.size,
                          "netcdf_serial_io": "passed",
                          "netcdf4_python_parallel_enabled": bool(netCDF4.__has_parallel4_support__),
                          "h5py_mpi_enabled": False}))
    sys.exit(0)
with h5py.File(base + ".h5", "w", driver="mpio", comm=comm) as dataset:
    variable = dataset.create_dataset("rank", (comm.size,), dtype="i4")
    variable[comm.rank] = comm.rank
comm.Barrier()
if comm.rank == 0:
    with h5py.File(base + ".h5") as dataset:
        np.testing.assert_array_equal(dataset["rank"][:], [0, 1])
    print(json.dumps({"mpi": MPI.Get_library_version(), "ranks": comm.size,
                      "netcdf_serial_io": "passed", "hdf5_parallel": "passed"}))
