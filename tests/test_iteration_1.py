# =============================================================================
# Test: the detectors and the calibration of iteration 1
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the functions of iteration 1 against answers that are known in advance.
#
# Agenda:
#   1. Imports
#   2. Detectors
#   3. Calibration
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import the Poisson distribution for the exact average run length.
from scipy import stats

# Import iteration 1.
from iteration_1_simulation import fair_comparison_demo as iteration_1


# -----------------------------------------------------------------------------
# 2. Detectors
# -----------------------------------------------------------------------------

# Define a test with weeks at the normal level.
def test_normal_counts_give_no_alarm():
    """Twenty weeks with exactly 10 cases raise no alarm with the presented thresholds."""
    # Check the fixed threshold.
    assert iteration_1.fixed_threshold_first_alarm([10] * 20, 17) is None
    # Check the jump rule.
    assert iteration_1.jump_rule_first_alarm([10] * 20, 9) is None
    # Check the CUSUM.
    assert iteration_1.cusum_first_alarm([10] * 20, 1.8) is None


# Define a test with one huge week.
def test_huge_count_gives_alarm_in_the_same_week():
    """A week with 50 cases raises an alarm in the same week with every detector."""
    # Set five normal weeks and one huge week.
    counts = [10] * 5 + [50]
    # Check the fixed threshold.
    assert iteration_1.fixed_threshold_first_alarm(counts, 17) == 5
    # Check the jump rule.
    assert iteration_1.jump_rule_first_alarm(counts, 9) == 5
    # Check the CUSUM.
    assert iteration_1.cusum_first_alarm(counts, 1.8) == 5


# -----------------------------------------------------------------------------
# 3. Calibration
# -----------------------------------------------------------------------------

# Define a test against the exact average run length.
def test_arl0_matches_exact_value():
    """The simulated ARL0 of the fixed threshold 17 lies within 15 % of 1 / P(count > 17)."""
    # Start an empty list for the outbreak-free series.
    normal_series_list = []
    # Simulate 500 series.
    for run in range(500):
        # Add one series.
        normal_series_list.append(iteration_1.make_normal_series(1000))
    # Measure the ARL0.
    arl0_weeks = iteration_1.estimate_arl0(iteration_1.fixed_threshold_first_alarm, 17, normal_series_list)
    # Compute the exact value.
    exact = 1 / stats.poisson.sf(17, 10)
    # Check that both are close.
    assert abs(arl0_weeks / exact - 1) < 0.15
