"""Joint log-intensity mixture fitting for experimental Rosetta scatter detection."""

import numpy as np
from collections.abc import Callable
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment
from scipy.signal import find_peaks, peak_widths
from scipy.special import ndtri
from sklearn.mixture import GaussianMixture
from typing import Any


def _center_half_widths(*, model: GaussianMixture, sample: np.ndarray) -> np.ndarray:
    """Estimate conditional 95% Wald half widths for fitted log10 centers.

    Parameters
    ----------
    model : GaussianMixture
        Selected univariate model with k components, including background.
    sample : ndarray, shape (n, 1)
        Independent log10 signals actually used to fit this model.

    Returns
    -------
    ndarray, shape (k,)
        Approximate half widths in decades. NaN denotes unresolved information.
        Conditional on the gate and component model, excluding acquisition drift.
    """
    responsibilities = model.predict_proba(sample)
    scales = np.sqrt(model.covariances_[:, 0, 0])
    residuals = (sample - model.means_[:, 0]) / scales
    # Outer products of per-event likelihood scores estimate joint information.
    # Include nuisance widths and all but one weight logit to account for overlap.
    scores = np.column_stack((
        responsibilities * residuals,
        responsibilities * (residuals**2 - 1),
        (responsibilities - model.weights_)[:, :-1],
    ))
    information = scores.T @ scores
    unavailable = np.full(scales.shape, np.nan)
    if not np.isfinite(information).all():
        return unavailable
    try:
        if np.linalg.cond(information) >= 1 / np.sqrt(np.finfo(float).eps):
            return unavailable
        variances = np.diag(np.linalg.inv(information))[:scales.size]
    except np.linalg.LinAlgError:
        return unavailable
    # The center scores use units of one component standard deviation.
    return ndtri(0.975) * scales * np.sqrt(variances)


