"""Peak fitting, classification, and diagnostics for Rosetta bead signals."""

import logging
import numpy as np
from collections.abc import Callable
from scipy.special import stdtrit
from typing import Any

logger = logging.getLogger(__name__)


def find_separated_fluorescence_gate(
    *, values: np.ndarray, minimum_events: int,
) -> float | None:
    """Return a cutoff in a wide, nearly empty gap between two populated bands.

    Parameters
    ----------
    values : ndarray
        Fluorescence intensities in arbitrary units.
    minimum_events : int
        Minimum event count on each side of the gap.

    Returns
    -------
    float or None
        Midpoint in log intensity, returned in original channel units.
    """
    positive = values[np.isfinite(values) & (values > 0)]
    if positive.size < 2 * minimum_events:
        return None
    bin_count = min(256, max(64, int(np.sqrt(positive.size))))
    counts, edges = np.histogram(np.log10(positive), bins=bin_count)
    smoothed = smooth_counts(counts=counts.astype(float), window_size=7)
    left_height = np.r_[0.0, np.maximum.accumulate(smoothed[:-1])]
    right_height = np.r_[np.maximum.accumulate(smoothed[:0:-1])[::-1], 0.0]
    sparse = smoothed <= 0.01 * np.minimum(left_height, right_height)
    starts = np.flatnonzero(sparse & ~np.r_[False, sparse[:-1]])
    stops = np.flatnonzero(sparse & ~np.r_[sparse[1:], False]) + 1
    cumulative = np.r_[0, np.cumsum(counts)]
    gaps = [
        (edges[stop] - edges[start], start, stop)
        for start, stop in zip(starts, stops, strict=True)
        if edges[stop] - edges[start] >= 0.25
        and cumulative[start] >= max(minimum_events, positive.size / 2)
        and positive.size - cumulative[stop] >= minimum_events
    ]
    if not gaps:
        return None
    _, start, stop = max(gaps)
    return float(10 ** ((edges[start] + edges[stop]) / 2))


def find_fluorescence_valley(
    *, values: np.ndarray, baseline_position: float, marker_position: float,
) -> float | None:
    """Find a resolved histogram valley between baseline and marker intensities."""
    if not 0 < baseline_position < marker_position:
        return None

    positive = values[np.isfinite(values) & (values > 0)]
    if positive.size < 2:
        return None

    counts, edges = np.histogram(
        np.log10(positive), bins=min(256, max(64, int(np.sqrt(positive.size)))),
    )
    centers = (edges[:-1] + edges[1:]) / 2
    smoothed = smooth_counts(counts=counts.astype(float), window_size=7)
    left, right = np.searchsorted(centers, np.log10([baseline_position, marker_position]))
    if right >= centers.size or right - left < 3:
        return None

    valley = left + 1 + int(np.argmin(smoothed[left + 1:right]))
    # A broad shoulder between overlapping populations is insufficient.
    band_height = min(smoothed[left], smoothed[right])
    if band_height <= 0 or smoothed[valley] > 0.1 * band_height:
        return None

    return float(10 ** centers[valley])


