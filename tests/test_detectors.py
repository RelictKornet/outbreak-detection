# =============================================================================
# Tests for the detectors
# -----------------------------------------------------------------------------
# What this file does:
#   Checks every detector on small series whose answer is known by hand.
#
# Agenda:
#   1. Imports
#   2. Simple rules
#   3. Poisson CUSUM
#   4. Normal CUSUM
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import the detectors under test.
from shared.detectors import fixed_threshold_first_alarm, jump_rule_first_alarm, normal_cusum_first_alarm, poisson_cusum_first_alarm


# -----------------------------------------------------------------------------
# 2. Simple rules
# -----------------------------------------------------------------------------

# Define a test: a flat series below the threshold never raises an alarm.
def test_fixed_threshold_flat_series_gives_no_alarm():
    """A series of tens with threshold 17 must give no alarm."""
    # Check that the detector returns None.
    assert fixed_threshold_first_alarm([10] * 50, 17, {}) is None


# Define a test: the first week above the threshold is the alarm week.
def test_fixed_threshold_finds_first_week_above():
    """With threshold 17, the alarm must come in week 3, the first week above 17."""
    # Check that the alarm comes in week 3.
    assert fixed_threshold_first_alarm([10, 12, 17, 18, 30], 17, {}) == 3


# Define a test: the jump rule fires on a rise larger than the threshold, not on a high but flat level.
def test_jump_rule_needs_a_rise():
    """A jump from 10 to 25 (rise 15 > 9) must alarm in week 2; a flat level of 25 must not."""
    # Check that the jump in week 2 raises the alarm.
    assert jump_rule_first_alarm([10, 10, 25, 25], 9, {}) == 2
    # Check that a high but flat series gives no alarm.
    assert jump_rule_first_alarm([25, 25, 25, 25], 9, {}) is None


# -----------------------------------------------------------------------------
# 3. Poisson CUSUM
# -----------------------------------------------------------------------------

# Define a test: counts at the normal mean only add negative evidence, so the statistic stays at zero.
def test_poisson_cusum_normal_counts_give_no_alarm():
    """Counts of 10 with baseline 10 add 10 * log(2) - 10 < 0 each week, so no alarm."""
    # Check that the detector returns None.
    assert poisson_cusum_first_alarm([10] * 100, 1.0, {"baseline_mean": 10.0, "outbreak_factor": 2.0}) is None


# Define a test: a huge count raises the alarm in the same week.
def test_poisson_cusum_huge_count_alarms_at_once():
    """A count of 100 adds 100 * log(2) - 10 = 59.3, far above threshold 5, so the alarm comes in that week."""
    # Check that the alarm comes in week 4, the week of the huge count.
    assert poisson_cusum_first_alarm([10, 10, 10, 10, 100], 5.0, {"baseline_mean": 10.0, "outbreak_factor": 2.0}) == 4


# -----------------------------------------------------------------------------
# 4. Normal CUSUM
# -----------------------------------------------------------------------------

# Define a test: values at zero never raise an alarm, because each week adds -shift/2.
def test_normal_cusum_zero_values_give_no_alarm():
    """Standardised values of 0 must give no alarm."""
    # Check that the detector returns None.
    assert normal_cusum_first_alarm([0.0] * 100, 1.0, {"shift_sd": 1.0}) is None


# Define a test: a constant shift adds shift/2 per week, so the alarm week can be counted by hand.
def test_normal_cusum_counts_evidence_by_hand():
    """Values of 1 with shift 1 add 0.5 per week: 0.5, 1.0, 1.5, so threshold 1.0 is first exceeded in week 2."""
    # Check that the alarm comes in week 2.
    assert normal_cusum_first_alarm([1.0] * 10, 1.0, {"shift_sd": 1.0}) == 2