def find_mixture_scatter_peaks(
    *,
    values: np.ndarray,
    peak_count: int,
    minimum_peak_fraction: float,
    minimum_events_per_peak: int,
    fit_r2_threshold: float,
    fit_cv_threshold: float,
    saturation_intensity: float,
    prominence_fraction: float = 0.01,
    center_bounds: tuple[float, float] | None = None,
    observed_log_bounds: tuple[float, float] | None = None,
) -> dict[str, Any]:
    """Detect supported modes and fit their overlapping distributions together.

    Parameters
    ----------
    values : ndarray, shape (n,)
        Scatter intensities in arbitrary units. Only finite positive events enter
        the fit. At most 10,000 events are sampled deterministically for fitting.
    peak_count : int
        Maximum candidate peak count; a further nuisance component may model background.
    minimum_peak_fraction : float
        Compatibility argument used by the existing Rosetta fitter.
    minimum_events_per_peak : int
        Minimum effective membership in the full input population.
    fit_r2_threshold : float
        Compatibility argument; histogram R² does not determine acceptance.
    fit_cv_threshold : float
        Maximum linear-space width relative to the geometric center, using the
        existing Rosetta ``sinh(sigma * ln(10))`` width convention.
    saturation_intensity : float
        Reject centers at or above this intensity, in arbitrary units.

    prominence_fraction : float, optional
        Minimum prominence relative to the tallest smoothed bin. A separate
        local counting-noise check prevents weak histogram ripples from passing.
    center_bounds : tuple of float or None, optional
        Open scatter intensity interval for seed peaks. The histogram and fit
        may include events outside that interval to account for nearby tails.
    observed_log_bounds : tuple of float or None, optional
        Full baseline-gated log10 intensity range before cutting regional
        windows. Used to explain which boundary truncated a fit.

    Returns
    -------
    dict[str, Any]
        Existing peak-analysis contract, plus BIC and stability diagnostics.
        Accepted components require a prominent observed mode, separation of
        1.5 pooled standard deviations between supported peaks, and center drift below 0.35 fitted
        standard deviations in three bootstrap fits. These are experimental
        criteria requiring validation on representative measured datasets.
    """
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values) & (values > 0)]
    empty = {"all_peaks": [], "validated_peaks": []}
    if values.size < minimum_events_per_peak:
        return empty
    log_values = np.log10(values)
    if np.ptp(log_values) < 1e-6:
        return empty
    counts, edges = np.histogram(log_values, bins=min(256, max(64, int(np.sqrt(values.size)))))
    centers = (edges[:-1] + edges[1:]) / 2
    smoothed = gaussian_filter1d(counts.astype(float), sigma=1.5)
    # Pad the histogram so modes at the fitted range's edge are considered.
    # The component validation below handles truncation.
    padded = np.pad(smoothed, 1)
    candidates, properties = find_peaks(
        padded, prominence=float(smoothed.max()) * prominence_fraction, distance=4,
    )
    widths = peak_widths(padded, candidates)[0] * (edges[1] - edges[0])
    candidates = candidates - 1
    # Propagate Poisson count variance through the same smoothing kernel.
    kernel = gaussian_filter1d(np.eye(1, 13, 6)[0], sigma=1.5)
    count_variance = np.convolve(counts.astype(float), kernel**2, mode="same")
    prominence_noise = np.sqrt(2 * np.maximum(count_variance[candidates], 1.0))
    significant = properties["prominences"] >= 2.5 * prominence_noise
    candidates, widths = candidates[significant], widths[significant]
    prominences = properties["prominences"][significant]
    if not candidates.size:
        return empty
    observed_modes = np.sort(candidates)
    if center_bounds is not None:
        lower, upper = center_bounds
        seed_positions = 10 ** centers[candidates]
        inside = (seed_positions > lower) & (seed_positions < upper)
        candidates, widths, prominences = candidates[inside], widths[inside], prominences[inside]
        if not candidates.size:
            return empty
    strongest = np.argsort(prominences)[::-1][:max(1, int(peak_count))]
    candidates, widths = candidates[strongest], widths[strongest]
    generator = np.random.default_rng(1729)
    sample = generator.choice(log_values, size=min(log_values.size, 10_000), replace=False)[:, None]
    models = []
    for component_count in range(1, len(candidates) + 1):
        for include_background in (False, True):
            initial_means = centers[candidates[:component_count]]
            initial_deviations = np.maximum(widths[:component_count] / 2.355, 0.02)
            initial_weights = smoothed[candidates[:component_count]] * initial_deviations
            initial_weights = initial_weights / initial_weights.sum()
            if include_background:
                initial_means = np.r_[initial_means, sample.mean()]
                initial_deviations = np.r_[initial_deviations, sample.std()]
                initial_weights = np.r_[initial_weights * 0.9, 0.1]
            model = GaussianMixture(
                n_components=len(initial_means), means_init=initial_means[:, None],
                weights_init=initial_weights,
                precisions_init=(1 / initial_deviations**2)[:, None, None],
                random_state=1729, n_init=1, max_iter=500, tol=1e-4, reg_covar=1e-5,
            ).fit(sample)
            if model.converged_:
                models.append(model)
    if not models:
        return empty
    model = min(models, key=lambda fitted: fitted.bic(sample))
    means = model.means_[:, 0]
    deviations = np.sqrt(model.covariances_[:, 0, 0])
    half_widths = _center_half_widths(model=model, sample=sample)
    drift = np.zeros(means.size)
    bootstrap_means = np.empty((means.size, 3))
    for repeat in range(3):
        resample = sample[generator.integers(0, sample.shape[0], sample.shape[0])]
        replicate = GaussianMixture(
            n_components=means.size, means_init=model.means_,
            weights_init=model.weights_, precisions_init=model.precisions_,
            random_state=repeat, n_init=1, max_iter=500, tol=1e-4, reg_covar=1e-5,
        ).fit(resample)
        # Preserve population identity across bootstrap fits using both center
        # and width. Sorting centers alone can pair a narrow peak with a broad
        # background component when they cross.
        replicate_deviations = np.sqrt(replicate.covariances_[:, 0, 0])
        center_distance = np.abs(means[:, None] - replicate.means_[:, 0]) / deviations[:, None]
        width_distance = np.abs(np.log(replicate_deviations[None, :] / deviations[:, None]))
        original_indices, replicate_indices = linear_sum_assignment(center_distance + width_distance)
        bootstrap_means[original_indices, repeat] = replicate.means_[replicate_indices, 0]
        distances = center_distance[original_indices, replicate_indices]
        drift[original_indices] = np.maximum(
            drift[original_indices], distances if replicate.converged_ else np.inf,
        )
    # Background and unsupported components must not veto the separation of
    # two observed peaks. They remain in the fit to absorb tails and noise.
    mode_distances = np.abs(means[:, None] - centers[candidates][None, :])
    mode_indices = np.argmin(mode_distances, axis=1)
    mode_tolerances = np.maximum(widths[mode_indices] / 2, edges[1] - edges[0])
    component_cvs = np.sinh(deviations * np.log(10))
    # A broad component can fit two populations with its center in their valley.
    # Require evidence above counting noise before treating that center as a blend.
    valley_centers = centers_in_observed_valleys(
        fitted_centers=means, histogram_centers=centers,
        smoothed_counts=smoothed, count_variance=count_variance,
        observed_modes=observed_modes,
    )
    supported = (mode_distances[np.arange(means.size), mode_indices] <= mode_tolerances) & (
        component_cvs <= fit_cv_threshold
    ) & ~valley_centers
    # A mixture may use several components to describe one non-Gaussian mode.
    # Only the component contributing the highest modal density represents that
    # observed peak; its tail components cannot veto peak separation.
    representatives = np.zeros(means.size, dtype=bool)
    for observed_mode in range(len(candidates)):
        matched = np.flatnonzero(supported & (mode_indices == observed_mode))
        if matched.size:
            representative = matched[np.argmax(model.weights_[matched] / deviations[matched])]
            representatives[representative] = True
    all_peaks = []
    for index, (center, deviation) in enumerate(zip(means, deviations, strict=True)):
        effective_count = int(round(model.weights_[index] * values.size))
        position = float(10**center)
        cv = float(np.sinh(deviation * np.log(10)))
        mode_index = int(np.argmin(np.abs(centers[candidates] - center)))
        mode_distance = abs(centers[candidates[mode_index]] - center)
        reasons = []
        if valley_centers[index]:
            reasons.append("Fitted center lies in a resolved valley between observed populations")
        if mode_distance > max(widths[mode_index] / 2, edges[1] - edges[0]):
            reasons.append("No prominent observed mode near component center")
        if supported[index] and not representatives[index]:
            reasons.append("Additional component describing tails of the same observed mode")
        if effective_count < minimum_events_per_peak:
            reasons.append(f"Only {effective_count} effective events")
        if drift[index] > 0.35:
            reasons.append(f"Unstable center: bootstrap drift {drift[index]:.2f} sigma")
        if means.size > 1:
            separation = np.abs(means - center) / np.sqrt((deviations**2 + deviation**2) / 2)
            separation[~representatives] = np.inf
            separation[index] = np.inf
            if separation.min() < 1.5:
                reasons.append("Overlapping components are not sufficiently separated")
        if cv > fit_cv_threshold:
            reasons.append(f"CV {cv:.2f} > {fit_cv_threshold:.2f}")
        if position >= saturation_intensity:
            reasons.append("Center reaches saturation")
        truncated_at_lower_edge = center - 2 * deviation < edges[0]
        truncated_at_upper_edge = center + 2 * deviation > edges[-1]
        regional_edge = False
        if truncated_at_lower_edge or truncated_at_upper_edge:
            regional_edge = observed_log_bounds is not None and (
                (truncated_at_lower_edge and edges[0] > observed_log_bounds[0])
                or (truncated_at_upper_edge and edges[-1] < observed_log_bounds[1])
            )
            reasons.append(
                "Population may be truncated by the marker-bounded fit window"
                if regional_edge else "Population may be truncated by the observed scatter range"
            )
        all_peaks.append({
            "mean": position, "std": position * cv, "cv": cv,
            "r2": None, "count": effective_count, "validated": not reasons,
            "rejection_reasons": reasons, "bootstrap_drift_sigma": float(drift[index]),
            "window_truncation_only": regional_edge and len(reasons) == 1,
            "lower_range_truncation_only": truncated_at_lower_edge and not truncated_at_upper_edge
            and not regional_edge and len(reasons) == 1,
            "bootstrap_positions": (10 ** bootstrap_means[index]).tolist(),
        })
        # Selection diagnostics can recover truncated peaks but cannot restore
        # the missing tail needed for a reliable center interval.
        width = half_widths[index]
        if not reasons and np.isfinite(width) and 0 < width < 300 - abs(center):
            all_peaks[-1]["position_ci95"] = [float(10 ** (center - width)), float(10 ** (center + width))]
    all_peaks.sort(key=lambda peak: peak["mean"])
    return {
        "all_peaks": all_peaks,
        "validated_peaks": [peak for peak in all_peaks if peak["validated"]],
        "method": "log_gaussian_mixture", "bic": float(model.bic(sample)),
        "fit_sample_count": int(sample.size),
    }


