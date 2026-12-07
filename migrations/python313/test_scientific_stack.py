"""Runtime checks for the staged Python 3.13 analysis3 candidate."""
import importlib
import sys

import numpy as np
import pytest


def test_python_version():
    assert sys.version_info[:2] == (3, 13)


@pytest.mark.parametrize("name", [
    "scipy", "pandas", "matplotlib", "skimage", "sklearn", "IPython",
    "networkx", "zarr", "distributed", "iris", "cartopy", "rasterio",
    "fiona", "cv2", "vtk", "pyarrow", "numba", "netCDF4", "h5py",
    "esmpy", "esmvalcore", "esmvaltool", "pcmdi_metrics",
    "parcels", "intake", "intake_esm", "pys2index", "xarray",
])
def test_import(name):
    importlib.import_module(name)


def test_xarray_netcdf_and_zarr(tmp_path):
    import xarray as xr

    data = xr.Dataset({"temperature": (("time", "x"), np.arange(12.).reshape(3, 4))})
    data.to_netcdf(tmp_path / "data.nc", engine="netcdf4")
    with xr.open_dataset(tmp_path / "data.nc", engine="netcdf4") as restored:
        xr.testing.assert_identical(data, restored)
    data.to_zarr(tmp_path / "data.zarr", mode="w", consolidated=False)
    restored = xr.open_zarr(tmp_path / "data.zarr", consolidated=False)
    xr.testing.assert_identical(data, restored.compute())
    assert data.chunk({"time": 1}).temperature.mean().compute().item() == 5.5


def test_geospatial_roundtrip(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    from pyproj import Transformer

    values = np.arange(12, dtype=np.float32).reshape(3, 4)
    path = tmp_path / "raster.tif"
    with rasterio.open(path, "w", driver="GTiff", height=3, width=4, count=1,
                       dtype="float32", crs="EPSG:4326",
                       transform=from_origin(140, -20, 1, 1)) as dataset:
        dataset.write(values, 1)
    with rasterio.open(path) as dataset:
        np.testing.assert_array_equal(dataset.read(1), values)
    assert np.isfinite(Transformer.from_crs(4326, 3857, always_xy=True).transform(150, -30)).all()


def test_numba_numpy_and_scipy():
    from numba import njit
    from scipy.linalg import solve

    @njit
    def square_sum(x):
        return (x * x).sum()

    assert square_sum(np.arange(4.)) == 14
    np.testing.assert_allclose(solve(np.eye(3), np.arange(3.)), np.arange(3.))


def test_sklearn_and_pyarrow(tmp_path):
    import pandas as pd
    from sklearn.linear_model import LinearRegression

    x = np.arange(5.).reshape(-1, 1)
    np.testing.assert_allclose(LinearRegression().fit(x, 2*x[:, 0]+1).predict(x), 2*x[:, 0]+1)
    frame = pd.DataFrame({"x": x[:, 0]})
    frame.to_parquet(tmp_path / "frame.parquet", engine="pyarrow")
    pd.testing.assert_frame_equal(frame, pd.read_parquet(tmp_path / "frame.parquet"))


def test_matplotlib_render(tmp_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [0, 1, 4])
    path = tmp_path / "plot.png"
    fig.savefig(path)
    plt.close(fig)
    assert path.stat().st_size > 1000


def test_pygam_fit_predict():
    from pygam import LinearGAM, s

    x = np.linspace(0, 1, 40).reshape(-1, 1)
    y = np.sin(x[:, 0])
    prediction = LinearGAM(s(0, n_splines=8)).fit(x, y).predict(x)
    assert np.isfinite(prediction).all()
    assert np.max(np.abs(prediction - y)) < 0.1
