# =============================================================================
# Test: the website computes the same alarms as the Python method
# -----------------------------------------------------------------------------
# What this file does:
#   Runs website/monitor.js with node on the data the website contains, with the
#   default settings, and compares every season with shared/season_monitor.py:
#   the same levels and the same alarm week for every method and signal, for every virus and
#   for combined viruses, and the same predictions to 31 December. The thresholds may
#   differ slightly, because the browser simulates its own outbreak-free noise.
#
# Agenda:
#   1. Imports
#   2. Running both versions
#   3. Comparing them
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

# Import numpy for logarithms and the random number generator.
import numpy as np
# Import pytest to skip the test without node.
import pytest

# Import the settings file with every fixed number.
from shared import config
# Import the detectors of iteration 2.
from shared.detectors import SEASON_DETECTORS
# Import the fit and the prediction of reported cases.
from shared.case_estimate import fit_cases_from_wastewater, join_wastewater_and_cases, predict_cases_rest_of_year
# Import the function that loads the wastewater curve.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly
# Import the season method of iteration 2.
from shared.season_monitor import combine_cases, combine_viruses, make_calibration_series, normal_case_level, predict_rest_of_year, rows_between, run_season
# Import the experiment of iteration 2 to compare its matrix with the one on the website.
from iteration_2_wastewater import wastewater_vs_cases
# Import the function that collects the data the website contains.
from website.build_site import website_data


# -----------------------------------------------------------------------------
# 2. Running both versions
# -----------------------------------------------------------------------------

# Define a function that runs the website version with node.
def run_website_version(data_file, virus, method, signal, severity):
    """Take the path of the data file, a virus, a method, a signal and the outbreak severity; return the season results and the prediction of monitor.js."""
    # Run node and catch what it prints.
    finished = subprocess.run(["node", "website/monitor.js", str(data_file), virus, method, signal, str(severity)], capture_output=True, text=True, check=True)
    # Read the printed JSON.
    return json.loads(finished.stdout)


# Define a function that adds up the reported cases of several viruses and starts where the website starts.
def combined_cases(names):
    """Take a list of viruses; return one weekly table with week_label, week_end, value and log_value (log10 of the cases plus one, as in iteration 2)."""
    # Add up the cases.
    combined = combine_cases([load_cases_weekly(config.CASE_FILE_OF_VIRUS[name]) for name in names])
    # Find the latest first calendar year with wastewater data of these viruses.
    first_year = max(load_wastewater_weekly(name)["week_end"].iloc[0].year for name in names)
    # Keep the weeks from that year on.
    combined = combined[combined["week_label"] >= f"{first_year}-W01"].reset_index(drop=True)
    # Take log10 of the cases plus one.
    combined["log_value"] = np.log10(combined["value"] + 1)
    # Return the table.
    return combined


# -----------------------------------------------------------------------------
# 3. Comparing them
# -----------------------------------------------------------------------------

