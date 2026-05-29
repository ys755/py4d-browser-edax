import warnings
from typing import TYPE_CHECKING

from PyQt5.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QMessageBox,
)

if TYPE_CHECKING:
    from py4D_browser import DataViewer


class EDAXUPPlugin:
    """py4d-browser plugin: load EDAX TSL UP1/UP2 EBSD pattern files."""

    plugin_id = "edax.up.reader"
    display_name = "EDAX UP1/UP2..."
    uses_single_action = True

    def __init__(self, parent: "DataViewer", plugin_action=None, **kwargs):
        self.parent = parent
        if plugin_action is not None:
            plugin_action.triggered.connect(self._on_action)

    def close(self):
        pass

    def _on_action(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self.parent,
            "Open EDAX UP1/UP2 file",
            "",
            "EDAX UP files (*.up1 *.up2);;All files (*.*)",
        )
        if not filepath:
            return

        nav_shape, ok = self._get_nav_shape_if_needed(filepath)
        if not ok:
            return

        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                from ._reader import read_edax_up
                dc = read_edax_up(filepath, nav_shape=nav_shape)

            for w in caught:
                QMessageBox.warning(self.parent, "EDAX UP reader", str(w.message))

            self.parent.datacube = dc
            self.parent.signal_datacube_changed.emit()

        except Exception as exc:
            QMessageBox.critical(self.parent, "EDAX UP load error", str(exc))

    def _get_nav_shape_if_needed(self, filepath):
        """Return (nav_shape, ok). Prompts user only for version-1 files."""
        import numpy as np

        with open(filepath, "rb") as f:
            version = int(np.frombuffer(f.read(4), dtype=np.uint32)[0])

        if version >= 3:
            return None, True  # shape is in the header

        # Version 1: ask the user
        text, ok = QInputDialog.getText(
            self.parent,
            "Scan dimensions required",
            "Version-1 UP file has no embedded scan dimensions.\n"
            "Enter scan shape as  rows, cols  (e.g. 100,100).\n"
            "Leave blank to load as a flat 1-D stack.",
        )
        if not ok:
            return None, False

        text = text.strip()
        if not text:
            return None, True  # flat 1-D fallback

        try:
            parts = [int(x.strip()) for x in text.split(",")]
            if len(parts) != 2 or any(p <= 0 for p in parts):
                raise ValueError
            return tuple(parts), True
        except ValueError:
            QMessageBox.critical(
                self.parent,
                "Invalid input",
                f"Could not parse '{text}' as rows,cols.",
            )
            return None, False
