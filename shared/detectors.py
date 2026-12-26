# =============================================================================
# Outbreak detectors
# -----------------------------------------------------------------------------
# What this file does:
#   Holds every alarm rule of the project. Each detector takes a weekly series,
#   a threshold and a dict of settings, and returns the week of the first alarm
#   (counting from 0), or None when it never raises an alarm.
#
# Agenda:
#   1. Imports
#   2. Simple rules (fixed threshold, jump rule)
#   3. Poisson CUSUM for case counts
#   4. Normal CUSUM for standardised values (wastewater, log cases)
#   5. The detectors of iteration 2 and the website
#
# How to use:
#   from detectors import poisson_cusum_first_alarm
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import numpy to take logarithms.
import numpy as np


# -----------------------------------------------------------------------------
# 2. Simple rules (fixed threshold, jump rule)
# -----------------------------------------------------------------------------

# Define the simplest rule: raise an alarm as soon as one week's value is above the threshold.
def fixed_threshold_first_alarm(values, threshold, settings):
    """Take weekly values, a threshold and settings (not used); return the first week above the threshold, or None."""
    # Go through the weeks one by one.
    for week in range(len(values)):
        # Check whether this week's value is above the threshold.
        if values[week] > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when no week was above the threshold.
    return None


# Define the jump rule: raise an alarm when the value rises sharply compared with last week.
def jump_rule_first_alarm(values, threshold, settings):
    """Take weekly values, a threshold and settings (not used); return the first week that rose by more than the threshold, or None."""
    # Start at week 1, because week 0 has no previous week to compare with.
    for week in range(1, len(values)):
        # Check whether the increase since last week is larger than the threshold.
        if values[week] - values[week - 1] > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when no sharp increase was found.
    return None


# -----------------------------------------------------------------------------
# 3. Poisson CUSUM for case counts
# -----------------------------------------------------------------------------

# Define the Poisson CUSUM, which adds up evidence for an outbreak week after week.
def poisson_cusum_first_alarm(counts, threshold, settings):
    """Take weekly counts, a threshold and settings with baseline_mean and outbreak_factor; return the first alarm week, or None."""
    # Read the normal weekly mean (lambda_0) from the settings.
    baseline_mean = settings["baseline_mean"]
    # Compute the outbreak level the CUSUM is tuned for (lambda_1 = kappa * lambda_0).
    outbreak_mean = settings["outbreak_factor"] * baseline_mean
    # Compute the log of the ratio between outbreak mean and normal mean once, because it never changes.
    log_ratio = np.log(outbreak_mean / baseline_mean)
    # Start the CUSUM statistic at zero.
    statistic = 0.0
    # Go through the weeks one by one.
    for week in range(len(counts)):
        # Compute this week's evidence (log-likelihood ratio) for "outbreak" against "normal".
        llr = counts[week] * log_ratio - (outbreak_mean - baseline_mean)
        # Add the evidence and reset to zero if the statistic would become negative.
        statistic = max(0.0, statistic + llr)
        # Check whether the accumulated evidence is above the threshold.
        if statistic > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when the statistic never crossed the threshold.
    return None


# -----------------------------------------------------------------------------
# 4. Normal CUSUM for standardised values (wastewater, log cases)
# -----------------------------------------------------------------------------

# Define the normal CUSUM, which adds up evidence that a standardised signal has shifted upward.
def normal_cusum_first_alarm(z_values, threshold, settings):
    """Take standardised weekly values, a threshold and settings with shift_sd; return the first alarm week, or None."""
    # Read the upward shift the CUSUM is tuned for, in standard deviations.
    shift_sd = settings["shift_sd"]
    # Start the CUSUM statistic at zero.
    statistic = 0.0
    # Go through the weeks one by one.
    for week in range(len(z_values)):
        # Compute this week's evidence: how far the value lies above half the shift (log-likelihood ratio divided by the shift).
        evidence = z_values[week] - shift_sd / 2
        # Add the evidence and reset to zero if the statistic would become negative.
        statistic = max(0.0, statistic + evidence)
        # Check whether the accumulated evidence is above the threshold.
        if statistic > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when the statistic never crossed the threshold.
    return None


# -----------------------------------------------------------------------------
# 5. The detectors of iteration 2 and the website
# -----------------------------------------------------------------------------

# Store each detector for standardised values under a readable name, so iteration 2 and the website use the same list.
SIGNAL_DETECTORS = {}
# Add the fixed-threshold rule.
SIGNAL_DETECTORS["Fixed threshold"] = fixed_threshold_first_alarm
# Add the jump rule.
SIGNAL_DETECTORS["Jump rule"] = jump_rule_first_alarm
# Add the normal CUSUM.
SIGNAL_DETECTORS["CUSUM"] = normal_cusum_first_alarm