def _verify_window_peak(
    *, peak: dict[str, Any], values: np.ndarray, start: float, stop: float,
    neighbors: list[dict[str, Any]], minimum_events: int,
) -> dict[str, Any] | None:
    """Check a cropped log-scatter mode against the full baseline gate.

    Parameters
    ----------
    peak : dict
        Regional mixture component rejected only for artificial truncation.
    values : ndarray
        Positive finite scatter signals in a.u., in acquisition order.
    start, stop : float
        Exclusive marker bounds in a.u.
    neighbors : list of dict
        Already accepted components from all regions.
    minimum_events : int
        Required event support in the central band.

    Returns
    -------
    dict or None
        Supporting mode and split measurements, or None for weak, ambiguous,
        unstable or acquisition-limited evidence. Bandwidths are relative to
        the regional fitted log width. This is a repeatability check, not a
        probability of correct bead identity.
    """
    width = np.arcsinh(peak["cv"])
    if not np.isfinite(width) or width <= 0 or values.size < minimum_events:
        return None
    offsets = np.log(values / peak["mean"]) / width
    # Retain tails across the artificial gate, but never extend the data.
    if offsets.min() > -2.5 or offsets.max() < 2.5:
        return None
    positions = []
    kernel = gaussian_filter1d(np.eye(1, 17, 8)[0], sigma=2)
    for index, sample in enumerate((offsets, *np.array_split(offsets, 2))):
        counts, edges = np.histogram(sample, range=(-4.05, 4.05), bins=81)
        density = gaussian_filter1d(counts.astype(float), sigma=2)
        variance = np.convolve(counts, kernel**2, mode="same")
        # Use the same smoothed Poisson noise estimate as the mixture seeds.
        # Each half has roughly half the counts and lower signal to noise.
        threshold = (2.5 if index == 0 else 1.5) * np.sqrt(2 * np.maximum(variance, 1))
        modes, _ = find_peaks(density, prominence=threshold, width=4)
        centers = (edges[modes] + edges[modes + 1]) / 2
        nearby = centers[np.abs(centers) <= 1]
        if nearby.size != 1 or abs(nearby[0]) > 0.5:
            return None
        offset = nearby[0]
        required = minimum_events if index == 0 else minimum_events / 2
        if np.count_nonzero(np.abs(sample - offset) <= 1) < required:
            return None
        position = float(peak["mean"] * np.exp(offset * width))
        if not start < position < stop:
            return None
        positions.append(position)

    position = peak["mean"]
    if np.ptp(np.log(positions)) > 0.35 * width:
        return None
    for neighbor in neighbors:
        pooled = np.hypot(width, np.arcsinh(neighbor["cv"])) / np.sqrt(2)
        if abs(np.log(position / neighbor["mean"])) < 1.5 * pooled:
            return None
    return {
        "validated": True, "window_truncation_only": False, "rejection_reasons": [],
        "full_gate_mode": positions[0],
        "split_positions": positions[1:],
    }