def resolve_stable_fluorescence_valley(
    *, values: np.ndarray, baseline_position: float, marker_position: float, minimum_events: int,
) -> tuple[float, float] | None:
    """Return the common low-density interval in fluorescence channel units."""
    if not 0 < baseline_position < marker_position:
        return None
    positive = values[np.isfinite(values) & (values > 0)]
    if positive.size < 4 * minimum_events:
        return None

    log_values = np.log10(positive)
    anchors = np.log10([baseline_position, marker_position])
    histogram_range = (float(log_values.min()), float(log_values.max()))
    bins = min(256, max(64, int(np.sqrt(log_values.size))))
    shuffled = np.random.default_rng(0).permutation(log_values)
    sample_sets = [(log_values, bins * 3 // 4), (log_values, bins), (log_values, bins * 5 // 4)]
    sample_sets.extend((sample, bins) for sample in np.array_split(shuffled, 2))
    common_lower, common_upper = anchors
    for sample, bin_count in sample_sets:
        counts, edges = np.histogram(sample, bins=bin_count, range=histogram_range)
        centers = (edges[:-1] + edges[1:]) / 2
        smoothed = smooth_counts(counts=counts.astype(float), window_size=7)
        left, right = np.searchsorted(centers, anchors).clip(0, centers.size - 1)
        if right - left < 3:
            return None
        threshold = 0.1 * min(smoothed[left], smoothed[right])
        valley = left + 1 + int(np.argmin(smoothed[left + 1:right]))
        if threshold <= 0 or smoothed[valley] > threshold:
            return None
        above = np.flatnonzero(smoothed[left:right + 1] > threshold) + left
        lower = int(above[above < valley][-1]) + 1
        upper = int(above[above > valley][0])
        common_lower = max(common_lower, edges[lower])
        common_upper = min(common_upper, edges[upper])

    if common_upper <= common_lower:
        return None
    lower, upper = (float(10 ** bound) for bound in (common_lower, common_upper))
    if np.count_nonzero(positive < lower) < minimum_events or np.count_nonzero(positive > upper) < minimum_events:
        return None
    return lower, upper


def build_peak_analysis_diagnostic_text(
    *,
    analysis: dict[str, Any] | None,
    label: str,
) -> str:
    """
    Build a short user-facing diagnostic summary for one peak analysis pass.
    """
    if not isinstance(analysis, dict):
        return ""

    all_peaks = analysis.get("all_peaks")
    validated_peaks = analysis.get("validated_peaks")

    if not isinstance(all_peaks, list):
        all_peaks = []

    if not isinstance(validated_peaks, list):
        validated_peaks = []

    rejected_peak_count = max(0, len(all_peaks) - len(validated_peaks))
    resolved_label = str(label).strip() or "signal"
    rejected_peak_details = build_rejected_peak_diagnostic_details(
        all_peaks=all_peaks,
    )

    diagnostic_text = (
        f"{resolved_label.title()} analysis: "
        f"{len(all_peaks)} candidate peak(s), "
        f"{len(validated_peaks)} validated, "
        f"{rejected_peak_count} rejected."
    )

    if rejected_peak_details:
        diagnostic_text = f"{diagnostic_text} Rejected: {rejected_peak_details}"

    return diagnostic_text


def build_rejected_peak_diagnostic_details(
    *,
    all_peaks: list[dict[str, Any]],
    maximum_peaks: int = 3,
) -> str:
    """
    Summarize why candidate peaks were rejected.
    """
    rejected_segments: list[str] = []

    for peak in all_peaks:
        if bool(peak.get("validated")):
            continue

        rejection_reasons = peak.get("rejection_reasons")

        if not isinstance(rejection_reasons, list) or not rejection_reasons:
            rejection_reasons = ["validation failed"]

        mean_value = float(peak.get("mean", 0.0))
        reason_text = ", ".join(
            str(reason) for reason in rejection_reasons if str(reason).strip()
        )

        rejected_segments.append(f"peak at {mean_value:.3g} ({reason_text})")

        if len(rejected_segments) >= int(maximum_peaks):
            break

    return "; ".join(rejected_segments)


def build_peak_rejection_reasons(
    *,
    fit_count: int,
    minimum_events_per_peak: int,
    fit_r2: float,
    fit_r2_threshold: float,
    fit_cv: float,
    fit_cv_threshold: float,
    fit_mean: float,
    saturation_intensity: float,
) -> list[str]:
    """
    Return user-facing validation failures for one fitted peak.
    """
    rejection_reasons: list[str] = []

    if fit_count < int(minimum_events_per_peak):
        rejection_reasons.append(f"count {fit_count} < {int(minimum_events_per_peak)}")

    if fit_r2 < float(fit_r2_threshold):
        rejection_reasons.append(f"R2 {fit_r2:.2f} < {float(fit_r2_threshold):.2f}")

    if fit_cv > float(fit_cv_threshold):
        rejection_reasons.append(f"CV {fit_cv:.2f} > {float(fit_cv_threshold):.2f}")

    if fit_mean >= float(saturation_intensity):
        rejection_reasons.append(
            f"mean {fit_mean:.3g} >= saturation cutoff {float(saturation_intensity):.3g}"
        )

    return rejection_reasons


def find_fit_validate_peaks_1d(
    *,
    values: np.ndarray,
    peak_count: int,
    minimum_peak_fraction: float,
    minimum_prominence_fraction: float = 0.03,
    minimum_events_per_peak: int,
    fit_r2_threshold: float,
    fit_cv_threshold: float,
    saturation_intensity: float,
) -> dict[str, Any]:
    """
    Find, fit, and validate 1D peaks.

    Workflow:
    - Build a log-binned histogram and detect candidate peaks.
    - Build a region of interest around each candidate.
    - Build a linearly binned ROI histogram.
    - Fit a Gaussian using weighted moments and evaluate quality.
    - Validate using R2, CV, saturation, and minimum event count.
    """
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values) & (values > 0.0)]

    if values.size == 0:
        return {
            "all_peaks": [],
            "validated_peaks": [],
        }

    log_values = np.log10(values)

    histogram_bin_count = min(
        256,
        max(64, int(np.sqrt(log_values.size))),
    )

    counts, bin_edges = np.histogram(log_values, bins=histogram_bin_count)

    if counts.size == 0:
        return {
            "all_peaks": [],
            "validated_peaks": [],
        }

    smoothed_counts = smooth_counts(
        counts=np.asarray(counts, dtype=float), window_size=7
    )
    candidate_peak_indices = find_local_maxima_indices(values=smoothed_counts)

    if not candidate_peak_indices:
        candidate_peak_indices = [
            int(index) for index in np.argsort(smoothed_counts)[-int(peak_count) :]
        ]

    maximum_count = float(np.max(smoothed_counts))

    candidate_peak_indices = [
        int(index)
        for index in candidate_peak_indices
        if smoothed_counts[int(index)] >= maximum_count * float(minimum_peak_fraction)
    ]

    candidate_peak_indices = filter_candidate_peak_indices_by_prominence(
        counts=smoothed_counts,
        candidate_peak_indices=candidate_peak_indices,
        minimum_prominence=maximum_count * float(minimum_prominence_fraction),
    )

    selected_peak_indices = select_well_separated_peak_indices(
        candidate_peak_indices=candidate_peak_indices,
        weights=smoothed_counts,
        peak_count=peak_count,
        minimum_index_distance=6,
    )

    all_peaks: list[dict[str, float]] = []

    for peak_index in selected_peak_indices:
        if peak_index < 0 or peak_index >= len(bin_edges) - 1:
            continue

        log_peak_center = 0.5 * (bin_edges[peak_index] + bin_edges[peak_index + 1])
        log_peak_half_width = estimate_log_peak_half_width(
            smoothed_counts=smoothed_counts,
            peak_index=peak_index,
            bin_edges=bin_edges,
            minimum_half_width=0.05,
        )

        log_roi_low = log_peak_center - 2.0 * log_peak_half_width
        log_roi_high = log_peak_center + 2.0 * log_peak_half_width

        roi_mask = (log_values >= log_roi_low) & (log_values <= log_roi_high)
        roi_values = values[roi_mask]

        gaussian_fit = fit_gaussian_from_values(
            values=roi_values,
            minimum_events=max(5, minimum_events_per_peak // 2),
            use_log_space=True,
        )

        if gaussian_fit is None:
            continue

        fit_mean = float(gaussian_fit["mean"])
        fit_std = float(gaussian_fit["std"])
        fit_cv = float(gaussian_fit["cv"])
        fit_r2 = float(gaussian_fit["r2"])
        fit_count = int(gaussian_fit["count"])
        rejection_reasons = build_peak_rejection_reasons(
            fit_count=fit_count,
            minimum_events_per_peak=minimum_events_per_peak,
            fit_r2=fit_r2,
            fit_r2_threshold=fit_r2_threshold,
            fit_cv=fit_cv,
            fit_cv_threshold=fit_cv_threshold,
            fit_mean=fit_mean,
            saturation_intensity=saturation_intensity,
        )

        is_valid = len(rejection_reasons) == 0

        all_peaks.append(
            {
                "mean": fit_mean,
                "std": fit_std,
                "cv": fit_cv,
                "r2": fit_r2,
                "count": fit_count,
                "validated": bool(is_valid),
                "rejection_reasons": rejection_reasons,
            }
        )

        if is_valid and fit_count > 1:
            # The fitted center is the count-weighted mean of log10 bin centers.
            # Undo the display CV transform and correct the population variance.
            log_scale = np.arcsinh(fit_cv)
            width = stdtrit(fit_count - 1, 0.975) * log_scale / np.sqrt(fit_count - 1)
            if np.isfinite(width) and 0 < width < 700 - abs(np.log(fit_mean)):
                all_peaks[-1]["position_ci95"] = [
                    float(fit_mean * np.exp(-width)), float(fit_mean * np.exp(width)),
                ]

    all_peaks_sorted = sorted(all_peaks, key=lambda peak: float(peak["mean"]))

    validated_peaks = [peak for peak in all_peaks_sorted if bool(peak["validated"])]

    return {
        "all_peaks": all_peaks_sorted,
        "validated_peaks": validated_peaks,
    }


def estimate_log_peak_half_width(
    *,
    smoothed_counts: np.ndarray,
    peak_index: int,
    bin_edges: np.ndarray,
    minimum_half_width: float,
) -> float:
    """
    Estimate half-width for one log-domain histogram peak.
    """
    peak_height = float(smoothed_counts[peak_index])

    if peak_height <= 0.0:
        return float(minimum_half_width)

    half_height = 0.5 * peak_height

    left_index = int(peak_index)
    while left_index > 0 and smoothed_counts[left_index] > half_height:
        left_index -= 1

    right_index = int(peak_index)
    max_right_index = int(smoothed_counts.size - 1)
    while right_index < max_right_index and smoothed_counts[right_index] > half_height:
        right_index += 1

    left_edge = float(bin_edges[max(0, left_index)])
    right_edge = float(bin_edges[min(len(bin_edges) - 1, right_index + 1)])

    half_width = 0.5 * max(right_edge - left_edge, 0.0)

    return float(max(half_width, float(minimum_half_width)))


def fit_gaussian_from_values(
    *,
    values: np.ndarray,
    minimum_events: int,
    use_log_space: bool = False,
) -> dict[str, float] | None:
    """
    Fit a Gaussian to ROI values using histogram moments.

    When ``use_log_space`` is True the fit is performed on log10(values) and
    the mean and std are converted back to linear space afterwards.  This gives
    accurate R² values for log-normal scattering data where a linear-bin fit
    would always appear skewed.
    """
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]

    if values.size < int(minimum_events):
        return None

    if use_log_space:
        values = values[values > 0.0]
        if values.size < int(minimum_events):
            return None
        fit_values = np.log10(values)
    else:
        fit_values = values

    value_min = float(np.min(fit_values))
    value_max = float(np.max(fit_values))

    if (
        not np.isfinite(value_min)
        or not np.isfinite(value_max)
        or value_max <= value_min
    ):
        return None

    bin_count = int(min(128, max(20, int(np.sqrt(fit_values.size)))))
    counts, edges = np.histogram(fit_values, bins=bin_count)

    if counts.size < 3 or float(np.sum(counts)) <= 0.0:
        return None

    centers = 0.5 * (edges[:-1] + edges[1:])
    y_values = np.asarray(counts, dtype=float)

    weight_sum = float(np.sum(y_values))
    if weight_sum <= 0.0:
        return None

    mean_fit = float(np.sum(centers * y_values) / weight_sum)

    variance = float(np.sum(((centers - mean_fit) ** 2) * y_values) / weight_sum)
    std_fit = float(np.sqrt(max(variance, 0.0)))

    if not np.isfinite(std_fit) or std_fit <= 0.0:
        return None

    basis = np.exp(-0.5 * ((centers - mean_fit) / std_fit) ** 2)
    basis_energy = float(np.sum(basis * basis))

    if basis_energy <= 0.0:
        return None

    amplitude = float(np.sum(y_values * basis) / basis_energy)
    modeled = amplitude * basis

    residual = y_values - modeled
    sse = float(np.sum(residual * residual))
    y_mean = float(np.mean(y_values))
    sst = float(np.sum((y_values - y_mean) ** 2))

    if sst <= 0.0:
        r2_value = 1.0 if sse <= 0.0 else 0.0
    else:
        r2_value = 1.0 - sse / sst

    if use_log_space:
        # Convert log10-space mean and std back to linear space.
        # mean_linear = 10^mean_log10
        # std_linear = mean_linear * sinh(std_log10 * ln(10))  (exact for log-normal)
        mean_value = float(10.0**mean_fit)
        std_value = float(mean_value * np.sinh(std_fit * np.log(10.0)))
    else:
        mean_value = mean_fit
        std_value = std_fit

    cv_value = float("inf")
    if mean_value != 0.0:
        cv_value = float(abs(std_value / mean_value))

    return {
        "mean": float(mean_value),
        "std": float(std_value),
        "cv": float(cv_value),
        "r2": float(r2_value),
        "count": int(fit_values.size),
    }


