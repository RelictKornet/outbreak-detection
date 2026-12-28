# =============================================================================
# Fair comparison of outbreak detectors
# -----------------------------------------------------------------------------
# What this script does:
#   Gives three detectors (fixed threshold, jump rule, CUSUM) the same false-alarm
#   budget (ARL0) on simulated outbreak-free data, and then compares how many weeks
#   each one needs to detect a simulated outbreak.
#
# Agenda:
#   1. Settings
#   2. Detectors
#   3. Simulating weekly case counts
#   4. Calibrating every detector to the same ARL0
#   5. Measuring the detection delay
#   6. Running the experiment
#
# Import numpy to draw random Poisson counts and to take logarithms.
import numpy as np



# -----------------------------------------------------------------------------
# 1. Settings
# -----------------------------------------------------------------------------

# Set the normal weekly mean number of cases (modelling choice for this demo).
BASELINE_MEAN = 10.0
# Set the false-alarm budget: on average one false alarm per 52 weeks, so about one per year.
ARL0_TARGET_WEEKS = 52
# Set the outbreak size the CUSUM is tuned for (lambda_1 = 2 * lambda_0).
CUSUM_OUTBREAK_FACTOR = 2.0
# Set the outbreak sizes to test, from small to large, because the winner may depend on the size.
TEST_OUTBREAK_FACTORS = [1.5, 2.0, 3.0]
# Set how many outbreak-free series are used to calibrate each threshold.
N_CALIBRATION_SERIES = 500
# Set the length of each outbreak-free series, long enough that almost every series has a false alarm.
CALIBRATION_SERIES_WEEKS = 1000
# Set how many outbreak series are used to measure the delay.
N_OUTBREAK_SERIES = 2000
# Set the week in which the outbreak starts (counting from week 0).
ONSET_WEEK = 20
# Set how many outbreak weeks follow the onset in each series.
WEEKS_AFTER_ONSET = 300

# Create the random number generator with a fixed seed so every run gives the same numbers.
rng = np.random.default_rng(42)


# -----------------------------------------------------------------------------
# 2. Detectors
# -----------------------------------------------------------------------------

# Define the simplest rule: raise an alarm as soon as one week's count is above the threshold.
def fixed_threshold_first_alarm(counts, threshold):
    """Take weekly counts and a threshold; return the first week whose count is above it, or None."""
    # Go through the weeks one by one.
    for week in range(len(counts)):
        # Check whether this week's count is above the threshold.
        if counts[week] > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when no week was above the threshold.
    return None


# Define the jump rule: raise an alarm when the count rises sharply compared with last week.
def jump_rule_first_alarm(counts, threshold):
    """Take weekly counts and a threshold; return the first week that rose by more than it, or None."""
    # Start at week 1, because week 0 has no previous week to compare with.
    for week in range(1, len(counts)):
        # Check whether the increase since last week is larger than the threshold.
        if counts[week] - counts[week - 1] > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when no sharp increase was found.
    return None


# Define the Poisson CUSUM, which adds up evidence for an outbreak week after week.
def cusum_first_alarm(counts, threshold):
    """Take weekly counts and a threshold; return the first week the CUSUM statistic exceeds it, or None."""
    # Compute the outbreak level the CUSUM is tuned for.
    outbreak_mean = CUSUM_OUTBREAK_FACTOR * BASELINE_MEAN
    # Compute the log of the ratio between outbreak mean and normal mean once, because it never changes.
    log_ratio = np.log(outbreak_mean / BASELINE_MEAN)
    # Start the CUSUM statistic at zero.
    statistic = 0.0
    # Go through the weeks one by one.
    for week in range(len(counts)):
        # Compute this week's evidence (log-likelihood ratio) for "outbreak" against "normal".
        llr = counts[week] * log_ratio - (outbreak_mean - BASELINE_MEAN)
        # Add the evidence and reset to zero if the statistic would become negative.
        statistic = max(0.0, statistic + llr)
        # Check whether the accumulated evidence is above the threshold.
        if statistic > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when the statistic never crossed the threshold.
    return None


# -----------------------------------------------------------------------------
# 3. Simulating weekly case counts
# -----------------------------------------------------------------------------

# Define a function that simulates one series without any outbreak.
def make_normal_series(n_weeks):
    """Take a number of weeks; return a list of outbreak-free Poisson counts of that length."""
    # Draw n_weeks Poisson counts with the normal mean and turn them into a plain Python list.
    return rng.poisson(BASELINE_MEAN, n_weeks).tolist()


# Define a function that simulates one series with an outbreak starting at ONSET_WEEK.
def make_outbreak_series(outbreak_factor):
    """Take an outbreak factor; return counts that are normal before ONSET_WEEK and raised from then on."""
    # Draw the normal weeks before the outbreak.
    normal_part = rng.poisson(BASELINE_MEAN, ONSET_WEEK).tolist()
    # Draw the outbreak weeks with the raised mean.
    outbreak_part = rng.poisson(outbreak_factor * BASELINE_MEAN, WEEKS_AFTER_ONSET).tolist()
    # Join the two parts into one series.
    return normal_part + outbreak_part


# -----------------------------------------------------------------------------
# 4. Calibrating every detector to the same ARL0
# -----------------------------------------------------------------------------

# Define a function that measures how many weeks a detector stays quiet on outbreak-free data, on average.
def estimate_arl0(detector, threshold, normal_series_list):
    """Take a detector, a threshold and outbreak-free series; return the average number of weeks until the first false alarm."""
    # Start an empty list for the number of quiet weeks in each series.
    quiet_weeks = []
    # Run the detector on every outbreak-free series.
    for series in normal_series_list:
        # Find the week of the first alarm, which is a false alarm because there is no outbreak.
        alarm_week = detector(series, threshold)
        # Count a series without any alarm as quiet for its whole length.
        if alarm_week is None:
            # Use the series length as the alarm week.
            alarm_week = len(series)
        # Store the number of quiet weeks, which is the alarm week plus one because weeks start at 0.
        quiet_weeks.append(alarm_week + 1)
    # Return the average number of weeks until the first false alarm.
    return sum(quiet_weeks) / len(quiet_weeks)


