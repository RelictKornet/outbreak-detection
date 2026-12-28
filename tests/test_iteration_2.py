# =============================================================================
# Test: the detectors, the calibration, the data and the prediction of iteration 2
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the functions of iteration 2 against answers that are known in advance.
#
# Agenda:
#   1. Imports
#   2. Detectors
#   3. Calibration
#   4. Simulation and real data
#   5. Predicted values
#   6. Past errors and uncertainty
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
from website.load_notebook import iteration_2


# -----------------------------------------------------------------------------
# 2. Detectors
# -----------------------------------------------------------------------------

# Define a test with weeks at the normal level.
def test_flat_series_gives_no_alarm():
    """Twenty weeks at the normal level raise no alarm with any detector."""
    # Go through the detectors.
    for name in iteration_2.detectors:
        # Check that there is no alarm.
        assert iteration_2.detectors[name]([0.0] * 20, 0.2) is None


# Define a test with one huge value.
def test_huge_rise_gives_alarm_in_the_same_week():
    """A huge rise in week 5 raises an alarm in week 5 with every detector."""
    # Go through the detectors.
    for name in iteration_2.detectors:
        # Check the alarm week.
        assert iteration_2.detectors[name]([0.0] * 5 + [3.0], 0.1) == 5


# Define a test of the evidence of the CUSUM.
def test_cusum_adds_up_evidence(monkeypatch):
    """With severity 100 the border is 1, so weeks of 1.5 add 0.5 each and pass 1.2 in the third week."""
    # Set the severity only during this test.
    monkeypatch.setattr(iteration_2, "OUTBREAK_FACTOR", 100)
    # Check that the third week raises the alarm.
    assert iteration_2.cusum_first_alarm([1.5, 1.5, 1.5], 1.2) == 2


# -----------------------------------------------------------------------------
# 3. Calibration
# -----------------------------------------------------------------------------

# Define a test against the exact threshold of the normal distribution.
def test_fixed_threshold_matches_exact_value(monkeypatch):
    """The fixed threshold for 52 weeks lies close to the value that a normal week exceeds with probability 1/52."""
    # Start the random numbers again, only during this test.
    monkeypatch.setattr(iteration_2, "rng", np.random.default_rng(42))
    # Use a budget of 52 weeks.
    monkeypatch.setattr(iteration_2, "ARL0_TARGET_WEEKS", 52)
    # Simulate 500 outbreak-free series with a noise of 0.2.
    normal_series_list = [iteration_2.make_normal_series(1000, 0.2) for run in range(500)]
    # Try thresholds from 0 to 1.
    candidates = [step / 500 for step in range(500)]
    # Calibrate the fixed threshold.
    threshold, arl0_weeks = iteration_2.calibrate_threshold(iteration_2.fixed_threshold_first_alarm, normal_series_list, candidates)
    # Check that it is close to the exact threshold.
    assert abs(threshold - 0.2 * stats.norm.ppf(1 - 1 / 52)) < 0.02
    # Check that the budget is met, but not by far.
    assert 52 <= arl0_weeks < 56


# Define a test of the thresholds to try.
def test_candidates_start_halfway_to_the_outbreak(monkeypatch):
    """For an outbreak of 100x, whose half is 1 on the log10 scale, the simple rules start at 1 and the CUSUM at 0."""
    # Set the outbreak size only during this test.
    monkeypatch.setattr(iteration_2, "OUTBREAK_FACTOR", 100)
    # List the thresholds.
    candidates = iteration_2.make_candidates()
    # Check the first threshold of every detector.
    assert [candidates[name][0] for name in ["Fixed threshold", "Jump rule", "CUSUM"]] == [1, 1, 0]


# -----------------------------------------------------------------------------
# 4. Simulation and real data
# -----------------------------------------------------------------------------

# Define a test of the simulated outbreak.
def test_outbreak_starts_in_the_onset_week():
    """Without noise the weeks before the onset are 0 and all later weeks are 3x."""
    # Simulate one outbreak without noise.
    series = iteration_2.make_outbreak_series(3.0, 0.0)
    # Check the normal weeks.
    assert series[:iteration_2.ONSET_WEEK] == [0] * iteration_2.ONSET_WEEK
    # Check the outbreak weeks.
    assert np.allclose(10 ** np.array(series[iteration_2.ONSET_WEEK:]), 3.0)