def resolve_baseline_peak(
    *,
    peaks: list[dict[str, float]],
) -> dict[str, float]:
    """
    Resolve baseline fluorescence peak.

    The baseline noise peak is expected to have the highest event count.
    """
    if not peaks:
        raise ValueError("Expected at least one fluorescence peak.")

    return max(
        peaks,
        key=lambda peak: (
            float(peak.get("count", 0.0)),
            -float(peak.get("mean", 0.0)),
        ),
    )


def classify_marker_peaks(
    *,
    marker_peaks: list[dict[str, float]],
) -> list[dict[str, float]]:
    """
    Classify marker peaks as dim or bright.

    The lowest (or only) fluorescent marker is always the 140 nm dim marker,
    because the 380 nm bright marker is the more intense population and can
    saturate the fluorescence detector, so it can never be the faintest peak.
    """
    marker_peaks_sorted = sorted(
        marker_peaks,
        key=lambda peak: float(peak.get("mean", 0.0)),
    )

    classified: list[dict[str, float]] = []

    for marker_index, marker_peak in enumerate(marker_peaks_sorted):
        classified_peak = dict(marker_peak)

        if marker_index == 0:
            classified_peak["marker_role"] = "Dim marker"
        else:
            classified_peak["marker_role"] = "Bright marker"

        classified.append(classified_peak)

    return classified


