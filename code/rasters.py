"""The nighttime-light rasters of the Data section, ready to draw.

`prepare()` turns the two raw GeoTIFFs into arrays on one projected grid: the
radiance of the initial year, of the final year, their difference, and their
log change, the change measure of NTL4Bolivia (D-0038).
It is called by `01_build.py`, and by the replication runner, which rebuilds
the figures from the committed raw files in a sandbox, so the two routes
cannot prepare the rasters differently.

Every step is a choice recorded in DECISIONS.md (D-0038):

1. The difference is taken on the native grid, before anything moves, so it
   is exactly 2024 minus 2012 for every pixel.
2. Each array is reprojected to config.CRS_PROJECTED, the CRS of every other
   map, on one grid of config.RASTER_RES_M metres with nearest-neighbour
   resampling, so no value is averaged with its neighbours.
3. Every pixel whose centre lies outside Bolivia becomes NaN.
4. Each pixel lit in either year gets the log change of NTL4Bolivia,
   ln((x1 + eps) / (x0 + eps)), with eps a tenth of the median positive
   pixel of the two years, the rule of the atlas (config.NTL_EPS_SHARE).
   A pixel dark in both years has no log change and is not drawn.
5. For print, each block of config.RASTER_BLOCK x RASTER_BLOCK pixels keeps
   its brightest pixel, or, for a change, the pixel that moved most, so a
   single lit village is not averaged away when the figure is printed.
"""
from __future__ import annotations

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

import config as C


def read(key: str) -> tuple[np.ndarray, object, object]:
    with rasterio.open(C.raw_path(key)) as src:
        return src.read(1).astype("float32"), src.transform, src.crs


def target_grid(outline) -> tuple[object, int, int, list[float]]:
    """A grid in metres that covers the outline in whole blocks."""
    res, k = C.RASTER_RES_M, C.RASTER_BLOCK
    xmin, ymin, xmax, ymax = outline.total_bounds
    step = res * k
    width = int(np.ceil((xmax - xmin) / step)) * k
    height = int(np.ceil((ymax - ymin) / step)) * k
    left, top = float(np.floor(xmin)), float(np.ceil(ymax))
    extent = [left, left + width * res, top - height * res, top]
    return from_origin(left, top, res, res), width, height, extent


def warp(arr: np.ndarray, src_transform, src_crs, dst_transform, width: int,
         height: int) -> np.ndarray:
    out = np.full((height, width), np.nan, dtype="float32")
    reproject(arr, out, src_transform=src_transform, src_crs=src_crs,
              dst_transform=dst_transform, dst_crs=C.CRS_PROJECTED,
              resampling=Resampling.nearest, dst_nodata=np.nan)
    return out


def blocks(arr: np.ndarray) -> np.ndarray:
    k = C.RASTER_BLOCK
    h, w = arr.shape
    return arr.reshape(h // k, k, w // k, k).transpose(0, 2, 1, 3).reshape(h // k, w // k, k * k)


def pool_max(arr: np.ndarray) -> np.ndarray:
    """The brightest pixel of each block; NaN only where the block is all NaN."""
    b = blocks(arr)
    out = np.full(b.shape[:2], np.nan, dtype="float32")
    any_ = ~np.isnan(b).all(axis=2)
    out[any_] = np.nanmax(b[any_], axis=1)
    return out


def pool_extreme(arr: np.ndarray) -> np.ndarray:
    """The pixel of each block with the largest absolute value, sign kept."""
    b = blocks(arr)
    out = np.full(b.shape[:2], np.nan, dtype="float32")
    any_ = ~np.isnan(b).all(axis=2)
    sub = b[any_]
    idx = np.nanargmax(np.where(np.isnan(sub), -1.0, np.abs(sub)), axis=1)
    out[any_] = sub[np.arange(len(sub)), idx]
    return out


def epsilon(initial: np.ndarray, final: np.ndarray) -> float:
    """A tenth of the median positive pixel of the two years, pooled: the
    epsilon NTL4Bolivia uses for its log scales and its change maps."""
    v = np.concatenate([initial[initial > 0], final[final > 0]])
    return float(C.NTL_EPS_SHARE * np.median(v))


def log_change(initial: np.ndarray, final: np.ndarray, eps: float) -> np.ndarray:
    """ln((x1 + eps) / (x0 + eps)) where either year is lit; NaN elsewhere."""
    floor = C.NTL_STRETCH["floor"]
    out = np.full(initial.shape, np.nan, dtype="float32")
    lit = (initial >= floor) | (final >= floor)
    out[lit] = np.log((final[lit].astype(float) + eps) / (initial[lit].astype(float) + eps))
    return out


def nation(dept_raw):
    """The national outline, dissolved from the raw departments after the
    projection of every other map, and a copy simplified for drawing."""
    import geopandas as gpd
    dept = dept_raw.to_crs(C.CRS_PROJECTED).sort_values(C.unit_col(), kind="mergesort")
    full = gpd.GeoDataFrame(geometry=[dept.union_all()], crs=C.CRS_PROJECTED)
    drawn = full.copy()
    drawn["geometry"] = drawn.geometry.simplify(C.MAP_SIMPLIFY_M, preserve_topology=True)
    return full, drawn


def build(dept_raw) -> None:
    """Write the national outline and the prepared rasters into data/derived/."""
    full, drawn = nation(dept_raw)
    drawn.to_file(C.DERIVED / C.NATION_MAP, driver="GPKG")
    save(C.DERIVED / C.NTL_RASTERS, prepare(full.geometry))


def prepare(outline) -> dict:
    """outline: the national outline, a GeoSeries in config.CRS_PROJECTED.

    Returns the three drawing arrays, the extent of the grid in metres, and
    the unpooled values inside Bolivia that the stretch gates of
    02_validate.py read.
    """
    initial, t0, crs0 = read("raster_initial")
    final, t1, crs1 = read("raster_final")
    if initial.shape != final.shape or t0 != t1 or crs0 != crs1:
        raise RuntimeError("the two light rasters are not on one grid")
    change = final - initial

    dst, width, height, extent = target_grid(outline)
    inside = ~geometry_mask(list(outline.geometry), out_shape=(height, width),
                            transform=dst)
    full = {}
    for name, arr in (("initial", initial), ("final", final), ("change", change)):
        w = warp(arr, t0, crs0, dst, width, height)
        w[~inside] = np.nan
        full[name] = w
    i0, i1 = full["initial"][inside], full["final"][inside]
    eps = epsilon(i0, i1)
    lp = log_change(np.nan_to_num(full["initial"]), np.nan_to_num(full["final"]), eps)
    lp[~inside] = np.nan
    return {
        "initial": pool_max(full["initial"]),
        "final": pool_max(full["final"]),
        "change": pool_extreme(full["change"]),
        "log_change": pool_extreme(lp),
        "inside_log_change": lp[inside],
        "eps": np.float64(eps),
        "extent": np.asarray(extent, dtype="float64"),
        "inside_initial": full["initial"][inside],
        "inside_final": full["final"][inside],
        "inside_change": full["change"][inside],
    }


def save(path, prepared: dict) -> None:
    np.savez_compressed(path, **prepared)
