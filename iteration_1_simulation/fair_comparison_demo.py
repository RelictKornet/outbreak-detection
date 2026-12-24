# =============================================================================
# Iteration 1: fair comparison of outbreak detectors on simulated data
# -----------------------------------------------------------------------------
# What this script does:
#   Gives three detectors (fixed threshold, jump rule, CUSUM) the same false-alarm
#   budget (ARL0) on simulated outbreak-free data, and then compares how many weeks
#   each one needs to detect a simulated outbreak, from small (+10 %) to large (3x).
#
# Agenda:
#   1. Settings and shared code
#   2. Choosing the detectors
#   3. Simulating the outbreak-free series
#   4. Calibrating every detector to the same ARL0
#   5. Measuring the detection delay
#   6. Running the experiment
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 iteration_1_simulation/fair_comparison_demo.py
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import sys to tell Python where the shared code files are.
import sys
# Import Path to find the Code folder from the location of this file.
from pathlib import Path

# Import numpy for the random number generator and the standard deviation.
import numpy as np

# Add the Code folder (one level above iteration_1_simulation/) to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import the settings file with every fixed number.
from shared import config
# Import the three detectors from the shared detector file.
from shared.detectors import fixed_threshold_first_alarm, jump_rule_first_alarm, poisson_cusum_first_alarm
# Import the one shared calibration function.
from shared.calibration import calibrate_threshold
# Import the functions that simulate case counts.
from shared.simulation import make_normal_series, make_outbreak_series

# Create the random number generator with a fixed seed so every run gives the same numbers.
rng = np.random.default_rng(config.RANDOM_SEED)


# -----------------------------------------------------------------------------
# 2. Choosing the detectors
# -----------------------------------------------------------------------------

# Store each detector function under a readable name.
detectors = {}
# Add the fixed-threshold rule.
detectors["Fixed threshold"] = fixed_threshold_first_alarm
# Add the jump rule.
detectors["Jump rule"] = jump_rule_first_alarm
# Add the CUSUM.
detectors["CUSUM"] = poisson_cusum_first_alarm

# Store the settings each detector needs (the simple rules need none).
detector_settings = {}
# Give the fixed threshold an empty settings dict.
detector_settings["Fixed threshold"] = {}
# Give the jump rule an empty settings dict.
detector_settings["Jump rule"] = {}
# Give the CUSUM the normal mean and the outbreak size it is tuned for.
detector_settings["CUSUM"] = {"baseline_mean": config.BASELINE_MEAN, "outbreak_factor": config.CUSUM_OUTBREAK_FACTOR}

# List the detectors whose thresholds are whole numbers, because counts are whole numbers.
whole_number_detectors = ["Fixed threshold", "Jump rule"]


# -----------------------------------------------------------------------------
# 3. Simulating the outbreak-free series
# -----------------------------------------------------------------------------

# Define a function that simulates all outbreak-free series once, so every detector is calibrated on the same data.
def make_calibration_series():
    """Take nothing; return the list of outbreak-free series used for calibration."""
    # Start an empty list for the outbreak-free series.
    normal_series_list = []
    # Repeat for the chosen number of calibration series.
    for run in range(config.N_CALIBRATION_SERIES):
        # Add one new outbreak-free series.
        normal_series_list.append(make_normal_series(config.CALIBRATION_SERIES_WEEKS, config.BASELINE_MEAN, rng))
    # Return the finished list.
    return normal_series_list


# -----------------------------------------------------------------------------
# 4. Calibrating every detector to the same ARL0
# -----------------------------------------------------------------------------

# Define a function that calibrates all detectors to the same false-alarm budget.
def calibrate_all(normal_series_list):
    """Take outbreak-free series; return the calibrated threshold and the reached ARL0 of every detector."""
    # Store the threshold of each detector.
    thresholds = {}
    # Store the ARL0 each detector reached, which lies above the target because thresholds act in steps.
    arl0_reached = {}
    # Go through the detectors one by one.
    for name in detectors:
        # Search whole numbers for the count-based rules, because counts are whole numbers.
        if name in whole_number_detectors:
            # Find the smallest whole-number threshold that meets the false-alarm budget (16 gives 37 weeks, 17 gives 70).
            threshold, arl0_weeks = calibrate_threshold(detectors[name], detector_settings[name], normal_series_list, config.ARL0_TARGET_WEEKS, 0, config.MAX_WHOLE_NUMBER_THRESHOLD, True)
        # Search decimal numbers for the CUSUM.
        else:
            # Find the smallest decimal threshold that meets the budget; its ARL0 also jumps, because one week adds count * log(2) - 10.
            threshold, arl0_weeks = calibrate_threshold(detectors[name], detector_settings[name], normal_series_list, config.ARL0_TARGET_WEEKS, 0.0, config.MAX_CUSUM_THRESHOLD, False, config.N_BISECTION_STEPS)
        # Store the threshold.
        thresholds[name] = threshold
        # Store the ARL0 it reached.
        arl0_reached[name] = arl0_weeks
    # Return both dicts.
    return thresholds, arl0_reached