def build_sigma_gate_mask(
    *,
    values: np.ndarray,
    mean_value: float,
    std_value: float,
    sigma_multiplier: float,
) -> np.ndarray:
    """
    Build a symmetric sigma gate mask.
    """
    values = np.asarray(values, dtype=float)

    safe_std = max(float(std_value), max(abs(mean_value) * 0.01, 1e-6))
    half_width = float(sigma_multiplier) * safe_std

    lower_bound = float(mean_value) - half_width
    upper_bound = float(mean_value) + half_width

    return np.isfinite(values) & (values >= lower_bound) & (values <= upper_bound)


def select_primary_validated_peak(
    *,
    values: np.ndarray,
    peak_count: int,
    minimum_peak_fraction: float,
    minimum_events_per_peak: int,
    fit_r2_threshold: float,
    fit_cv_threshold: float,
    fit_function: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, float] | None:
    """
    Return the strongest validated peak from one 1D dataset.
    """
    resolve_fit_function = fit_function or find_fit_validate_peaks_1d
    analysis = resolve_fit_function(
        values=values,
        peak_count=peak_count,
        minimum_peak_fraction=minimum_peak_fraction,
        minimum_events_per_peak=minimum_events_per_peak,
        fit_r2_threshold=fit_r2_threshold,
        fit_cv_threshold=fit_cv_threshold,
        saturation_intensity=float("inf"),
    )

    validated = analysis["validated_peaks"]

    if not validated:
        return None

    return max(
        validated,
        key=lambda peak: float(peak.get("count", 0.0)),
    )