# Define the one shared calibration function used for every detector.
def calibrate_threshold(detector, normal_series_list, candidate_thresholds):
    """Take a detector, normal series and thresholds; return the first threshold reaching the ARL0 target and its ARL0."""
    # Try the thresholds from the lowest (many false alarms) to the highest (few false alarms).
    for threshold in candidate_thresholds:
        # Measure the ARL0 of this threshold.
        arl0_weeks = estimate_arl0(detector, threshold, normal_series_list)
        # Stop at the first threshold that meets the false-alarm budget.
        if arl0_weeks >= ARL0_TARGET_WEEKS:
            # Return the threshold and the ARL0 it reached.
            return threshold, arl0_weeks
    # Return None when even the highest threshold does not meet the budget.
    return None, None


# -----------------------------------------------------------------------------
# 5. Measuring the detection delay
# -----------------------------------------------------------------------------

# Define a function that measures how fast a calibrated detector finds a real outbreak.
def average_delay(detector, threshold, outbreak_series_list):
    """Take a detector, its threshold and outbreak series; return the average delay in weeks and the number of runs used."""
    # Start an empty list for the delays.
    delays = []
    # Run the detector on every outbreak series.
    for series in outbreak_series_list:
        # Find the week of the first alarm.
        alarm_week = detector(series, threshold)
        # Treat "no alarm at all" as an alarm at the end of the series.
        if alarm_week is None:
            # Use the series length as the alarm week.
            alarm_week = len(series)
        # Keep only runs where the alarm came at or after the onset, because earlier alarms are false alarms.
        if alarm_week >= ONSET_WEEK:
            # Store the delay: how many weeks after the onset the alarm came (0 = in the onset week itself).
            delays.append(alarm_week - ONSET_WEEK)
    # Return the average delay and how many runs it is based on.
    return sum(delays) / len(delays), len(delays)


# -----------------------------------------------------------------------------
# 6. Running the experiment
# -----------------------------------------------------------------------------

# Run the whole experiment only when this file is started directly.
if __name__ == "__main__":
    # 6.1 Choose the detectors and the thresholds to try.
    # Store each detector function under a readable name.
    detectors = {}
    # Add the fixed-threshold rule.
    detectors["Fixed threshold"] = fixed_threshold_first_alarm
    # Add the jump rule.
    detectors["Jump rule"] = jump_rule_first_alarm
    # Add the CUSUM.
    detectors["CUSUM"] = cusum_first_alarm
    # Store the thresholds to try for each detector.
    candidates = {}
    # Try whole numbers 0 to 59 for the fixed threshold, because counts are whole numbers.
    candidates["Fixed threshold"] = list(range(60))
    # Try whole numbers 0 to 59 for the jump size.
    candidates["Jump rule"] = list(range(60))
    # Try 0.0, 0.1, ..., 19.9 for the CUSUM, because its statistic is a decimal number.
    candidates["CUSUM"] = [step / 10 for step in range(200)]

    # 6.2 Simulate the outbreak-free series once, so every detector is calibrated on the same data.
    # Start an empty list for the outbreak-free series.
    normal_series_list = []
    # Repeat for the chosen number of calibration series.
    for run in range(N_CALIBRATION_SERIES):
        # Add one new outbreak-free series.
        normal_series_list.append(make_normal_series(CALIBRATION_SERIES_WEEKS))

    # 6.3 Calibrate every detector to the same false-alarm budget.
    # Print the title of the calibration results.
    print(f"Calibration: every detector must reach ARL0 >= {ARL0_TARGET_WEEKS} weeks on outbreak-free data")
    # Store the calibrated threshold of each detector.
    calibrated_thresholds = {}
    # Go through the detectors one by one.
    for name in detectors:
        # Find the threshold that meets the false-alarm budget.
        threshold, arl0_weeks = calibrate_threshold(detectors[name], normal_series_list, candidates[name])
        # Remember the threshold so it stays frozen for the delay measurement.
        calibrated_thresholds[name] = threshold
        # Print the threshold and the ARL0 it actually reached.
        print(f"  {name:<16} threshold = {threshold:<5}  ARL0 reached = {arl0_weeks:5.1f} weeks")

    # 6.4 Measure the detection delay for each outbreak size with the frozen thresholds.
    # Print an empty line to separate the two result blocks.
    print()
    # Print the title of the delay results.
    print("Detection delay in weeks (lower is better), using the calibrated thresholds above")
    # Go through the outbreak sizes from small to large.
    for outbreak_factor in TEST_OUTBREAK_FACTORS:
        # Start an empty list for the outbreak series of this size.
        outbreak_series_list = []
        # Repeat for the chosen number of outbreak series.
        for run in range(N_OUTBREAK_SERIES):
            # Add one new outbreak series, so every detector sees the same data.
            outbreak_series_list.append(make_outbreak_series(outbreak_factor))
        # Print which outbreak size this block is about.
        print(f"  Outbreak size {outbreak_factor}x normal:")
        # Go through the detectors one by one.
        for name in detectors:
            # Measure the average delay with the frozen threshold.
            delay_weeks, n_runs_used = average_delay(detectors[name], calibrated_thresholds[name], outbreak_series_list)
            # Print the delay and how many runs it is based on.
            print(f"    {name:<16} delay = {delay_weeks:6.2f} weeks  (from {n_runs_used} runs without an early false alarm)")