# Define the test, skipped when node is not installed.
@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
# Run the test for both signals.
@pytest.mark.parametrize("signal", config.WEBSITE_SIGNALS)
# Run the test for the severity of iteration 2, the smallest one and a high one.
@pytest.mark.parametrize("severity", [config.OUTBREAK_SEVERITY, config.WEBSITE_SEVERITY_LIMITS[0], 20])
# Run the test for every method.
@pytest.mark.parametrize("method", list(SEASON_DETECTORS))
def test_website_matches_python(tmp_path, monkeypatch, method, severity, signal):
    """For one method, one severity and one signal, every virus, alone and combined, and every season: same levels and alarm week, threshold within 0.15; same prediction."""
    # Write the data the website contains into a temporary file.
    data_file = tmp_path / "data.json"
    # Save it as JSON.
    data_file.write_text(json.dumps(website_data()))
    # Give the Python version the same severity, only during this test.
    monkeypatch.setattr(config, "OUTBREAK_SEVERITY", severity)
    # Simulate the outbreak-free series of the Python version once.
    normal_series_list = make_calibration_series(np.random.default_rng(config.RANDOM_SEED))
    # List every virus alone, then flu with RSV, then all viruses together.
    names = [row[0] for row in config.WEBSITE_VIRUSES]
    # Collect the selections to compare.
    selections = [[name] for name in names] + [names[:2], names]
    # Go through the selections.
    for selection in selections:
        # Join the names as the website does.
        virus = ",".join(selection)
        # Run the website version.
        website_output = run_website_version(data_file, virus, method, signal, severity)
        # Load and combine the same curves in Python.
        table = combine_viruses([load_wastewater_weekly(name) for name in selection])
        # Take log10 of the values, as in iteration 2.
        table["log_value"] = np.log10(table["value"])
        # Take the wastewater as the signal of the alarm.
        signal_table = table
        # Take the reported cases instead when they are chosen.
        if signal == "Reported cases":
            # Add up the cases of the viruses.
            signal_table = combined_cases(selection)
        # Check that the website shows at least one season.
        assert len(website_output["seasons"]) > 0, virus
        # Go through the seasons the website shows.
        for website_season in website_output["seasons"]:
            # Run the Python version for the same season.
            monitor = run_season(signal_table, website_season["season"], normal_series_list, method)
            # Check that the levels match.
            assert np.allclose(website_season["levels"], monitor["season"]["times_summer_level"].tolist(), rtol=1e-9)
            # Read the start year of the season.
            year = website_season["season"]
            # Add up the reported cases, which define the outbreak for both signals.
            case_table = combined_cases(selection)
            # Compute the number of cases that counts as an outbreak of this severity.
            limit = severity * normal_case_level(combine_cases([load_cases_weekly(config.CASE_FILE_OF_VIRUS[name]) for name in selection]))
            # Take the weeks of the season.
            case_season = rows_between(case_table, f"{year}-W{config.SEASON_FIRST_WEEK}", f"{year + 1}-W{config.SEASON_FIRST_WEEK - 1}")
            # List the weeks that reach it; seasons before the first comparable one have none.
            outbreak_weeks = case_season.loc[(case_season["value"] >= limit) & (year >= config.OUTBREAK_FIRST_SEASON), "week_label"].tolist()
            # Check that the outbreak starts in the first of them, or that there is none.
            assert website_season["outbreak_week"] == (outbreak_weeks[0] if outbreak_weeks else None), (virus, year)
            # Check that the thresholds are close.
            assert abs(website_season["threshold"] - monitor["threshold"]) < 0.15, (virus, website_season["season"])
            # Run the Python detector with the website's threshold, so a value between the two thresholds cannot fail the test.
            alarm_index = SEASON_DETECTORS[method](monitor["season"]["z"].tolist(), website_season["threshold"], monitor["settings"])
            # For the flu seasons and the severity of iteration 2, use Python's own threshold, because the website must show the alarm weeks of the matrix.
            if severity == 2 and virus == config.CASE_STUDY_VIRUS and website_season["season"] in config.RKI_FLU_WAVE_START:
                # Take the alarm of the Python version.
                alarm_index = monitor["alarm_index"]
            # Start with no alarm week.
            python_alarm = None
            # Read it when there is an alarm.
            if alarm_index is not None:
                # Take the label of the alarm week.
                python_alarm = monitor["season"].loc[alarm_index, "week_label"]
            # Check that the alarm weeks match.
            assert website_season["alarm_week"] == python_alarm, (virus, website_season["season"])
            # Show the comparison when pytest runs with -s.
            print(signal, method, severity, virus, website_season["season"], website_season["alarm_week"], monitor["alarm_index"], round(website_season["threshold"], 3), round(monitor["threshold"], 3))
        # Predict the rest of the year in Python with the default trend weeks.
        python_prediction = predict_rest_of_year(table, config.WEBSITE_TREND_WEEKS_USED)
        # Check that both predict the same weeks.
        assert [row[0] for row in website_output["prediction"]] == [row[0] for row in python_prediction], virus
        # Check that both predict the same values.
        assert np.allclose([row[2] for row in website_output["prediction"]], [row[2] for row in python_prediction], rtol=1e-9), virus
        # Start an empty dict for the predicted reported cases, added up over the viruses.
        python_cases = {}
        # Go through the viruses of this selection.
        for name in selection:
            # Fit the cases to the wastewater of this virus.
            fit = fit_cases_from_wastewater(join_wastewater_and_cases(name))
            # Go through the predicted weeks.
            for week_label, sunday, value in predict_cases_rest_of_year(load_wastewater_weekly(name), fit, config.WEBSITE_TREND_WEEKS_USED):
                # Add the cases of this virus.
                python_cases[week_label] = python_cases.get(week_label, 0) + value
        # Check that both predict the reported cases for the same weeks.
        assert [row[0] for row in website_output["cases_prediction"]] == list(python_cases), virus
        # Check that both predict the same reported cases.
        assert np.allclose([row[1] for row in website_output["cases_prediction"]], list(python_cases.values()), rtol=1e-9), virus
    # Check that the website opens with flu, the virus of iteration 2.
    assert website_data()["defaults"]["virus"] == config.CASE_STUDY_VIRUS