def fit_marker_regions(
    *,
    values: np.ndarray,
    lower: float,
    upper: float,
    peak_count: int,
    fit: Callable[..., dict[str, Any]],
    fit_options: dict[str, Any],
) -> dict[str, Any]:
    """Fit each scatter interval with overlap so anchor boundaries do not cut nearby tails."""
    # Include about 20% beyond each marker. A fitted center belongs to only
    # one interval, regardless of which events contributed to that fit.
    margin_factor = 10**0.08
    values = np.asarray(values, dtype=float)
    observed = np.isfinite(values) & (values > 0)
    if not np.any(observed):
        return {"all_peaks": [], "validated_peaks": [], "method": "marker_bounded_log_gaussian_mixture"}
    observed_log_bounds = (
        float(np.log10(values.min(where=observed, initial=np.inf))),
        float(np.log10(values.max(where=observed, initial=0))),
    )
    all_peaks = []
    pending = []
    for start, stop, capacity in ((0.0, lower, 3), (lower, upper, 3), (upper, np.inf, 4)):
        regional_events = values[(values > start / margin_factor) & (values < stop * margin_factor)]
        analysis = fit(
            values=regional_events, peak_count=min(peak_count, capacity),
            center_bounds=(start, stop), observed_log_bounds=observed_log_bounds, **fit_options,
        )
        regional = [peak for peak in analysis["all_peaks"] if start < peak["mean"] < stop]
        all_peaks.extend(regional)
        # Only a single missing population in a fixed-size region is eligible.
        # The lower ladder is open-ended at the acquisition floor.
        cropped = [peak for peak in regional if peak.get("window_truncation_only")]
        accepted = sum(peak["validated"] for peak in regional)
        if start > 0 and peak_count >= capacity and accepted == capacity - 1 and len(cropped) == 1:
            pending.append((cropped[0], start, stop))

    for peak, start, stop in pending:
        neighbors = [other for other in all_peaks if other["validated"]]
        if len(neighbors) >= peak_count:
            break
        recovered = _verify_window_peak(
            peak=peak, values=values[observed], start=start, stop=stop,
            neighbors=neighbors, minimum_events=fit_options["minimum_events_per_peak"],
        )
        if recovered is not None:
            # Retain the fitted centroid and its existing stability measurements.
            peak.update(recovered)
    all_peaks.sort(key=lambda peak: peak["mean"])
    return {
        "all_peaks": all_peaks,
        "validated_peaks": [peak for peak in all_peaks if peak["validated"]],
        "method": "marker_bounded_log_gaussian_mixture",
    }


