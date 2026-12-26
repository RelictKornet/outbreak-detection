# =============================================================================
# Test: the website computes the same alarms as the Python method
# -----------------------------------------------------------------------------
# What this file does:
#   Runs website/monitor.js with node on the data the website contains and repeats
#   every step in Python with the detectors, the noise and the calibration of
#   iteration 2: the same baseline and the same alarm weeks for every method and signal,
#   for every virus and for combined viruses. The thresholds may differ slightly, because
#   the browser simulates its own outbreak-free noise.
#
# Agenda:
#   1. Imports
#   2. Running the website version
#   3. Repeating it in Python
#   4. Comparing them
#
# How to run (from the Code folder):
#   python3 -m pytest   (skipped when node is not installed)
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import json to write the data file and read the result of node.
import json
# Import shutil to find node.
import shutil
# Import subprocess to run node.
import subprocess
# Import timedelta to move days.
from datetime import timedelta

# Import numpy for logarithms and the random number generator.
import numpy as np
# Import pytest to skip the test without node.
import pytest

# Import the settings file with every fixed number.
from shared import config
# Import the detectors of iteration 2.
from shared.detectors import SIGNAL_DETECTORS
# Import the functions that load the wastewater curve and the reported cases.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly
# Import the method of iteration 2.
from shared.signal_monitor import calibrate_detector, combine_cases, combine_viruses, fit_baseline, make_calibration_series
# Import the function that collects the data the website contains.
from website.build_site import website_data


# -----------------------------------------------------------------------------
# 2. Running the website version
# -----------------------------------------------------------------------------

# Define a function that runs the website version with node.
def run_website_version(data_file, virus, severity, first_day, last_day):
    """Take the path of the data file, the viruses, the outbreak severity and the date range; return the results of monitor.js for every method and signal."""
    # Run node and catch what it prints.
    finished = subprocess.run(["node", "website/monitor.js", str(data_file), virus, str(severity), first_day, last_day], capture_output=True, text=True, check=True)
    # Read the printed JSON.
    return json.loads(finished.stdout)


# -----------------------------------------------------------------------------
# 3. Repeating it in Python
# -----------------------------------------------------------------------------

# Define a function that loads one signal of several viruses inside a date range.
def signal_in_range(signal, selection, first_day, last_day):
    """Take a signal, a list of viruses and two days as text; return the weekly table with week_label and log_value."""
    # Load the wastewater when it is the signal.
    if signal == "Wastewater":
        # Combine the curves of the viruses.
        table = combine_viruses([load_wastewater_weekly(name) for name in selection])
        # Take log10 of the values, as in iteration 2.
        table["log_value"] = np.log10(table["value"])
    # Load the reported cases otherwise.
    else:
        # Add up the cases of the viruses.
        table = combine_cases([load_cases_weekly(config.CASE_FILE_OF_VIRUS[name]) for name in selection])
        # Take log10 of the cases plus one, as in iteration 2.
        table["log_value"] = np.log10(table["value"] + 1)
        # Move every week from its Sunday to its Wednesday, as the website does.
        table["week_end"] = [week_end - timedelta(days=4) for week_end in table["week_end"]]
    # Write the days as text, so they can be compared with the date range.
    days = table["week_end"].astype(str)
    # Keep the weeks inside the date range.
    return table[(days >= first_day) & (days <= last_day)].reset_index(drop=True)


# Define a function that finds the quietest weeks in a row.
def quietest_weeks(table):
    """Take a weekly table with log_value; return the weeks in a row with the lowest mean, as many as iteration 2 uses as baseline."""
    # Count the baseline weeks of iteration 2.
    n_weeks = config.BASELINE_WEEKS
    # Start an empty list for the means.
    means = []
    # Go through every possible first week.
    for start in range(len(table) - n_weeks + 1):
        # Keep the mean of the weeks in a row.
        means.append(table["log_value"].iloc[start:start + n_weeks].mean())
    # Find the first week with the lowest mean; the tiny number ignores rounding errors.
    start = int(np.argmax(np.array(means) < min(means) + 1e-9))
    # Return these weeks.
    return table.iloc[start:start + n_weeks]


# Define a function that finds all alarms of a detector that starts again after every alarm.
def alarm_weeks(table, z_values, detector, threshold, settings):
    """Take the weekly table, its values in noise units, a detector, its threshold and settings; return the labels of the alarm weeks."""
    # Start an empty list for the alarm weeks.
    labels = []
    # Start with the detector switched off, because a rise that began before the date range cannot be detected.
    start = None
    # Start without quiet weeks.
    quiet_weeks = config.WEBSITE_QUIET_WEEKS
    # Go through the weeks.
    for week in range(len(z_values)):
        # Check whether the signal is back to normal, below half the severity.
        is_quiet = z_values[week] < settings["shift_sd"] / 2
        # Look at the weeks in which the detector is off.
        if start is None:
            # Switch it on in this week when enough quiet weeks have passed and, at the very beginning, this week is quiet.
            if quiet_weeks >= config.WEBSITE_QUIET_WEEKS and (is_quiet or len(labels) > 0):
                # Remember the first week the detector sees.
                start = week
            # Count this quiet week after an alarm.
            elif is_quiet:
                # Add one.
                quiet_weeks = quiet_weeks + 1
            # Start counting again after a week that is not quiet; before the first alarm nothing is counted.
            elif len(labels) > 0:
                # Go back to zero.
                quiet_weeks = 0
        # Check whether the detector raises an alarm in this week, with the weeks since it was switched on.
        if start is not None and detector(z_values[start:week + 1], threshold, settings) == week - start:
            # Keep the week.
            labels.append(table["week_label"].iloc[week])
            # Switch the detector off and wait for quiet weeks.
            start, quiet_weeks = None, 0
    # Return the alarm weeks.
    return labels


