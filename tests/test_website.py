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
from website.load_notebook import iteration_2
# Import the computations of the website.
from website import site_data


# -----------------------------------------------------------------------------
# 2. Same results as iteration 2
# -----------------------------------------------------------------------------

# Define a function that computes the website results of influenza for the settings of iteration 2 only.
def flu_results(monkeypatch):
    """Take the pytest tool for temporary changes; return the website results of influenza."""
    # Use only the severity of iteration 2.
    monkeypatch.setattr(site_data, "SEVERITIES", [iteration_2.OUTBREAK_FACTOR])
    # Use only the false-alarm budget of iteration 2.
    monkeypatch.setattr(site_data, "ARL0_CHOICES", [iteration_2.ARL0_TARGET_WEEKS])
    # Load both signals.
    signals = iteration_2.load_signals("Influenza A+B")
    # Search the baseline.
    baseline_first_week = iteration_2.find_baseline(signals["Wastewater"])
    # Compute the results.
    results, outbreaks = site_data.all_results(signals["Wastewater"], signals["Reported cases"], baseline_first_week)
    # Return the results.
    return results


# Define a function that names one setting as the website does.
def setting_key(signal, method):
    """Take a signal and a detector name; return the name of the result with the severity and the budget of iteration 2."""
    # Join the four parts.
    return f"{signal}|{method}|{iteration_2.OUTBREAK_FACTOR:g}|{iteration_2.ARL0_TARGET_WEEKS}"


# Define a test that compares the first alarms.
def test_first_alarms_match_iteration_2(monkeypatch):
    """For both signals and every detector, the first alarm on the website is the first alarm of iteration 2."""
    # Compute the website results.
    results = flu_results(monkeypatch)
    # Load both signals.
    signals = iteration_2.load_signals("Influenza A+B")
    # Search the baseline.
    baseline_first_week = iteration_2.find_baseline(signals["Wastewater"])
    # Translate the wastewater as iteration 2 does.
    signals["Wastewater"], correlation = iteration_2.translate_wastewater(signals["Wastewater"], signals["Reported cases"], baseline_first_week)
    # Go through the signals.
    for signal in signals:
        # Prepare the signal as iteration 2 does.
        baseline_mean, noise_sd, monitored = iteration_2.prepare_signal(signals[signal], baseline_first_week)
        # Calibrate the detectors as iteration 2 does.
        thresholds = site_data.calibrate_detectors(noise_sd)
        # Go through the detectors.
        for method in iteration_2.detectors:
            # Find the first alarm of iteration 2.
            alarm_week = iteration_2.detectors[method](monitored["rise"].tolist(), thresholds[method])
            # Start with no expected alarm.
            expected = []
            # Check whether there is one.
            if alarm_week is not None:
                # Look up its day.
                expected = [str(site_data.wednesday(monitored["week_label"].iloc[alarm_week]))]
            # Compare it with the first alarm of the website.
            assert [alarm[0] for alarm in results[setting_key(signal, method)]["alarms"][:1]] == expected


# Define a test of the settings the website changes for a moment.
def test_website_restores_the_settings_of_iteration_2(monkeypatch):
    """After computing the results of severity 3, iteration 2 has its own severity again."""
    # Remember the severity.
    own_severity = iteration_2.OUTBREAK_FACTOR
    # Compute only one severity, which differs from the own one.
    monkeypatch.setattr(site_data, "SEVERITIES", [own_severity + 1])
    # Compute only one budget.
    monkeypatch.setattr(site_data, "ARL0_CHOICES", [iteration_2.ARL0_TARGET_WEEKS])
    # Load both signals.
    signals = iteration_2.load_signals("RSV A+B")
    # Compute the results.
    site_data.all_results(signals["Wastewater"], signals["Reported cases"], iteration_2.find_baseline(signals["Wastewater"]))
    # Check the severity.
    assert iteration_2.OUTBREAK_FACTOR == own_severity


# Define a test that changes a detector of iteration 2.
def test_change_in_iteration_2_changes_the_website(monkeypatch):
    """When the CUSUM of iteration 2 is replaced by a rule without alarms, the website shows no CUSUM alarms."""
    # Define a detector that never raises an alarm.
    def silent_detector(rises, threshold):
        """Take the usual inputs; return None."""
        # Return no alarm.
        return None

    # Replace the CUSUM only during this test.
    monkeypatch.setitem(iteration_2.detectors, "CUSUM", silent_detector)
    # Compute the website results.
    results = flu_results(monkeypatch)
    # Check that the CUSUM alarms are gone.
    assert results[setting_key("Wastewater", "CUSUM")]["alarms"] == []


# -----------------------------------------------------------------------------
# 3. Alarms and outbreaks
# -----------------------------------------------------------------------------

# Define a test of the calendar.
def test_wednesday_of_a_week():
    """The Wednesday of week 53 of 2026 is 30 December 2026."""
    # Check the day.
    assert site_data.wednesday("2026-W53") == date(2026, 12, 30)


# Define a test with two alarms.
def test_detector_starts_again_after_four_quiet_weeks(monkeypatch):
    """Two rises with four quiet weeks between them are two alarms, with three quiet weeks they are one."""
    # Set the severity only during this test.
    monkeypatch.setattr(iteration_2, "OUTBREAK_FACTOR", 2.0)
    # Take the fixed threshold.
    detector = iteration_2.fixed_threshold_first_alarm
    # Check four quiet weeks; the detector restarts in the week after them.
    assert site_data.find_alarms([0, 1, 1, 0, 0, 0, 0, 1, 0], detector, 0.2) == [[1, 2], [7, 7]]
    # Check three quiet weeks.
    assert site_data.find_alarms([0, 1, 1, 0, 0, 0, 1, 0, 0], detector, 0.2) == [[1, 6]]


# Define a test of the actual outbreaks.
def test_outbreak_is_twice_the_normal_level(monkeypatch):
    """With 10 cases in quiet weeks and severity 2, an outbreak has at least 20 cases."""
    # Set the severity only during this test.
    monkeypatch.setattr(iteration_2, "OUTBREAK_FACTOR", 2.0)
    # Find the outbreaks for a normal level of 10, which is 1 on the log10 scale.
    limit, outbreaks = site_data.find_outbreaks([10, 10, 10, 10, 100, 100, 10, 10], 1)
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
