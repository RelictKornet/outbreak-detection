# =============================================================================
# Calibrating detectors to the same false-alarm budget
# -----------------------------------------------------------------------------
# What this file does:
#   Measures how long a detector stays quiet on outbreak-free data (ARL0) and
#   searches for the threshold that reaches a target ARL0. This is the one shared
#   calibration used for every detector, so all of them get the same budget.
#
# Agenda:
#   1. Measuring the ARL0
#   2. Searching the threshold by bisection
#
# How to use:
#   threshold, arl0 = calibrate_threshold(detector, settings, series_list, 52, 0, 20, False)
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Measuring the ARL0
# -----------------------------------------------------------------------------

# Define a function that measures how many weeks a detector stays quiet on outbreak-free data, on average.
def estimate_arl0(detector, threshold, settings, normal_series_list):
    """Take a detector, a threshold, its settings and outbreak-free series; return the average number of weeks until the first false alarm."""
    # Start an empty list for the number of quiet weeks in each series.
    quiet_weeks = []
    # Run the detector on every outbreak-free series.
    for series in normal_series_list:
        # Find the week of the first alarm, which is a false alarm because there is no outbreak.
        alarm_week = detector(series, threshold, settings)
        # Count a series without any alarm as quiet for its whole length.
        if alarm_week is None:
            # Use the series length as the alarm week.
            alarm_week = len(series)
        # Store the number of quiet weeks, which is the alarm week plus one because weeks start at 0.
        quiet_weeks.append(alarm_week + 1)
    # Return the average number of weeks until the first false alarm.
    return sum(quiet_weeks) / len(quiet_weeks)


# -----------------------------------------------------------------------------
# 2. Searching the threshold by bisection
# -----------------------------------------------------------------------------

# Define the one shared calibration function used for every detector.
def calibrate_threshold(detector, settings, normal_series_list, arl0_target, low, high, whole_numbers, n_steps=25):
    """Take a detector, its settings, normal series, a target ARL0, a search range and the threshold type; return the smallest threshold reaching the target and its ARL0."""
    # Measure the ARL0 at the lowest threshold of the range.
    arl0_low = estimate_arl0(detector, low, settings, normal_series_list)
    # Return the lowest threshold at once if it already meets the budget.
    if arl0_low >= arl0_target:
        # Return the lowest threshold and its ARL0.
        return low, arl0_low
    # Measure the ARL0 at the highest threshold of the range.
    arl0_high = estimate_arl0(detector, high, settings, normal_series_list)
    # Give up when even the highest threshold has too many false alarms.
    if arl0_high < arl0_target:
        # Return None so the caller sees that the range was too small.
        return None, None
    # Repeat the halving step; a higher threshold never gives an earlier alarm, so the ARL0 only grows with it.
    for step in range(n_steps):
        # Stop when whole-number thresholds have narrowed down to two neighbours.
        if whole_numbers and high - low <= 1:
            # Leave the loop, because no whole number lies in between.
            break
        # Take the middle of the current range.
        middle = (low + high) / 2
        # Round the middle down for whole-number thresholds, such as case counts.
        if whole_numbers:
            # Use the whole number at or below the middle.
            middle = int(middle)
        # Measure the ARL0 at the middle threshold.
        arl0_middle = estimate_arl0(detector, middle, settings, normal_series_list)
        # Keep the upper half when the middle still has too many false alarms.
        if arl0_middle < arl0_target:
            # Move the lower end up to the middle.
            low = middle
        # Keep the lower half when the middle already meets the budget.
        else:
            # Move the upper end down to the middle and remember its ARL0.
            high = middle
            # Store the ARL0 that belongs to the new upper end.
            arl0_high = arl0_middle
    # Return the upper end, which is the smallest threshold found that meets the budget, and its ARL0.
    return high, arl0_high