# -----------------------------------------------------------------------------
# 5. Measuring the detection delay
# -----------------------------------------------------------------------------

# Define a function that measures how fast a calibrated detector finds a real outbreak.
def average_delay(detector, threshold, settings, outbreak_series_list):
    """Take a detector, its threshold, its settings and outbreak series; return the mean delay, its standard error and the number of runs used."""
    # Start an empty list for the delays.
    delays = []
    # Run the detector on every outbreak series.
    for series in outbreak_series_list:
        # Find the week of the first alarm.
        alarm_week = detector(series, threshold, settings)
        # Treat "no alarm at all" as an alarm at the end of the series.
        if alarm_week is None:
            # Use the series length as the alarm week.
            alarm_week = len(series)
        # Keep only runs where the alarm came at or after the onset, because earlier alarms are false alarms.
        if alarm_week >= config.ONSET_WEEK:
            # Store the delay: how many weeks after the onset the alarm came (0 = in the onset week itself).
            delays.append(alarm_week - config.ONSET_WEEK)
    # Compute the standard error of the mean delay, which shows how much it would move with other random draws.
    standard_error = np.std(delays, ddof=1) / np.sqrt(len(delays))
    # Return the mean delay, its standard error and how many runs it is based on.
    return sum(delays) / len(delays), standard_error, len(delays)


# -----------------------------------------------------------------------------
# 6. Running the experiment
# -----------------------------------------------------------------------------

# Run the whole experiment only when this file is started directly.
if __name__ == "__main__":
    # 6.1 Simulate the outbreak-free series once.
    # Draw the calibration series.
    normal_series_list = make_calibration_series()

    # 6.2 Calibrate every detector.
    # Find the thresholds and the ARL0 each detector reached.
    calibrated_thresholds, arl0_reached = calibrate_all(normal_series_list)
    # Print the title of the calibration results.
    print(f"Calibration: every detector must reach ARL0 >= {config.ARL0_TARGET_WEEKS} weeks on outbreak-free data")
    # Go through the detectors one by one.
    for name in detectors:
        # Print the threshold and the ARL0 it actually reached.
        print(f"  {name:<16} threshold = {calibrated_thresholds[name]:<7.3f}  ARL0 reached = {arl0_reached[name]:5.1f} weeks")

    # 6.3 Measure the detection delay for each outbreak size with the frozen thresholds.
    # Print an empty line to separate the two result blocks.
    print()
    # Print the title of the delay results.
    print("Detection delay in weeks (lower is better) +/- standard error, using the calibrated thresholds above")
    # Go through the outbreak sizes from small to large.
    for outbreak_factor in config.TEST_OUTBREAK_FACTORS:
        # Start an empty list for the outbreak series of this size.
        outbreak_series_list = []
        # Repeat for the chosen number of outbreak series.
        for run in range(config.N_OUTBREAK_SERIES):
            # Add one new outbreak series, so every detector sees the same data.
            outbreak_series_list.append(make_outbreak_series(config.BASELINE_MEAN, outbreak_factor, config.ONSET_WEEK, config.WEEKS_AFTER_ONSET, rng))
        # Print which outbreak size this block is about.
        print(f"  Outbreak size {outbreak_factor}x normal:")
        # Go through the detectors one by one.
        for name in detectors:
            # Measure the average delay with the frozen threshold.
            delay_weeks, standard_error, n_runs_used = average_delay(detectors[name], calibrated_thresholds[name], detector_settings[name], outbreak_series_list)
            # Print the delay, its standard error and how many runs it is based on.
            print(f"    {name:<16} delay = {delay_weeks:6.2f} +/- {standard_error:4.2f} weeks  (from {n_runs_used} runs without an early false alarm)")
