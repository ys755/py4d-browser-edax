import warnings
import numpy as np
from pathlib import Path
from py4DSTEM import DataCube


def read_edax_up(filepath, nav_shape=None, mem="RAM"):
    """Read an EDAX TSL UP1 (uint8) or UP2 (uint16) binary EBSD pattern file.

    Parameters
    ----------
    filepath : str or Path
    nav_shape : tuple of int, optional
        (ny, nx) scan dimensions. Required for version-1 files when the
        desired shape differs from the flat pattern count.
    mem : {"RAM", "MEMMAP"}

    Returns
    -------
    DataCube
    """
    filepath = Path(filepath)
    dtype = np.uint8 if filepath.suffix.lower() == ".up1" else np.uint16
    itemsize = np.dtype(dtype).itemsize

    with open(filepath, "rb") as f:
        version = int(np.frombuffer(f.read(4), dtype=np.uint32)[0])
        if version == 2:
            raise ValueError("EDAX UP file version 2 is not supported")

        sx = int(np.frombuffer(f.read(4), dtype=np.uint32)[0])   # pattern width
        sy = int(np.frombuffer(f.read(4), dtype=np.uint32)[0])   # pattern height
        file_pos = int(np.frombuffer(f.read(4), dtype=np.uint32)[0])  # data offset

        nx = ny = None
        xstep = ystep = None
        hexflag = False

        if version >= 3:
            _ = np.frombuffer(f.read(1), dtype=np.uint8)[0]      # extraPatterns
            nx = int(np.frombuffer(f.read(4), dtype=np.uint32)[0])
            ny = int(np.frombuffer(f.read(4), dtype=np.uint32)[0])
            hexflag = bool(np.frombuffer(f.read(1), dtype=np.uint8)[0])
            xstep = float(np.frombuffer(f.read(8), dtype=np.float64)[0])
            ystep = float(np.frombuffer(f.read(8), dtype=np.float64)[0])

    file_size = filepath.stat().st_size
    n_available = (file_size - file_pos) // (sy * sx * itemsize)

    # Determine navigation shape
    if hexflag:
        warnings.warn(
            "Hexagonal scan grid detected; navigation will be 1-D.",
            UserWarning,
            stacklevel=2,
        )
        nav = (n_available,)
    elif version >= 3 and nx is not None and ny is not None:
        nav = (ny, nx)
    elif nav_shape is not None:
        nav = tuple(nav_shape)
    else:
        nav = (n_available,)

    n_requested = nav[0] * (nav[1] if len(nav) == 2 else 1)
    if n_requested > n_available:
        raise ValueError(
            f"nav_shape {nav} requires {n_requested} patterns but file "
            f"contains only {n_available}."
        )

    # Load pattern data
    if mem == "MEMMAP":
        flat = np.memmap(
            str(filepath), dtype=dtype, mode="r",
            offset=file_pos, shape=(n_requested, sy, sx),
        )
    else:
        flat = np.fromfile(str(filepath), dtype=dtype,
                           offset=file_pos, count=n_requested * sy * sx)
        flat = flat.reshape(n_requested, sy, sx)

    # Reshape to (Ry, Rx, Qy, Qx) — py4DSTEM DataCube convention
    if len(nav) == 2:
        data = flat.reshape(nav[0], nav[1], sy, sx)
    else:
        data = flat.reshape(nav[0], 1, sy, sx)

    dc = DataCube(data=data, name=filepath.stem)

    if xstep is not None and xstep > 0:
        dc.calibration.set_R_pixel_size(xstep)
        dc.calibration.set_R_pixel_units("um")

    return dc
