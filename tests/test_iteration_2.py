# =============================================================================
# Test: the detectors, the calibration and the data of iteration 2
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the functions of iteration 2 against answers that are known in advance.
#
# Agenda:
#   1. Imports
#   2. Detectors
#   3. Calibration
#   4. Simulation and real data
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import numpy for logarithms and random numbers.
import numpy as np
# Import pandas to build a small weekly table.
import pandas as pd
# Import the normal distribution for the exact threshold.
from scipy import stats

# Import iteration 2.
from iteration_2_wastewater import wastewater_vs_cases as iteration_2


# -----------------------------------------------------------------------------
# 2. Detectors
# -----------------------------------------------------------------------------

# Define a test with weeks at the normal level.
def test_flat_series_gives_no_alarm():
    """Twenty weeks at the normal level raise no alarm with any detector."""
    # Go through the detectors.
    for name in iteration_2.detectors:
        # Check that there is no alarm.
        assert iteration_2.detectors[name]([0.0] * 20, 0.1, 2.0) is None


# Define a test with one huge value.
def test_huge_rise_gives_alarm_in_the_same_week():
    """A huge rise in week 5 raises an alarm in week 5 with every detector."""
    # Go through the detectors.
    for name in iteration_2.detectors:
        # Check the alarm week.
        assert iteration_2.detectors[name]([0.0] * 5 + [3.0], 0.1, 2.0) == 5


# Define a test of the evidence of the CUSUM.
def test_cusum_adds_up_evidence():
    """With severity 100 the border is 1, so weeks of 1.5 add 0.5 each and pass 1.2 in the third week."""
    # Check that the third week raises the alarm.
    assert iteration_2.cusum_first_alarm([1.5, 1.5, 1.5], 1.2, 100) == 2


# -----------------------------------------------------------------------------
# 3. Calibration
# -----------------------------------------------------------------------------

# Define a test against the exact threshold of the normal distribution.
def test_fixed_threshold_matches_exact_value():
    """The fixed threshold for 52 weeks lies close to the value that a normal week exceeds with probability 1/52."""
    # Calibrate with a noise of 0.2 and a severity so small that only the false-alarm budget counts.
    thresholds, arl0_reached = iteration_2.calibrate_all(0.2, 1.1, 52)
    # Compute the exact threshold.
    exact = 0.2 * stats.norm.ppf(1 - 1 / 52)
    # Check that both are close.
    assert abs(thresholds["Fixed threshold"] - exact) < 0.02
    # Go through the detectors.
    for name in iteration_2.detectors:
        # Check that the budget is met, but not by far.
        assert 52 <= arl0_reached[name] < 56


# Define a test of the lowest thresholds.
def test_candidates_start_at_half_the_severity():
    """The simple rules start at half the severity on the log10 scale, the CUSUM starts at zero."""
    # Check the fixed threshold for a severity of 100, whose half is 1.
    assert iteration_2.make_candidates("Fixed threshold", 100)[0] == 1
    # Check the CUSUM.
    assert iteration_2.make_candidates("CUSUM", 100)[0] == 0


# -----------------------------------------------------------------------------
# 4. Simulation and real data
# -----------------------------------------------------------------------------

# Define a test of the simulated outbreak.
def test_outbreak_grows_to_its_size():
    """Without noise the weeks before the onset are 0, the first outbreak week has grown once and the last one is 3x."""
    # Simulate one outbreak without noise.
    series = iteration_2.make_outbreak_series(3.0, 0.0, np.random.default_rng(1))
    # Check the last normal week.
    assert series[iteration_2.ONSET_WEEK - 1] == 0
    # Check the first outbreak week.
    assert abs(10 ** series[iteration_2.ONSET_WEEK] - iteration_2.WEEKLY_GROWTH) < 1e-9
    # Check the last week.
    assert abs(10 ** series[-1] - 3.0) < 1e-9


# Define a test of the baseline.
def test_prepare_signal_measures_level_and_noise(monkeypatch):
    """Fourteen baseline weeks that switch between 1 and 3 have the level 2; the next week, 5, has a rise of 3."""
    # Use 14 baseline weeks, only during this test.
    monkeypatch.setattr(iteration_2, "BASELINE_WEEKS", 14)
    # List fifteen calendar weeks.
    week_labels = [f"2024-W{week}" for week in range(22, 37)]
    # Build the weekly table.
    table = pd.DataFrame({"week_label": week_labels, "log_value": [1.0, 3.0] * 7 + [5.0]})
    # Measure the level and the noise.
    baseline_mean, noise_sd, monitored = iteration_2.prepare_signal(table, "2024-W22")
    # Check the level.
    assert baseline_mean == 2
    # Check the noise: the standard deviation of the changes divided by the square root of 2.
    assert abs(noise_sd - np.std([2, -2] * 6 + [2], ddof=1) / np.sqrt(2)) < 1e-9
    # Check the only monitored week.
    assert monitored["rise"].tolist() == [3]


# Define a test of the two data files.
def test_both_signals_have_the_same_weeks_before_the_outbreak():
    """After the baseline, the official outbreak start is week ONSET_WEEK in the wastewater and in the cases."""
    # Go through both signals.
    for table in [iteration_2.load_wastewater(iteration_2.VIRUS), iteration_2.load_cases(iteration_2.CASES_FILE)]:
        # Prepare the signal.
        baseline_mean, noise_sd, monitored = iteration_2.prepare_signal(table, iteration_2.BASELINE_FIRST_WEEK)
        # Check the position of the official start.
        assert monitored["week_label"].tolist().index(iteration_2.OUTBREAK_START_WEEK) == iteration_2.ONSET_WEEK