def centers_in_observed_valleys(
    *,
    fitted_centers: np.ndarray,
    histogram_centers: np.ndarray,
    smoothed_counts: np.ndarray,
    count_variance: np.ndarray,
    observed_modes: np.ndarray,
) -> np.ndarray:
    """Identify fitted log-intensity centers in statistically resolved valleys.

    Parameters
    ----------
    fitted_centers : ndarray, shape (k,)
        Component centers in log10 intensity.
    histogram_centers : ndarray, shape (n,)
        Increasing bin centers in log10 intensity.
    smoothed_counts : ndarray, shape (n,)
        Smoothed event counts per bin.
    count_variance : ndarray, shape (n,)
        Poisson variance propagated through the smoothing kernel.
    observed_modes : ndarray, shape (m,)
        Increasing histogram indices of significant observed maxima.

    Returns
    -------
    ndarray of bool, shape (k,)
        True where both bracketing modes exceed the center by 2.5 estimated
        standard deviations. This empirical check requires resolved modes.
        A single unresolved mode cannot establish that two populations exist.
    """
    if observed_modes.size < 2:
        return np.zeros(fitted_centers.size, dtype=bool)
    mode_centers = histogram_centers[observed_modes]
    right_indices = np.searchsorted(mode_centers, fitted_centers)
    bracketed = (right_indices > 0) & (right_indices < observed_modes.size)
    right = observed_modes[np.clip(right_indices, 1, observed_modes.size - 1)]
    left = observed_modes[np.clip(right_indices - 1, 0, observed_modes.size - 2)]
    center_counts = np.interp(fitted_centers, histogram_centers, smoothed_counts)
    center_variance = np.interp(fitted_centers, histogram_centers, count_variance)
    left_noise = np.sqrt(np.maximum(count_variance[left] + center_variance, 1.0))
    right_noise = np.sqrt(np.maximum(count_variance[right] + center_variance, 1.0))
    return bracketed & (
        smoothed_counts[left] - center_counts >= 2.5 * left_noise
    ) & (smoothed_counts[right] - center_counts >= 2.5 * right_noise)
