"""Scattering calibration standard table behavior."""

import logging
from RosettaX.utils import RuntimeConfig
from RosettaX.workflow import parameters, scattering
from RosettaX.workflow.table import services as table_services
from typing import Any

logger = logging.getLogger(__name__)


class ScatteringCalibrationStandardTable:
    """
    Helpers for the scattering calibration standard table section.
    """

    sphere_table_columns = parameters.table.sphere_table_columns
    core_shell_table_columns = parameters.table.core_shell_table_columns

    @classmethod
    def build_state_from_runtime_config(
        cls,
        *,
        runtime_config: RuntimeConfig,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """
        Build scattering calibration standard table columns and rows from runtime configuration.
        """
        resolved_scatterer_preset = scattering.ModelConfiguration.resolve_runtime_scatterer_preset(
            runtime_config.get_str(
                "particle_model.scatterer_preset",
                default="",
            )
        )

        if scattering.ModelConfiguration.scatterer_preset_disables_manual_controls(
            preset_name=resolved_scatterer_preset,
        ):
            preset_table_state = scattering.ModelConfiguration.build_table_state_from_scatterer_preset(
                preset_name=resolved_scatterer_preset,
                wavelength_nm=runtime_config.get_float(
                    "optics.wavelength_nm",
                    default=488.0,
                ),
            )

            if preset_table_state is not None:
                logger.debug(
                    "Built scattering calibration standard table state from scatterer preset stored in runtime config. resolved_scatterer_preset=%r",
                    resolved_scatterer_preset,
                )
                preset_columns, preset_rows = preset_table_state
                return preset_columns, cls.normalize_rows(
                    mie_model=parameters.table.resolve_mie_model(
                        runtime_config.get_str(
                            "particle_model.mie_model",
                            default=parameters.table.MIE_MODEL_SOLID_SPHERE,
                        )
                    ),
                    rows=preset_rows,
                    wavelength_nm=runtime_config.get_float(
                        "optics.wavelength_nm",
                        default=488.0,
                    ),
                )

        resolved_mie_model = parameters.table.resolve_mie_model(
            runtime_config.get_str(
                "particle_model.mie_model",
                default=parameters.table.MIE_MODEL_SOLID_SPHERE,
            )
        )

        columns = parameters.table.get_table_columns_for_model(
            resolved_mie_model,
        )

        if not resolved_scatterer_preset:
            return columns, []

        rows = parameters.table.populate_table_from_runtime_defaults(
            mie_model=resolved_mie_model,
            runtime_particle_diameters_nm=runtime_config.get_path(
                "particle_model.particle_diameter_nm",
                default=[],
            ),
            runtime_core_diameters_nm=runtime_config.get_path(
                "particle_model.core_diameter_nm",
                default=[],
            ),
            runtime_shell_thicknesses_nm=runtime_config.get_path(
                "particle_model.shell_thickness_nm",
                default=[],
            ),
        )

        if cls.table_is_effectively_empty(mie_model=resolved_mie_model, rows=rows):
            rows = []

        logger.debug(
            "Built scattering calibration standard table state from runtime config. resolved_mie_model=%r columns=%r rows=%r",
            resolved_mie_model,
            columns,
            rows,
        )

        return columns, cls.normalize_rows(
            mie_model=resolved_mie_model,
            rows=rows,
            wavelength_nm=runtime_config.get_float(
                "optics.wavelength_nm",
                default=488.0,
            ),
        )

    @classmethod
    def build_state_for_model_selection(
        cls,
        *,
        mie_model: Any,
        current_rows: list[dict[str, Any]] | None,
        wavelength_nm: Any = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
        """
        Build the table state for a Mie model change.

        Preserve compatible table values while switching the particle model.
        """
        resolved_mie_model = parameters.table.resolve_mie_model(
            mie_model,
        )

        next_columns = cls.get_columns_for_model(
            resolved_mie_model,
        )

        if current_rows == []:
            return next_columns, []

        next_rows = cls.remap_rows_to_model(
            mie_model=resolved_mie_model,
            current_rows=current_rows,
        )

        return next_columns, cls.normalize_rows(
            mie_model=resolved_mie_model,
            rows=next_rows,
            wavelength_nm=wavelength_nm,
        )

    @classmethod
    def get_columns_for_model(
        cls,
        mie_model: Any,
    ) -> list[dict[str, Any]]:
        """
        Return scattering calibration standard table columns for a Mie model.
        """
        return parameters.table.get_table_columns_for_model(
            mie_model,
        )

    @classmethod
    def get_user_data_column_ids_for_model(
        cls,
        mie_model: Any,
    ) -> list[str]:
        """
        Return table columns that should count as user data for a Mie model.
        """
        resolved_mie_model = parameters.table.resolve_mie_model(
            mie_model,
        )

        return table_services.get_column_ids(
            columns=parameters.table.get_table_columns_for_model(
                resolved_mie_model,
            ),
        )

    @classmethod
    def normalize_rows(
        cls,
        *,
        mie_model: Any,
        rows: list[dict[str, Any]] | None,
        wavelength_nm: Any = None,
    ) -> list[dict[str, Any]]:
        """
        Normalize scattering table rows for a Mie model.
        """
        return parameters.table.normalize_table_rows(
            mie_model=parameters.table.resolve_mie_model(
                mie_model,
            ),
            current_rows=rows,
            wavelength_nm=wavelength_nm,
        )

    @classmethod
    def table_is_effectively_empty(
        cls,
        *,
        mie_model: Any,
        rows: list[dict[str, Any]] | None,
    ) -> bool:
        """
        Return whether the scattering calibration standard table has no useful data.
        """
        resolved_mie_model = parameters.table.resolve_mie_model(
            mie_model,
        )

        return table_services.table_is_effectively_empty(
            rows=cls.normalize_rows(
                mie_model=resolved_mie_model,
                rows=rows,
            ),
            user_data_column_ids=cls.get_user_data_column_ids_for_model(
                resolved_mie_model,
            ),
        )

    @classmethod
    def should_rebuild_from_runtime_config(
        cls,
        *,
        mie_model: Any,
        profile_load_event_data: Any,
        current_rows: list[dict[str, Any]] | None,
    ) -> bool:
        """
        Decide whether a runtime configuration update should overwrite the table.
        """
        resolved_mie_model = parameters.table.resolve_mie_model(
            mie_model,
        )

        return table_services.should_rebuild_table_from_runtime_config(
            profile_load_was_requested=table_services.profile_load_was_requested(
                profile_load_event_data=profile_load_event_data,
            ),
            current_rows=cls.normalize_rows(
                mie_model=resolved_mie_model,
                rows=current_rows,
            ),
            user_data_column_ids=cls.get_user_data_column_ids_for_model(
                resolved_mie_model,
            ),
        )

    @classmethod
    def remap_rows_to_model(
        cls,
        *,
        mie_model: Any,
        current_rows: list[dict[str, Any]] | None,
    ) -> list[dict[str, str]]:
        """
        Remap current table rows to a Mie model schema.
        """
        return parameters.table.remap_table_rows_to_model(
            mie_model=parameters.table.resolve_mie_model(
                mie_model,
            ),
            current_rows=current_rows,
        )

    @classmethod
    def add_empty_row(
        cls,
        *,
        mie_model: Any,
        rows: list[dict[str, Any]] | None,
    ) -> list[dict[str, Any]]:
        """
        Add one empty scattering calibration standard row.
        """
        resolved_mie_model = parameters.table.resolve_mie_model(
            mie_model,
        )

        return table_services.append_empty_row(
            rows=rows,
            empty_row=parameters.table.build_empty_row_for_model(
                resolved_mie_model,
            ),
        )

    @classmethod
    def reset_rows_for_model(
        cls,
        *,
        mie_model: Any,
        row_count: int = 3,
    ) -> list[dict[str, str]]:
        """
        Reset the scattering calibration standard table.
        """
        return parameters.table.build_empty_rows_for_model(
            parameters.table.resolve_mie_model(
                mie_model,
            ),
            row_count=row_count,
        )

    @classmethod
    def clear_measured_peak_positions(
        cls,
        *,
        rows: list[dict[str, Any]] | None,
    ) -> list[dict[str, Any]]:
        """
        Clear measured peak positions.
        """
        return table_services.clear_columns(
            rows=rows,
            column_ids=[
                parameters.table.COLUMN_MEASURED_PEAK_POSITION,
            ],
        )

    @classmethod
    def clear_expected_coupling(
        cls,
        *,
        rows: list[dict[str, Any]] | None,
    ) -> list[dict[str, Any]]:
        """
        Clear expected coupling values.
        """
        return table_services.clear_columns(
            rows=rows,
            column_ids=[
                parameters.table.COLUMN_EXPECTED_COUPLING,
                parameters.table.COLUMN_EXPECTED_CROSS_SECTION_NM2,
            ],
        )

    @classmethod
    def build_parameters_payload(
        cls,
        *,
        mie_model: Any,
        medium_refractive_index: Any,
        particle_refractive_index: Any,
        core_refractive_index: Any,
        shell_refractive_index: Any,
        wavelength_nm: Any,
        detector_numerical_aperture: Any,
        detector_cache_numerical_aperture: Any,
        blocker_bar_numerical_aperture: Any,
        detector_sampling: Any,
        detector_phi_angle_degree: Any,
        detector_gamma_angle_degree: Any,
    ) -> dict[str, Any]:
        """
        Build the serializable calibration standard Mie parameter payload.
        """
        resolved_mie_model = parameters.table.resolve_mie_model(
            mie_model,
        )

        return scattering.build_mie_parameter_payload(
            mie_model=resolved_mie_model,
            medium_refractive_index=medium_refractive_index,
            particle_refractive_index=particle_refractive_index,
            core_refractive_index=core_refractive_index,
            shell_refractive_index=shell_refractive_index,
            wavelength_nm=wavelength_nm,
            detector_numerical_aperture=detector_numerical_aperture,
            detector_cache_numerical_aperture=detector_cache_numerical_aperture,
            blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
            detector_sampling=detector_sampling,
            detector_phi_angle_degree=detector_phi_angle_degree,
            detector_gamma_angle_degree=detector_gamma_angle_degree,
        )

    @classmethod
    def compute_model_for_rows(
        cls,
        *,
        mie_model: Any,
        current_rows: list[dict[str, Any]] | None,
        medium_refractive_index: Any,
        particle_refractive_index: Any,
        core_refractive_index: Any,
        shell_refractive_index: Any,
        wavelength_nm: Any,
        detector_numerical_aperture: Any,
        detector_cache_numerical_aperture: Any,
        blocker_bar_numerical_aperture: Any,
        detector_sampling: Any,
        detector_phi_angle_degree: Any,
        detector_gamma_angle_degree: Any,
        detector_configuration_preset: Any = None,
        detector_angular_weighting_json: Any = None,
        logger: logging.Logger,
        raise_on_error: bool = False,
    ) -> list[dict[str, str]]:
        """
        Compute modeled coupling values for the scattering calibration standard rows.
        """
        resolved_mie_model = parameters.table.resolve_mie_model(
            mie_model,
        )

        if not current_rows:
            return parameters.table.build_empty_rows_for_model(
                resolved_mie_model,
                row_count=3,
            )

        return parameters.compute_model_for_rows(
            mie_model=resolved_mie_model,
            current_rows=current_rows,
            medium_refractive_index=medium_refractive_index,
            particle_refractive_index=particle_refractive_index,
            core_refractive_index=core_refractive_index,
            shell_refractive_index=shell_refractive_index,
            wavelength_nm=wavelength_nm,
            detector_numerical_aperture=detector_numerical_aperture,
            detector_cache_numerical_aperture=detector_cache_numerical_aperture,
            blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
            detector_sampling=detector_sampling,
            detector_phi_angle_degree=detector_phi_angle_degree,
            detector_gamma_angle_degree=detector_gamma_angle_degree,
            detector_configuration_preset=detector_configuration_preset,
            detector_angular_weighting_json=detector_angular_weighting_json,
            logger=logger,
            raise_on_error=raise_on_error,
        )


sphere_table_columns = ScatteringCalibrationStandardTable.sphere_table_columns
core_shell_table_columns = ScatteringCalibrationStandardTable.core_shell_table_columns


def build_table_state_from_runtime_config(
    *,
    runtime_config: RuntimeConfig,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Compatibility wrapper.
    """
    return ScatteringCalibrationStandardTable.build_state_from_runtime_config(
        runtime_config=runtime_config,
    )


def get_user_data_column_ids_for_model(
    mie_model: Any,
) -> list[str]:
    """
    Compatibility wrapper.
    """
    return ScatteringCalibrationStandardTable.get_user_data_column_ids_for_model(
        mie_model,
    )


def should_rebuild_table_from_runtime_config(
    *,
    mie_model: Any,
    profile_load_event_data: Any,
    current_rows: list[dict[str, Any]] | None,
) -> bool:
    """
    Compatibility wrapper.
    """
    return ScatteringCalibrationStandardTable.should_rebuild_from_runtime_config(
        mie_model=mie_model,
        profile_load_event_data=profile_load_event_data,
        current_rows=current_rows,
    )


def table_is_effectively_empty(
    *,
    mie_model: Any,
    rows: list[dict[str, Any]] | None,
) -> bool:
    """
    Compatibility wrapper.
    """
    return ScatteringCalibrationStandardTable.table_is_effectively_empty(
        mie_model=mie_model,
        rows=rows,
    )


def add_empty_row_for_model(
    *,
    mie_model: Any,
    rows: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """
    Compatibility wrapper.
    """
    return ScatteringCalibrationStandardTable.add_empty_row(
        mie_model=mie_model,
        rows=rows,
    )


def compute_model_for_rows(
    *,
    mie_model: Any,
    current_rows: list[dict[str, Any]] | None,
    medium_refractive_index: Any,
    particle_refractive_index: Any,
    core_refractive_index: Any,
    shell_refractive_index: Any,
    wavelength_nm: Any,
    detector_numerical_aperture: Any,
    detector_cache_numerical_aperture: Any,
    blocker_bar_numerical_aperture: Any,
    detector_sampling: Any,
    detector_phi_angle_degree: Any,
    detector_gamma_angle_degree: Any,
    detector_configuration_preset: Any = None,
    detector_angular_weighting_json: Any = None,
    logger: logging.Logger,
) -> list[dict[str, str]]:
    """
    Compatibility wrapper.
    """
    return ScatteringCalibrationStandardTable.compute_model_for_rows(
        mie_model=mie_model,
        current_rows=current_rows,
        medium_refractive_index=medium_refractive_index,
        particle_refractive_index=particle_refractive_index,
        core_refractive_index=core_refractive_index,
        shell_refractive_index=shell_refractive_index,
        wavelength_nm=wavelength_nm,
        detector_numerical_aperture=detector_numerical_aperture,
        detector_cache_numerical_aperture=detector_cache_numerical_aperture,
        blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
        detector_sampling=detector_sampling,
        detector_phi_angle_degree=detector_phi_angle_degree,
        detector_gamma_angle_degree=detector_gamma_angle_degree,
        detector_configuration_preset=detector_configuration_preset,
        detector_angular_weighting_json=detector_angular_weighting_json,
        logger=logger,
    )


def build_scattering_parameters_payload(
    *,
    mie_model: Any,
    medium_refractive_index: Any,
    particle_refractive_index: Any,
    core_refractive_index: Any,
    shell_refractive_index: Any,
    wavelength_nm: Any,
    detector_numerical_aperture: Any,
    detector_cache_numerical_aperture: Any,
    blocker_bar_numerical_aperture: Any,
    detector_sampling: Any,
    detector_phi_angle_degree: Any,
    detector_gamma_angle_degree: Any,
) -> dict[str, Any]:
    """
    Compatibility wrapper.
    """
    return ScatteringCalibrationStandardTable.build_parameters_payload(
        mie_model=mie_model,
        medium_refractive_index=medium_refractive_index,
        particle_refractive_index=particle_refractive_index,
        core_refractive_index=core_refractive_index,
        shell_refractive_index=shell_refractive_index,
        wavelength_nm=wavelength_nm,
        detector_numerical_aperture=detector_numerical_aperture,
        detector_cache_numerical_aperture=detector_cache_numerical_aperture,
        blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
        detector_sampling=detector_sampling,
        detector_phi_angle_degree=detector_phi_angle_degree,
        detector_gamma_angle_degree=detector_gamma_angle_degree,
    )