# Define a test of the baseline.
def test_prepare_signal_measures_level_and_noise(monkeypatch):
    """The normal level is the mean of the quiet weeks (10 cases, so 1 on the log10 scale); the next week, 5, has a rise of 4."""
    # Use 14 baseline weeks, only during this test.
    monkeypatch.setattr(iteration_2, "BASELINE_WEEKS", 14)
    # List fifteen calendar weeks.
    week_labels = [f"2024-W{week}" for week in range(22, 37)]
    # Build the weekly table.
    table = pd.DataFrame({"week_label": week_labels, "log_value": [1.0, 3.0] * 7 + [5.0], "value": [10, 1000] * 7 + [100000]})
    # Measure the level and the noise.
    baseline_mean, noise_sd, monitored = iteration_2.prepare_signal(table, "2024-W22")
    # Check the level.
    assert baseline_mean == 1
    # Check the noise: the standard deviation of the changes divided by the square root of 2.
    assert abs(noise_sd - np.std([2, -2] * 6 + [2], ddof=1) / np.sqrt(2)) < 1e-9
    # Check the only monitored week.
    assert monitored["rise"].tolist() == [4]


# Define a test of the search for the quiet weeks.
def test_find_baseline_takes_the_lowest_weeks(monkeypatch):
    """With two baseline weeks, the lowest pair 1, 1 is found in the third week; the even lower last weeks are left for monitoring."""
    # Use two baseline weeks, only during this test.
    monkeypatch.setattr(iteration_2, "BASELINE_WEEKS", 2)
    # Build a table of seven weeks.
    table = pd.DataFrame({"week_label": ["W1", "W2", "W3", "W4", "W5", "W6", "W7"], "log_value": [5.0, 3.0, 1.0, 1.0, 4.0, 0.0, 0.0]})
    # Check the first baseline week.
    assert iteration_2.find_baseline(table) == "W3"


# Define a test of the start of the real outbreak.
def test_outbreak_starts_at_twice_the_normal_level(monkeypatch):
    """With an outbreak size of 2, the outbreak starts in the first week with a rise of at least log10 of 2, which is 0.301."""
    # Set the severity only during this test.
    monkeypatch.setattr(iteration_2, "OUTBREAK_FACTOR", 2.0)
    # Build a table of six weeks.
    table = pd.DataFrame({"week_label": ["W1", "W2", "W3", "W4", "W5", "W6"], "rise": [0.0, 0.1, 0.2, 0.3, 0.31, 1.0]})
    # Check the first outbreak week.
    assert iteration_2.find_outbreak_start(table) == "W5"


# Define a test of the judgement of an alarm.
def test_alarm_is_right_false_or_missed(monkeypatch):
    """An early alarm is right when the signal stays high until the outbreak, false after four quiet weeks, and no alarm means missed."""
    # Set the outbreak size only during this test.
    monkeypatch.setattr(iteration_2, "OUTBREAK_FACTOR", 2.0)
    # Set the quiet weeks only during this test.
    monkeypatch.setattr(iteration_2, "QUIET_WEEKS", 4)
    # List nine weeks.
    week_labels = [f"W{week}" for week in range(1, 10)]
    # Let the outbreak start in the seventh week.
    cases = pd.DataFrame({"week_label": week_labels, "rise": [0.0] * 6 + [1.0] * 3})
    # Build a signal that stays high from the fifth week on.
    lasting = pd.DataFrame({"week_label": week_labels, "rise": [0.0] * 4 + [1.0] * 5})
    # Build a signal that is high once in the second week and quiet until the outbreak.
    single = pd.DataFrame({"week_label": week_labels, "rise": [0.0, 1.0] + [0.0] * 4 + [1.0] * 3})
    # Choose the simplest detector.
    detector = iteration_2.fixed_threshold_first_alarm
    # Check the right alarm, two weeks early.
    assert iteration_2.judge_alarm(detector, 0.5, lasting, cases, "W7") == ("W5", -2, "right")
    # Check the false alarm.
    assert iteration_2.judge_alarm(detector, 0.5, single, cases, "W7") == ("W2", -5, "false")
    # Check the missed outbreak.
    assert iteration_2.judge_alarm(detector, 5, lasting, cases, "W7") == ("no alarm", None, "missed")
    # Check an alarm that no outbreak has followed yet.
    assert iteration_2.judge_alarm(detector, 0.5, lasting, cases, None) == ("W5", None, "open")


