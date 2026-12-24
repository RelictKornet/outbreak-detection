# =============================================================================
# Tests for the calibration
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the ARL0 estimate and the threshold search against values that can be
#   computed exactly with the Poisson and normal distributions.
#
# Agenda:
#   1. Imports and shared data
#   2. ARL0 estimate
#   3. Threshold search
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports and shared data
# -----------------------------------------------------------------------------

# Import numpy for the random number generator.
import numpy as np
# Import scipy's distributions for the exact textbook values.
from scipy import stats

# Import the calibration functions under test.
from shared.calibration import calibrate_threshold, estimate_arl0
# Import the detector used in the tests.
from shared.detectors import fixed_threshold_first_alarm
# Import the simulation functions.
from shared.simulation import make_normal_series, make_standard_normal_series


# Define a helper that draws outbreak-free Poisson series with a fixed seed.
def poisson_series(n_series, n_weeks):
    """Take a number of series and weeks; return outbreak-free Poisson(10) series."""
    # Create a random generator with a fixed seed so the test always sees the same data.
    rng = np.random.default_rng(1)
    # Start an empty list for the series.
    series_list = []
    # Repeat for the chosen number of series.
    for run in range(n_series):
        # Add one series.
        series_list.append(make_normal_series(n_weeks, 10.0, rng))
    # Return the list.
    return series_list


# -----------------------------------------------------------------------------
# 2. ARL0 estimate
# -----------------------------------------------------------------------------

# Define a test: the simulated ARL0 of "count > 17" matches the exact value 1 / P(count > 17).
def test_arl0_matches_poisson_formula():
    """For Poisson(10), P(count > 17) = 0.0143, so the ARL0 is about 70 weeks; allow 10 % simulation error."""
    # Compute the exact ARL0 from the Poisson distribution.
    exact_arl0 = 1 / stats.poisson.sf(17, 10.0)
    # Estimate the ARL0 by simulation.
    estimated_arl0 = estimate_arl0(fixed_threshold_first_alarm, 17, {}, poisson_series(2000, 2000))
    # Check that the estimate lies within 10 % of the exact value.
    assert abs(estimated_arl0 - exact_arl0) / exact_arl0 < 0.10


# -----------------------------------------------------------------------------
# 3. Threshold search
# -----------------------------------------------------------------------------

# Define a test: the whole-number search finds 17, because 16 gives 37 weeks and 17 gives 70 weeks.
def test_whole_number_search_finds_17():
    """With target 52 weeks, the smallest whole-number threshold for Poisson(10) must be 17."""
    # Run the search over whole numbers from 0 to 60.
    threshold, arl0_weeks = calibrate_threshold(fixed_threshold_first_alarm, {}, poisson_series(1000, 1000), 52, 0, 60, True)
    # Check that the search returns 17.
    assert threshold == 17


# Define a test: the decimal search reproduces the normal quantile for "z > h".
def test_decimal_search_matches_normal_quantile():
    """For standard normal values, "z > h" has ARL0 52 when P(z > h) = 1/52, so h is about 2.07."""
    # Create a random generator with a fixed seed.
    rng = np.random.default_rng(2)
    # Start an empty list for the series.
    series_list = []
    # Draw 2000 outbreak-free standard normal series.
    for run in range(2000):
        # Add one series.
        series_list.append(make_standard_normal_series(1000, rng))
    # Compute the exact threshold from the normal distribution.
    exact_threshold = stats.norm.isf(1 / 52)
    # Run the search over decimal numbers from 0 to 10.
    threshold, arl0_weeks = calibrate_threshold(fixed_threshold_first_alarm, {}, series_list, 52, 0.0, 10.0, False, 25)
    # Check that the search lands within 0.05 of the exact value.
    assert abs(threshold - exact_threshold) < 0.05
