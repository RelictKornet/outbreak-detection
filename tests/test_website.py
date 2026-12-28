# =============================================================================
# Test: the website shows the results of iteration 2
# -----------------------------------------------------------------------------
# What this file does:
#   Checks that the website finds the same alarms as iteration 2, that a change in
#   iteration 2 changes the website, and that alarms are matched to outbreaks
#   correctly. Only one virus and one setting are computed, to keep the test short.
#
# Agenda:
#   1. Imports
#   2. Same results as iteration 2
#   3. Alarms and outbreaks
#   4. Estimated cases
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import date to check a day.
from datetime import date

# Import pandas to build small weekly tables.
import pandas as pd

# Import iteration 2.
from iteration_2_wastewater import wastewater_vs_cases as iteration_2
# Import the computations of the website.
from website import site_data


# -----------------------------------------------------------------------------
# 2. Same results as iteration 2
# -----------------------------------------------------------------------------

# Define a function that computes the website results of influenza for the settings of iteration 2 only.
def flu_results(monkeypatch):
    """Take the pytest tool for temporary changes; return the website results of influenza."""
    # Use only the severity of iteration 2.
    monkeypatch.setattr(site_data, "SEVERITIES", [iteration_2.OUTBREAK_SEVERITY])
    # Use only the false-alarm budget of iteration 2.
    monkeypatch.setattr(site_data, "ARL0_CHOICES", [iteration_2.ARL0_TARGET_WEEKS])
    # Load the wastewater.
    wastewater = iteration_2.load_wastewater(iteration_2.VIRUS)
    # Load the cases.
    cases = iteration_2.load_cases(iteration_2.CASES_FILE)
    # Compute the results.
    results, outbreaks = site_data.all_results(wastewater, cases, iteration_2.BASELINE_FIRST_WEEK)
    # Return the results.
    return results


# Define a function that names one setting as the website does.
def setting_key(signal, method):
    """Take a signal and a detector name; return the name of the result with the severity and the budget of iteration 2."""
    # Join the four parts.
    return f"{signal}|{method}|{iteration_2.OUTBREAK_SEVERITY:g}|{iteration_2.ARL0_TARGET_WEEKS}"


# Define a test that compares the first alarms.
def test_first_alarms_match_iteration_2(monkeypatch):
    """For both signals and every detector, the first alarm on the website is the alarm in the result table of iteration 2."""
    # Compute the website results.
    results = flu_results(monkeypatch)
    # Read the result table of iteration 2.
    table = pd.read_csv(iteration_2.RESULTS_FOLDER / "matrix_real_data.csv")
    # Go through its rows.
    for index in range(len(table)):
        # Take one row.
        row = table.iloc[index]
        # Look up the same setting on the website.
        result = results[setting_key(row["Signal"], row["Method"])]
        # Check that the alarm is in the same week.
        assert result["alarms"][0][0] == str(site_data.wednesday(row["Alarm week"]))


# Define a test that changes a detector of iteration 2.
def test_change_in_iteration_2_changes_the_website(monkeypatch):
    """When the CUSUM of iteration 2 is replaced by a rule without alarms, the website shows no CUSUM alarms."""
    # Define a detector that never raises an alarm.
    def silent_detector(rises, threshold, severity):
        """Take the usual inputs; return None."""
        # Return no alarm.
        return None

    # Replace the CUSUM only during this test.
    monkeypatch.setitem(iteration_2.detectors, "CUSUM", silent_detector)
    # Compute the website results.
    results = flu_results(monkeypatch)
    # Check that the CUSUM alarms are gone.
    assert results[setting_key("Wastewater", "CUSUM")]["alarms"] == []
    # Check that the other detector still finds outbreaks.
    assert len(results[setting_key("Wastewater", "Fixed threshold")]["alarms"]) > 0


# -----------------------------------------------------------------------------
# 3. Alarms and outbreaks
# -----------------------------------------------------------------------------

# Define a test of the calendar.
def test_wednesday_of_a_week():
    """The Wednesday of week 53 of 2026 is 30 December 2026."""
    # Check the day.
    assert site_data.wednesday("2026-W53") == date(2026, 12, 30)


# Define a test with two alarms.
def test_detector_starts_again_after_four_quiet_weeks():
    """Two rises with four quiet weeks between them are two alarms, with three quiet weeks they are one."""
    # Take the fixed threshold.
    detector = iteration_2.fixed_threshold_first_alarm
    # Check four quiet weeks; the detector restarts in the week after them.
    assert site_data.find_alarms([0, 1, 1, 0, 0, 0, 0, 1, 0], detector, 0.2, 2.0) == [[1, 2], [7, 7]]
    # Check three quiet weeks.
    assert site_data.find_alarms([0, 1, 1, 0, 0, 0, 1, 0, 0], detector, 0.2, 2.0) == [[1, 6]]


# Define a test of the actual outbreaks.
def test_outbreak_is_twice_the_normal_level():
    """With 10 cases in quiet weeks and severity 2, an outbreak has at least 20 cases."""
    # Find the outbreaks.
    limit, outbreaks = site_data.find_outbreaks([10, 10, 10, 10, 100, 100, 10, 10], 2.0)
    # Check the limit.
    assert limit == 20
    # Check the weeks.
    assert outbreaks == [[4, 5]]


# Define a test of delays and false alarms.
def test_delays_and_false_alarms():
    """An alarm two weeks before an outbreak has the delay -2, an alarm without outbreak is false, an outbreak without alarm is missed."""
    # Set two alarms.
    alarms = [["2025-W10", "2025-W20"], ["2025-W30", "2025-W31"]]
    # Set two outbreaks.
    outbreaks = [["2025-W12", "2025-W18"], ["2025-W40", "2025-W45"]]
    # Measure the delays.
    delays = site_data.measure_delays(alarms, outbreaks)
    # Check the first delay.
    assert delays[0][2] == -2
    # Check the missed outbreak.
    assert delays[1][2] is None
    # Check that only the second alarm is false.
    assert site_data.find_false_alarms(alarms, outbreaks, False) == [str(site_data.wednesday("2025-W30"))]
    # Check that it is not called false while it is still going on.
    assert site_data.find_false_alarms(alarms, outbreaks, True) == []


# -----------------------------------------------------------------------------
# 4. Estimated cases
# -----------------------------------------------------------------------------

# Define a test with an exact rule.
def test_estimate_recovers_an_exact_rule():
    """When the cases are always the wastewater value squared times 10, a newest value of 100 gives 100000 cases."""
    # List three weeks.
    week_labels = ["2024-W01", "2024-W02", "2024-W03"]
    # Build the wastewater table.
    wastewater = pd.DataFrame({"week_label": week_labels, "value": [1.0, 10.0, 100.0]})
    # Build the table of the cases.
    cases = pd.DataFrame({"week_label": week_labels, "per_100k": [10.0, 1000.0, 100000.0]})
    # Check the estimate.
    assert abs(site_data.estimate_cases(wastewater, cases) - 100000) < 0.01
