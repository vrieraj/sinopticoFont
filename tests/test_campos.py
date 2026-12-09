import numpy as np
import pandas as pd
import xarray as xr

from patrones.campos import _dia_del_ano, a_1grado
from patrones.era5 import AREA, LAT, LON


def test_a_1grado_conserva_campos_lineales_y_centra_las_celdas():
    lat = np.arange(AREA[0], AREA[2] - 0.01, -0.25)
    lon = np.arange(AREA[1], AREA[3] + 0.01, 0.25)
    campo = 3 * lat[:, None] + 2 * lon[None, :]
    out = a_1grado(campo)
    clat, clon = np.arange(LAT[1], LAT[0] - 1, -1.0), np.arange(LON[0], LON[1] + 1, 1.0)
    assert out.shape == (36, 51)
    np.testing.assert_allclose(out, 3 * clat[:, None] + 2 * clon[None, :])


def test_a_1grado_promedia_el_bloque():
    a = np.zeros((9, 5))
    a[2, 2] = 16.0          # centro de la primera celda: peso (1/4)·(1/4)
    a[0, 0] = 16.0          # esquina compartida: peso (1/8)·(1/8)
    out = a_1grado(a)
    np.testing.assert_allclose(out[0, 0], 16 / 16 + 16 / 64)
    np.testing.assert_allclose(out[1, 0], 0)


def test_dia_del_ano_sin_29_de_febrero():
    f = xr.DataArray(pd.to_datetime(["2024-02-28", "2024-02-29", "2024-03-01", "2023-03-01", "2024-12-31"]))
    assert list(_dia_del_ano(f)) == [58, 58, 59, 59, 364]
