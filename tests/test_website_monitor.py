# =============================================================================
# Test: the website computes the same alarms as the Python method
# -----------------------------------------------------------------------------
# What this file does:
#   Runs website/monitor.js with node on the data the website contains, with the
#   default settings, and compares every season with shared/season_monitor.py:
#   the same levels and the same alarm week for every method, for every virus and
#   for combined viruses, and the same prediction to 31 December. The thresholds may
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
# Import the function that loads the wastewater curve.
from shared.rki_data import load_wastewater_weekly
# Import the season method of iteration 2.
from shared.season_monitor import combine_viruses, make_calibration_series, predict_rest_of_year, run_season
# Import the function that collects the data the website contains.
from website.build_site import website_data


# -----------------------------------------------------------------------------
# 2. Running both versions
# -----------------------------------------------------------------------------

# Define a function that runs the website version with node.
def run_website_version(data_file, virus, method):
    """Take the path of the data file, a virus and a method; return the season results and the prediction of monitor.js."""
    # Run node and catch what it prints.
    finished = subprocess.run(["node", "website/monitor.js", str(data_file), virus, method], capture_output=True, text=True, check=True)
    # Read the printed JSON.
    return json.loads(finished.stdout)


# -----------------------------------------------------------------------------
# 3. Comparing them
# -----------------------------------------------------------------------------

# Define the test, skipped when node is not installed.
@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
# Run the test once for every method.
@pytest.mark.parametrize("method", list(SEASON_DETECTORS))
def test_website_matches_python(tmp_path, method):
    """For one method, every virus, alone and combined, and every season: same levels and alarm week, threshold within 0.15; same prediction."""
    # Write the data the website contains into a temporary file.
    data_file = tmp_path / "data.json"
    # Save it as JSON.
    data_file.write_text(json.dumps(website_data()))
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
        website_output = run_website_version(data_file, virus, method)
        # Load and combine the same curves in Python.
        table = combine_viruses([load_wastewater_weekly(name) for name in selection])
        # Take log10 of the values, as in iteration 2.
        table["log_value"] = np.log10(table["value"])
        # Go through the seasons the website shows.
        for website_season in website_output["seasons"]:
            # Run the Python version for the same season.
            monitor = run_season(table, website_season["season"], normal_series_list, method)
            # Check that the levels match.
            assert np.allclose(website_season["levels"], monitor["season"]["times_summer_level"].tolist(), rtol=1e-9)
            # Check that the thresholds are close.
            assert abs(website_season["threshold"] - monitor["threshold"]) < 0.15, (virus, website_season["season"])
            # Run the Python detector with the website's threshold, so a value between the two thresholds cannot fail the test.
            alarm_index = SEASON_DETECTORS[method](monitor["season"]["z"].tolist(), website_season["threshold"], monitor["settings"])
            # For the flu seasons of iteration 2, use Python's own threshold, because the website must show the alarm weeks of the matrix.
            if virus == config.CASE_STUDY_VIRUS and website_season["season"] in config.RKI_FLU_WAVE_START:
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
            print(method, virus, website_season["season"], website_season["alarm_week"], monitor["alarm_index"], round(website_season["threshold"], 3), round(monitor["threshold"], 3))
        # Predict the rest of the year in Python with the default trend weeks.
        python_prediction = predict_rest_of_year(table, config.WEBSITE_TREND_WEEKS_USED)
        # Check that both predict the same weeks.
        assert [row[0] for row in website_output["prediction"]] == [row[0] for row in python_prediction], virus
        # Check that both predict the same values.
        assert np.allclose([row[2] for row in website_output["prediction"]], [row[2] for row in python_prediction], rtol=1e-9), virus
    # Check that the website opens with flu, the virus of iteration 2.
    assert website_data()["defaults"]["virus"] == config.CASE_STUDY_VIRUS
