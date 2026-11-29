import logging
import numpy as np
import pandas as pd
import re
from copy import deepcopy
from dataclasses import dataclass, field
from FCSBridge import FCSReader
from pathlib import Path
from RosettaX.utils.fcs_builder import FCSBuilder
from RosettaX.utils.fcs_metadata import FCSMetadata
from typing import Any, Optional, Self

logger = logging.getLogger(__name__)


_NON_APPLICABLE_DERIVED_DETECTOR_FIELDS = {
    "E": "0,0",
    "G": "",
    "V": "",
}


@dataclass
class FCSFile:
    """Expose FCSBridge recordings with RosettaX metadata and owned data slices.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to the instrument recording.
    writable : bool, optional
        Retained for compatibility. Public column and table accessors return copies.
    """

    file_path: str | Path
    writable: bool = False

    header: dict[str, Any] = field(init=False)
    text: dict[str, Any] = field(init=False)
    delimiter: str = field(init=False)
    metadata: FCSMetadata = field(init=False)

    _reader: FCSReader = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """Open the recording and adapt its metadata for RosettaX workflows."""
        self.file_path = str(self.file_path)
        self._reader = FCSReader(path=self.file_path)
        self.header = {
            "FCS version": self._reader.version,
            "Text start": self._reader.text_start,
            "Text end": self._reader.text_end,
            "Data start": self._reader.data_start,
            "Data end": self._reader.data_end,
        }
        self.delimiter = self._reader.delimiter
        keywords = {}
        detectors = {}
        for key, value in self._reader.keywords.items():
            value = value.strip()
            converted = int(value) if value.lstrip("-").isdigit() else value
            parameter = re.fullmatch(r"\$P(\d+)([A-Z]+)", key, re.IGNORECASE)
            if parameter:
                detectors.setdefault(int(parameter[1]), {})[parameter[2].upper()] = converted
            else:
                keywords[key.upper() if key.startswith("$") else key] = converted
        self.text = {"Keywords": keywords, "Detectors": detectors}
        self.metadata = FCSMetadata(
            file_path=self.file_path, header=self.header, text=self.text, delimiter=self.delimiter,
        )

    def __enter__(self) -> Self:
        logger.debug("Entering FCSFile context for file_path=%r", self.file_path)

        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc is not None:
            logger.debug(
                "Exiting FCSFile context with exception for file_path=%r, exception_type=%r, exception=%r",
                self.file_path,
                exc_type,
                exc,
            )
        else:
            logger.debug(
                "Exiting FCSFile context cleanly for file_path=%r",
                self.file_path,
            )

        self.close()

    def get_column_names(self) -> list[str]:
        return self.metadata.column_names

    def get_metadata(self) -> FCSMetadata:
        return self.metadata

    def get_detector_voltages(self) -> dict[str, float | None]:
        return self.metadata.detector_voltages

    def column_copy(
        self,
        column_name: str,
        *,
        dtype: Any = float,
        n: int | None = None,
        start: int = 0,
    ) -> np.ndarray:
        """
        Return an owned NumPy array for one column.

        This always copies, so it is safe to use after the file closes.
        """
        logger.debug(
            "Copying FCS column for file_path=%r, column_name=%r, dtype=%r, n=%r, start=%r",
            self.file_path,
            column_name,
            dtype,
            n,
            start,
        )

        try:
            column_index = self.metadata.column_names.index(str(column_name))
        except ValueError as exc:
            raise KeyError(f'Column "{column_name}" not found.') from exc
        return self._reader.column_copy(
            index=column_index, dtype=dtype, start=int(start), count=None if n is None else int(n),
        )

    def columns_copy(
        self,
        column_names: list[str],
        *,
        dtype: Any = float,
        n: int | None = None,
        start: int = 0,
    ) -> dict[str, np.ndarray]:
        """
        Return owned NumPy arrays for multiple columns.
        """
        logger.debug(
            "Copying FCS columns for file_path=%r, column_names=%r, dtype=%r, n=%r, start=%r",
            self.file_path,
            column_names,
            dtype,
            n,
            start,
        )

        result: dict[str, np.ndarray] = {}

        for name in list(column_names):
            result[str(name)] = self.column_copy(
                str(name),
                dtype=dtype,
                n=n,
                start=start,
            )

        return result

    def dataframe_copy(
        self,
        *,
        columns: list[str] | None = None,
        dtype: Any = float,
        n: int | None = None,
        start: int = 0,
        deep: bool = True,
    ) -> pd.DataFrame:
        """
        Return an owned DataFrame that can outlive the file.

        deep is kept for API compatibility, but this method always returns owned data.
        """
        if columns is None:
            columns = self.metadata.column_names

        logger.debug(
            "Copying FCS dataframe for file_path=%r, columns=%r, dtype=%r, n=%r, start=%r, deep=%r",
            self.file_path,
            columns,
            dtype,
            n,
            start,
            deep,
        )

        arrays = self.columns_copy(
            list(columns),
            dtype=dtype,
            n=n,
            start=start,
        )

        dataframe = pd.DataFrame(arrays, copy=False)

        metadata_attrs = self.metadata.to_dataframe_attrs()
        dataframe.attrs.update(deepcopy(metadata_attrs) if deep else metadata_attrs)

        logger.debug(
            "Copied FCS dataframe for file_path=%r, shape=%r, columns=%r",
            self.file_path,
            dataframe.shape,
            list(dataframe.columns),
        )

        return dataframe

    def close(self) -> None:
        """Release the FCSBridge reader and its mapped event records."""
        self._reader.close()

    @classmethod
    def builder_from_dataframe(
        cls,
        dataframe: pd.DataFrame,
        *,
        template: Optional["FCSFile"] = None,
        force_float32: bool = True,
    ) -> "FCSBuilder":
        logger.debug(
            "Creating FCSBuilder from dataframe, dataframe_shape=%r, template_file_path=%r, force_float32=%r",
            dataframe.shape,
            getattr(template, "file_path", None),
            force_float32,
        )

        if template is not None:
            keywords = dict(template.text["Keywords"])
            detectors = {
                parameter_index: dict(detector)
                for parameter_index, detector in template.text["Detectors"].items()
            }
            template_detector_names = list(template.get_column_names())
            template_detectors_by_name = {
                str(column_name): dict(detectors.get(parameter_index, {}))
                for parameter_index, column_name in enumerate(
                    template_detector_names,
                    start=1,
                )
            }
            delimiter = template.delimiter
            version = str(template.header.get("FCS version", "FCS3.1"))
        else:
            keywords = {
                "$MODE": "L",
                "$BYTEORD": "1,2,3,4",
                "$DATATYPE": "F",
            }
            detectors = {}
            template_detectors_by_name = {}
            delimiter = "|"
            version = "FCS3.1"

        keywords["$MODE"] = "L"
        keywords["$TOT"] = int(dataframe.shape[0])
        keywords["$PAR"] = int(dataframe.shape[1])

        if force_float32:
            keywords["$DATATYPE"] = "F"

        dataframe_detector_overrides = cls._normalize_detector_metadata_overrides(
            dataframe.attrs.get(
                "fcs_detector_metadata_overrides",
                {},
            )
        )

        rebuilt_detectors: dict[int, dict[str, Any]] = {}

        for parameter_index, column_name in enumerate(list(dataframe.columns), start=1):
            detector = dict(
                template_detectors_by_name.get(
                    str(column_name),
                    {},
                )
            )

            if not detector:
                detector.update(_NON_APPLICABLE_DERIVED_DETECTOR_FIELDS)

            detector.update(
                dataframe_detector_overrides.get(
                    str(column_name),
                    {},
                )
            )
            detector["N"] = str(column_name)

            if force_float32:
                detector["B"] = 32

            if "R" not in detector:
                values = dataframe[column_name].to_numpy(copy=False)

                if np.issubdtype(values.dtype, np.floating):
                    finite = values[np.isfinite(values)]
                    detector["R"] = (
                        float(max(1.0, float(np.max(finite)))) if finite.size else 1.0
                    )
                else:
                    detector["R"] = (
                        float(max(1, int(np.max(values)))) if values.size else 1.0
                    )

            rebuilt_detectors[parameter_index] = detector

        return FCSBuilder(
            dataframe=dataframe,
            keywords=keywords,
            detectors=rebuilt_detectors,
            delimiter=delimiter,
            fcs_version=version,
        )

    @staticmethod
    def _normalize_detector_metadata_overrides(
        overrides: Any,
    ) -> dict[str, dict[str, Any]]:
        """
        Normalize DataFrame detector metadata overrides keyed by column name.
        """
        if not isinstance(overrides, dict):
            return {}

        return {
            str(column_name): dict(detector_metadata)
            for column_name, detector_metadata in overrides.items()
            if isinstance(detector_metadata, dict)
        }
