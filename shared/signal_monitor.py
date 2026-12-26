# =============================================================================
# Monitoring one signal with one detector
# -----------------------------------------------------------------------------
# What this file does:
#   Holds the method of iteration 2, whose steps the website uses as well: fit the
#   outbreak-free level and noise from the baseline weeks, calibrate the chosen
#   detector (fixed threshold, jump rule or CUSUM) to the false-alarm budget, and
#   express the weeks after the baseline in noise units, ready for the detector.
#
# Agenda:
#   1. Imports
#   2. Fitting the outbreak-free baseline
#   3. Simulating outbreak-free weeks for the calibration
#   4. Calibrating one detector and preparing the weeks
#   5. Combining several viruses (website)
#
# How to use:
#   monitor = prepare_monitor(signal_table, make_calibration_series(rng), "CUSUM")
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import numpy for logarithms and standard deviations.
import numpy as np

# Import the settings file with every fixed number.
from shared import config
# Import the shared calibration function.
from shared.calibration import calibrate_threshold
# Import the list of detectors to choose from.
from shared.detectors import SIGNAL_DETECTORS
# Import the function that simulates outbreak-free standardised values.
from shared.simulation import make_standard_normal_series


# -----------------------------------------------------------------------------
# 2. Fitting the outbreak-free baseline
# -----------------------------------------------------------------------------

# Define a function that measures the normal level and the normal week-to-week noise of quiet weeks.
def fit_baseline(quiet_weeks):
    """Take consecutive outbreak-free weeks with log_value; return their mean and the noise standard deviation."""
    # Use their mean as the normal level.
    baseline_mean = quiet_weeks["log_value"].mean()
    # Measure the noise from the week-to-week jumps; divide by the square root of 2 because each jump contains the noise of two weeks.
    noise_sd = np.std(quiet_weeks["log_value"].diff().dropna(), ddof=1) / np.sqrt(2)
    # Return the normal level and the noise.
    return baseline_mean, noise_sd


# -----------------------------------------------------------------------------
# 3. Simulating outbreak-free weeks for the calibration
# -----------------------------------------------------------------------------

# Define a function that simulates the outbreak-free standardised series once, so every calibration uses the same data.
def make_calibration_series(rng):
    """Take a random generator; return the list of outbreak-free standardised series used for calibration."""
    # Start an empty list for the series.
    normal_series_list = []
    # Repeat for the chosen number of calibration series.
    for run in range(config.N_CALIBRATION_SERIES):
        # Add one new series of independent standard normal values.
        normal_series_list.append(make_standard_normal_series(config.CALIBRATION_SERIES_WEEKS, rng))
    # Return the finished list.
    return normal_series_list


# -----------------------------------------------------------------------------
# 4. Calibrating one detector and preparing the weeks
# -----------------------------------------------------------------------------

# Define a function that finds the threshold of one detector.
def calibrate_detector(detector_name, noise_sd, normal_series_list):
    """Take the name of a detector, the noise of the signal and outbreak-free series; return the threshold, the ARL0 it reaches and the settings of the detector."""
    # Express the outbreak severity in noise standard deviations.
    settings = {"shift_sd": np.log10(config.OUTBREAK_SEVERITY) / noise_sd}
    # Require a rise of at least half the severity (on the log scale), because smaller values fit the normal level better than an outbreak of this severity.
    lowest_threshold = settings["shift_sd"] / 2
    # The CUSUM already subtracts half the severity from every week.
    if detector_name == "CUSUM":
        # Start its threshold at zero, so it has the same requirement and does not count it twice.
        lowest_threshold = 0.0
    # Find the smallest threshold that gives the target ARL0 on outbreak-free data, starting at the lowest threshold the severity allows.
    threshold, arl0_weeks = calibrate_threshold(SIGNAL_DETECTORS[detector_name], settings, normal_series_list, config.ARL0_TARGET_WEEKS, lowest_threshold, config.MAX_CUSUM_THRESHOLD, False, config.N_BISECTION_STEPS)
    # Return the threshold, its ARL0 and the settings.
    return threshold, arl0_weeks, settings


# Define a function that calibrates one detector for one signal and prepares the weeks it has to watch.
def prepare_monitor(signal_table, normal_series_list, detector_name):
    """Take a weekly table with log_value, outbreak-free series and the name of a detector; return a dict with the fitted numbers, the calibrated threshold and the monitored weeks."""
    # Leave out the weeks before the baseline.
    weeks = signal_table[signal_table["week_label"] >= config.BASELINE_FIRST_WEEK].reset_index(drop=True)
    # Fit the normal level and noise from the baseline weeks, the first weeks of the table.
    baseline_mean, noise_sd = fit_baseline(weeks[:config.BASELINE_WEEKS])
    # Find the threshold of the detector.
    threshold, arl0_weeks, settings = calibrate_detector(detector_name, noise_sd, normal_series_list)
    # Monitor all weeks after the baseline.
    monitored = weeks[config.BASELINE_WEEKS:].reset_index(drop=True)
    # Standardise each week: how many noise standard deviations it lies above the normal level.
    monitored["z"] = (monitored["log_value"] - baseline_mean) / noise_sd
    # Collect everything in one dict.
    monitor = {}
    # Store the noise on the log10 scale.
    monitor["noise_sd"] = noise_sd
    # Store the settings of the detector.
    monitor["settings"] = settings
    # Store the threshold.
    monitor["threshold"] = threshold
    # Store the ARL0 the threshold reached.
    monitor["arl0_weeks"] = arl0_weeks
    # Store the monitored weeks.
    monitor["weeks"] = monitored
    # Return the dict.
    return monitor


# -----------------------------------------------------------------------------
# 5. Combining several viruses (website)
# -----------------------------------------------------------------------------

# Define a function that combines the weekly curves of several viruses into one.
def combine_viruses(tables):
    """Take a list of weekly tables (week_label, week_end, published, value); return one table with the weeks all of them have and the average of their log10 values as value (the geometric mean)."""
    # Start with the first table.
    combined = tables[0][["week_label", "week_end", "published"]].copy()
    # Start the sum of log10 values with the first virus.
    combined["log_sum"] = np.log10(tables[0]["value"].to_numpy())
    # Go through the other viruses.
    for table in tables[1:]:
        # Keep only the weeks this virus has too, and add its log10 value.
        combined = combined.merge(table[["week_label", "value"]], on="week_label", how="inner")
        # Add its log10 value to the sum.
        combined["log_sum"] = combined["log_sum"] + np.log10(combined["value"])
        # Drop its value column again.
        combined = combined.drop(columns="value")
    # Average the log10 values, so every virus counts the same whatever its amount, and go back from log10.
    combined["value"] = 10 ** (combined["log_sum"] / len(tables))
    # Return the table without the helper column, oldest week first.
    return combined.drop(columns="log_sum").sort_values("week_label").reset_index(drop=True)


# Define a function that adds up the reported cases of several viruses.
def combine_cases(tables):
    """Take a list of weekly case tables (week_label, week_end, value); return one table with the weeks all of them have and the sum of their cases as value."""
    # Start with the weeks and cases of the first virus.
    combined = tables[0][["week_label", "week_end", "value"]].copy()
    # Go through the other viruses.
    for table in tables[1:]:
        # Keep only the weeks this virus has too, with its cases in a second column.
        combined = combined.merge(table[["week_label", "value"]], on="week_label", suffixes=("", "_other"))
        # Add its cases.
        combined["value"] = combined["value"] + combined["value_other"]
        # Drop the second column again.
        combined = combined.drop(columns="value_other")
    # Return the table.
    return combined