def build_peak_display_points(
    *,
    scattering_values: np.ndarray,
    fluorescence_values: np.ndarray,
    scatter_peak_positions: list[float],
    default_y: float,
    kind: str,
) -> list[dict[str, float]]:
    """
    Build 2D display points from scatter peak positions.
    """
    scattering_values = np.asarray(scattering_values, dtype=float)
    fluorescence_values = np.asarray(fluorescence_values, dtype=float)

    valid_mask = (
        np.isfinite(scattering_values)
        & np.isfinite(fluorescence_values)
        & (scattering_values > 0.0)
    )

    scattering_values = scattering_values[valid_mask]
    fluorescence_values = fluorescence_values[valid_mask]

    if scattering_values.size == 0:
        return [
            {
                "x": float(x_position),
                "y": float(default_y),
                "kind": str(kind),
            }
            for x_position in scatter_peak_positions
        ]

    log_scattering_values = np.log10(scattering_values)

    points: list[dict[str, float]] = []

    for scatter_peak_position in scatter_peak_positions:
        if scatter_peak_position <= 0.0:
            continue

        target_log = float(np.log10(scatter_peak_position))

        local_mask = np.abs(log_scattering_values - target_log) <= 0.05

        if np.count_nonzero(local_mask) >= 5:
            y_value = float(np.median(fluorescence_values[local_mask]))
        else:
            y_value = float(default_y)

        points.append(
            {
                "x": float(scatter_peak_position),
                "y": float(y_value),
                "kind": str(kind),
            }
        )

    return points