# -----------------------------------------------------------------------------
# 4. Comparing them
# -----------------------------------------------------------------------------

# Define the test, skipped when node is not installed.
@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
# Run the test for the first date range of the page and for all data.
@pytest.mark.parametrize("all_data", [False, True])
# Run the test for the severity of iteration 2, the smallest one and a high one.
@pytest.mark.parametrize("severity", [config.OUTBREAK_SEVERITY, config.WEBSITE_SEVERITY_LIMITS[0], 20])
def test_website_matches_python(tmp_path, monkeypatch, severity, all_data):
    """For one severity and one date range: every method, signal and virus selection has the same baseline and alarm weeks, and the threshold is within 0.15."""
    # Collect the data the website contains.
    data = website_data()
    # Write them into a temporary file.
    data_file = tmp_path / "data.json"
    # Save them as JSON.
    data_file.write_text(json.dumps(data))
    # Give the Python version the same severity, only during this test.
    monkeypatch.setattr(config, "OUTBREAK_SEVERITY", severity)
    # Simulate the outbreak-free series of the Python version once.
    normal_series_list = make_calibration_series(np.random.default_rng(config.RANDOM_SEED))
    # List the names of the viruses.
    names = [row[0] for row in config.WEBSITE_VIRUSES]
    # Go through every virus alone, flu with RSV, and all viruses together.
    for selection in [[name] for name in names] + [names[:2], names]:
        # Read the first date range of the page.
        first_day, last_day = data["defaults"]["from"], data["defaults"]["to"]
        # Start with the first week that every virus of this selection has instead.
        if all_data:
            # Take the latest first wastewater week.
            first_day = str(max(load_wastewater_weekly(name)["week_end"].iloc[0] for name in selection))
        # Run the website version and go through its results.
        for website in run_website_version(data_file, ",".join(selection), severity, first_day, last_day):
            # Name the case, so a failure is easy to find.
            case = (selection, website["method"], website["signal"])
            # Load the same signal in Python.
            table = signal_in_range(website["signal"], selection, first_day, last_day)
            # Find the baseline weeks.
            baseline_weeks = quietest_weeks(table)
            # Check that they start in the same week.
            assert website["baseline_first"] == baseline_weeks["week_label"].iloc[0], case
            # Measure level and noise as in iteration 2.
            baseline_mean, noise_sd = fit_baseline(baseline_weeks)
            # Check that both match.
            assert np.allclose([website["baseline_mean"], website["noise_sd"]], [baseline_mean, noise_sd], rtol=1e-9), case
            # Find the threshold as in iteration 2.
            threshold, arl0_weeks, settings = calibrate_detector(website["method"], noise_sd, normal_series_list)
            # Check that the thresholds are close.
            assert abs(website["threshold"] - threshold) < 0.15, case
            # Express the weeks in noise units.
            z_values = ((table["log_value"] - baseline_mean) / noise_sd).tolist()
            # Check that the alarm weeks match; the website's threshold is used, so a value between the two thresholds cannot fail the test.
            assert website["alarm_weeks"] == alarm_weeks(table, z_values, SIGNAL_DETECTORS[website["method"]], website["threshold"], settings), case


# Define a test of the first view of the page, skipped when node is not installed.
@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_known_flu_waves(tmp_path):
    """From December 2023 to December 2026 the CUSUM on wastewater finds the four flu waves, each at most three weeks away from the actual outbreak, and gives no false alarm."""
    # Write the data the website contains into a temporary file.
    data_file = tmp_path / "data.json"
    # Save them as JSON.
    data_file.write_text(json.dumps(website_data()))
    # Run the website version on a fixed date range, so new data do not change the result.
    results = run_website_version(data_file, config.CASE_STUDY_VIRUS, config.OUTBREAK_SEVERITY, "2023-11-29", "2026-12-16")
    # Take the result of the CUSUM on wastewater.
    cusum = [row for row in results if row["method"] == "CUSUM" and row["signal"] == "Wastewater"][0]
    # Check the four alarm years.
    assert [week[:4] for week in cusum["alarm_weeks"]] == ["2023", "2024", "2025", "2026"]
    # Check the delays.
    assert all(abs(row["delay"]) <= 3 for row in cusum["delays"]) and len(cusum["delays"]) == 4
    # Check that there is no false alarm.
    assert cusum["false_alarms"] == 0