# Define a test of the learned relationship.
def test_wastewater_is_translated_into_cases(monkeypatch):
    """When log10 cases are always twice the log10 wastewater, the correlation is 1 and the translated wastewater equals the cases."""
    # Use two baseline weeks, only during this test.
    monkeypatch.setattr(iteration_2, "BASELINE_WEEKS", 2)
    # List five weeks.
    week_labels = ["W1", "W2", "W3", "W4", "W5"]
    # Build the wastewater table.
    wastewater = pd.DataFrame({"week_label": week_labels, "log_value": [3.0, 2.0, 1.0, 1.5, 4.0]})
    # Build the table of the cases.
    cases = pd.DataFrame({"week_label": week_labels, "log_value": [6.0, 4.0, 2.0, 3.0, 8.0]})
    # Translate the wastewater; the baseline starts in the third week, so the last week is not used for learning.
    translated, correlation = iteration_2.translate_wastewater(wastewater, cases, "W3")
    # Check the correlation.
    assert abs(correlation - 1) < 1e-9
    # Check the translated values, also of the week that was not used.
    assert np.allclose(translated["log_value"], cases["log_value"])


# Define a test of the data files.
def test_both_signals_have_no_missing_week():
    """For every virus, both signals start in the same week and hold the same weeks in a row."""
    # Go through the viruses.
    for virus in iteration_2.VIRUSES:
        # Load both signals.
        signals = iteration_2.load_signals(virus)
        # List the weeks of the wastewater.
        wastewater_weeks = signals["Wastewater"]["week_label"].tolist()
        # List the weeks of the cases.
        case_weeks = signals["Reported cases"]["week_label"].tolist()
        # Count the weeks both have, because one signal can be a week newer.
        n_weeks = min(len(wastewater_weeks), len(case_weeks))
        # Compare them.
        assert wastewater_weeks[:n_weeks] == case_weeks[:n_weeks]


# -----------------------------------------------------------------------------
# 5. Predicted values
# -----------------------------------------------------------------------------

# Define a test of the fading difference.
def test_difference_from_last_year_fades(monkeypatch):
    """Last year the level was 1 in every week, now it is 2: with a fading of 0.9 the next weeks are 1.9 and 1.81, and after 51 weeks it is almost 1 again."""
    # Fix the fading only during this test.
    monkeypatch.setattr(iteration_2, "DIFFERENCE_FADING", 0.9)
    # Predict 51 weeks from a year at level 1 and one week at level 2.
    predictions = iteration_2.predict_season([1.0] * 52 + [2.0], 51)
    # Check the first two weeks.
    assert np.allclose(predictions[:2], [1.9, 1.81])
    # Check the last week.
    assert abs(predictions[50] - 1.0) < 0.01


# Define a test of a season that repeats.
def test_repeating_season_is_predicted_exactly():
    """When every year is the same, the prediction is the next year."""
    # Build a year that rises from 0 to 51.
    year = list(range(52))
    # Check the prediction after two such years and ten more weeks.
    assert iteration_2.predict_season(year + year + year[:10], 5) == year[10:15]


# -----------------------------------------------------------------------------
# 6. Past errors and uncertainty
# -----------------------------------------------------------------------------

# Define a test of the simple guess.
def test_no_change_errors_of_a_straight_line():
    """When the value grows by 1 per week, the guess of no change is wrong by 1 after one week and by 5 after five weeks."""
    # Check one week ahead on 80 weeks: 27 past predictions, each wrong by 1.
    assert iteration_2.past_errors(iteration_2.predict_no_change, list(range(80)), 1) == [1] * 27
    # Check five weeks ahead: four predictions fewer, because the last ones cannot be checked yet.
    assert iteration_2.past_errors(iteration_2.predict_no_change, list(range(80)), 5) == [5] * 23


# Define a test of the typical error.
def test_typical_error_is_a_factor():
    """An error of 1 on the log10 scale is a factor of 10."""
    # Check the factor.
    assert abs(iteration_2.typical_error(iteration_2.predict_no_change, list(range(80)), 1) - 10) < 1e-9


# Define a test of a curve that never surprised.
def test_predictable_curve_has_no_uncertainty():
    """A flat curve is predicted without any range between low and high, also beyond one year."""
    # Go through three weeks ahead.
    for weeks_ahead in [1, 20, 104]:
        # Check both values.
        assert np.allclose(iteration_2.predict_range([2.0] * 120, weeks_ahead), 2.0)