def select_well_separated_peak_indices(
    *,
    candidate_peak_indices: list[int],
    weights: np.ndarray,
    peak_count: int,
    minimum_index_distance: int,
) -> list[int]:
    """
    Select strongest peaks while enforcing a minimum histogram-bin distance.
    """
    ordered_candidate_peak_indices = sorted(
        candidate_peak_indices,
        key=lambda index: float(weights[index]),
        reverse=True,
    )

    selected_peak_indices: list[int] = []

    for candidate_peak_index in ordered_candidate_peak_indices:
        if any(
            abs(candidate_peak_index - selected_peak_index)
            < int(minimum_index_distance)
            for selected_peak_index in selected_peak_indices
        ):
            continue

        selected_peak_indices.append(int(candidate_peak_index))

        if len(selected_peak_indices) >= int(peak_count):
            break

    return sorted(selected_peak_indices)


def smooth_counts(
    *,
    counts: np.ndarray,
    window_size: int,
) -> np.ndarray:
    """
    Smooth histogram counts with a moving-average kernel.
    """
    counts = np.asarray(counts, dtype=float)

    if counts.size < 3:
        return counts

    resolved_window_size = max(3, int(window_size))

    if resolved_window_size % 2 == 0:
        resolved_window_size += 1

    if counts.size < resolved_window_size:
        resolved_window_size = counts.size

        if resolved_window_size % 2 == 0:
            resolved_window_size -= 1

    if resolved_window_size < 3:
        return counts

    kernel = np.ones(resolved_window_size, dtype=float) / float(resolved_window_size)

    return np.convolve(counts, kernel, mode="same")


def find_local_maxima_indices(
    *,
    values: np.ndarray,
) -> list[int]:
    """
    Find local maxima indices for 1D data.
    """
    values = np.asarray(values, dtype=float)

    maxima_indices: list[int] = []

    for index in range(1, values.size - 1):
        if values[index] >= values[index - 1] and values[index] >= values[index + 1]:
            maxima_indices.append(index)

    return maxima_indices


def filter_candidate_peak_indices_by_prominence(
    *,
    counts: np.ndarray,
    candidate_peak_indices: list[int],
    minimum_prominence: float,
) -> list[int]:
    """
    Keep only candidate peaks that rise meaningfully above nearby valleys.
    """
    counts = np.asarray(counts, dtype=float)

    if counts.size < 3 or not candidate_peak_indices:
        return []

    prominences = estimate_peak_prominences(
        counts=counts,
        candidate_peak_indices=candidate_peak_indices,
    )

    filtered_indices: list[int] = []

    for index, prominence in zip(candidate_peak_indices, prominences):
        if float(prominence) >= float(minimum_prominence):
            filtered_indices.append(int(index))

    return filtered_indices


def estimate_peak_prominences(
    *,
    counts: np.ndarray,
    candidate_peak_indices: list[int],
) -> np.ndarray:
    """
    Estimate local peak prominence above the larger neighboring valley floor.
    """
    counts = np.asarray(counts, dtype=float)
    prominences: list[float] = []

    for candidate_peak_index in candidate_peak_indices:
        left_minimum = find_left_valley_minimum(
            counts=counts,
            peak_index=int(candidate_peak_index),
        )
        right_minimum = find_right_valley_minimum(
            counts=counts,
            peak_index=int(candidate_peak_index),
        )

        valley_minima = [
            float(value)
            for value in (left_minimum, right_minimum)
            if value is not None and np.isfinite(value)
        ]

        baseline = max(valley_minima) if valley_minima else 0.0
        prominence = float(counts[int(candidate_peak_index)] - baseline)
        prominences.append(max(0.0, prominence))

    return np.asarray(prominences, dtype=float)


def find_left_valley_minimum(
    *,
    counts: np.ndarray,
    peak_index: int,
) -> float | None:
    """
    Find the left-side valley minimum for one histogram peak.
    """
    peak_height = float(counts[peak_index])
    left_index = int(peak_index)

    while left_index > 0 and counts[left_index] <= peak_height:
        left_index -= 1
        if counts[left_index] > peak_height:
            break

    left_slice = counts[left_index : peak_index + 1]

    if left_slice.size == 0:
        return None

    return float(np.min(left_slice))


def find_right_valley_minimum(
    *,
    counts: np.ndarray,
    peak_index: int,
) -> float | None:
    """
    Find the right-side valley minimum for one histogram peak.
    """
    peak_height = float(counts[peak_index])

    if peak_index >= counts.size - 1:
        return None

    right_index = int(peak_index)

    while right_index < counts.size - 1 and counts[right_index] <= peak_height:
        right_index += 1
        if counts[right_index] > peak_height:
            break

    right_slice = counts[peak_index : right_index + 1]

    if right_slice.size == 0:
        return None

    return float(np.min(right_slice))