# Define the test of the matrix, skipped when node is not installed.
@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_matrix_matches_iteration_2(tmp_path):
    """With the default settings, the website's matrix equals the real-data matrix of iteration 2 when both measure from the same outbreak week."""
    # Write the data the website contains into a temporary file.
    data_file = tmp_path / "data.json"
    # Save it as JSON.
    data_file.write_text(json.dumps(website_data()))
    # Run the website version with its default settings.
    website_output = run_website_version(data_file, config.CASE_STUDY_VIRUS, config.WEBSITE_DEFAULT_METHOD, config.WEBSITE_SIGNALS[0], config.OUTBREAK_SEVERITY)
    # Store the week in which the outbreak starts on the website, for every season.
    outbreak_weeks = {season["season"]: season["outbreak_week"] for season in website_output["seasons"]}
    # Simulate the outbreak-free series for calibration.
    normal_series_list = make_calibration_series(np.random.default_rng(config.RANDOM_SEED))
    # Start empty dicts for the outbreak positions, the calibrations and the real weeks.
    start_indexes, calibrations, real = {}, {}, {}
    # Go through the signals of iteration 2.
    for name, table in wastewater_vs_cases.signals.items():
        # Go through its seasons.
        for season in wastewater_vs_cases.seasons:
            # Calibrate every method.
            calibrations[(name, season)] = wastewater_vs_cases.calibrate_all(table, season, normal_series_list)
            # Take the numbers of one method, whose weeks are the same for all.
            monitor = calibrations[(name, season)]["CUSUM"]
            # Find the position of the outbreak week in the season.
            start_indexes[season] = monitor["season"]["week_label"].tolist().index(outbreak_weeks[season])
            # Take the real weeks.
            real[(name, season)] = wastewater_vs_cases.real_runs(table, monitor)
    # Fill the matrix with the function of iteration 2.
    python_matrix = wastewater_vs_cases.make_matrix(real, start_indexes, calibrations).set_index("Method")
    # Go through the cells of the website, one entry per method and signal.
    for entry in website_output["matrix"]:
        # Go through the seasons of iteration 2.
        for season in wastewater_vs_cases.seasons:
            # Check that the delay is the same.
            assert f"{entry['delays'][str(season)]:+d}" == python_matrix.loc[entry["method"], f"{entry['signal']} {wastewater_vs_cases.season_name(season)}"], entry
        # Collect the false alarms after the seasons of iteration 2.
        false_alarms = [entry["falseAlarms"][str(season)] for season in wastewater_vs_cases.seasons]
        # Check that their share is the same.
        assert f"{100 * np.mean(false_alarms):.0f} %" == python_matrix.loc[entry["method"], f"{entry['signal']} false alarms"], entry
