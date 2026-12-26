# =============================================================================
# Iteration 2: which detector on which signal finds a flu wave best?
# -----------------------------------------------------------------------------
# What this script does:
#   Compares three detectors (fixed threshold, jump rule, CUSUM) on two signals
#   (influenza wastewater, reported influenza cases), all with the same false-alarm
#   budget (ARL0). It fills the same matrix twice with the same function: first with
#   simulated flu seasons, then with the real flu seasons.
#
# Agenda:
#   1. Settings and shared code
#   2. Choosing the signals, the detectors and the seasons
#   3. Calibrating every detector to the same ARL0
#   4. Getting the real and the simulated weeks
#   5. Filling the matrix
#   6. Running the experiment
#
# How to run:
#   Click the run button in VS Code, or type: python3 iteration_2_wastewater/wastewater_vs_cases.py
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import os to set the folder the script works in.
import os
# Import sys to tell Python where the shared code files are.
import sys
# Import Path to find the Code folder and to create the results folder.
from pathlib import Path

# Import numpy for logarithms, the median and the random number generator.
import numpy as np
# Import pandas for tables.
import pandas as pd

# Find the Code folder, one level above iteration_2_wastewater/.
code_folder = Path(__file__).resolve().parent.parent
# Work in the Code folder, so the data files are found no matter which folder is open in the editor.
os.chdir(code_folder)
# Add the Code folder to the places Python looks for code files.
sys.path.append(str(code_folder))

# Import the settings file with every fixed number.
from shared import config
# Import the one shared calibration function.
from shared.calibration import calibrate_threshold
# Import the three detectors from the shared detector file.
from shared.detectors import fixed_threshold_first_alarm, jump_rule_first_alarm, normal_cusum_first_alarm
# Import the functions that load the RKI files.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly
# Import the season method shared with the website.
from shared.season_monitor import make_calibration_series, rows_between, run_season
# Import the functions that simulate weeks without and with a flu wave.
from shared.simulation import make_standard_normal_series, make_wave_series

# Create the random number generator with a fixed seed so every run gives the same numbers.
rng = np.random.default_rng(config.RANDOM_SEED)


# -----------------------------------------------------------------------------
# 2. Choosing the signals, the detectors and the seasons
# -----------------------------------------------------------------------------

# Store the weekly table of each signal under a readable name.
signals = {}
# Add the national influenza wastewater curve.
signals["Wastewater"] = load_wastewater_weekly(config.CASE_STUDY_VIRUS)
# Add the reported influenza cases.
signals["Reported cases"] = load_cases_weekly(config.FLU_CASES_FILE)
# Take log10 of the wastewater values, so a doubling is always the same step.
signals["Wastewater"]["log_value"] = np.log10(signals["Wastewater"]["value"])
# Take log10 of the cases plus one, because a week can have zero cases.
signals["Reported cases"]["log_value"] = np.log10(signals["Reported cases"]["value"] + 1)

# Store each detector function under a readable name.
detectors = {}
# Add the fixed-threshold rule.
detectors["Fixed threshold"] = fixed_threshold_first_alarm
# Add the jump rule.
detectors["Jump rule"] = jump_rule_first_alarm
# Add the CUSUM.
detectors["CUSUM"] = normal_cusum_first_alarm

# Start an empty list for the start years of the seasons to compare.
seasons = []
# Go through the seasons for which RKI has published the official start of the flu wave.
for season_year in config.RKI_FLU_WAVE_START:
    # Use a season only when the summer after it is over, because that summer is checked for false alarms.
    if signals["Wastewater"]["week_label"].max() >= f"{season_year + 1}-W{config.SEASON_FIRST_WEEK}":
        # Keep the season.
        seasons.append(season_year)


# Define a function that writes a season the usual way.
def season_name(season_year):
    """Take the start year of a season; return its name, for example "2025/26"."""
    # Join the start year and the last two digits of the next year.
    return f"{season_year}/{str(season_year + 1)[2:]}"


# -----------------------------------------------------------------------------
# 3. Calibrating every detector to the same ARL0
# -----------------------------------------------------------------------------

# Define a function that calibrates all detectors for one signal and season.
def calibrate_all(monitor, normal_series_list):
    """Take the monitor dict of one season and outbreak-free series; return the threshold, the reached ARL0 and the settings of every detector."""
    # Store the calibration of each detector.
    calibration = {}
    # Go through the detectors one by one.
    for detector_name in detectors:
        # Give every detector the size of a doubling in noise units; only the CUSUM uses it.
        settings = {"shift_sd": monitor["shift_sd"]}
        # Find the smallest threshold that meets the false-alarm budget.
        threshold, arl0_weeks = calibrate_threshold(detectors[detector_name], settings, normal_series_list, config.ARL0_TARGET_WEEKS, 0.0, config.MAX_CUSUM_THRESHOLD, False, config.N_BISECTION_STEPS)
        # Store the three results.
        calibration[detector_name] = {"threshold": threshold, "arl0_weeks": arl0_weeks, "settings": settings}
    # Return the calibration of all detectors.
    return calibration


# -----------------------------------------------------------------------------
# 4. Getting the real and the simulated weeks
# -----------------------------------------------------------------------------
# Both functions return the same thing: a list of runs. Each run holds the weeks of one
# flu season and of the summer after it, in noise units (0 = normal summer level).

# Define a function that returns the real weeks of one signal and season.
def real_runs(signal_table, monitor):
    """Take a weekly table and the monitor dict of one season; return a list with one run: the real season and the real summer after it."""
    # Read the year of the summer after the season.
    next_year = monitor["season_year"] + 1
    # Take the weeks of that summer.
    summer = rows_between(signal_table, f"{next_year}-W{config.BASELINE_FIRST_WEEK}", f"{next_year}-W{config.SEASON_FIRST_WEEK - 1}")
    # Express the summer weeks in noise units, as run_season did for the season.
    summer_z = (summer["log_value"] - monitor["baseline_mean"]) / monitor["noise_sd"]
    # Return the only real run.
    return [{"season": monitor["season"]["z"].tolist(), "summer": summer_z.tolist()}]


# Define a function that simulates many seasons like the real one.
def simulated_runs(real_run, start_index, monitor):
    """Take the real run, the week of the wave start and the monitor dict; return a list of simulated runs with the same length, wave start and noise."""
    # Compute how much the wave rises per week, in noise units.
    rise_per_week = np.log10(config.WAVE_WEEKLY_GROWTH) / monitor["noise_sd"]
    # Start an empty list for the runs.
    runs = []
    # Repeat for the chosen number of simulated seasons.
    for run in range(config.N_OUTBREAK_SERIES):
        # Simulate a season with a flu wave that starts in the same week as the real one.
        season = make_wave_series(len(real_run["season"]), start_index, rise_per_week, rng)
        # Simulate a summer without any wave.
        summer = make_standard_normal_series(len(real_run["summer"]), rng)
        # Keep both parts.
        runs.append({"season": season, "summer": summer})
    # Return all runs.
    return runs


# -----------------------------------------------------------------------------
# 5. Filling the matrix
# -----------------------------------------------------------------------------

# Define a function that fills the matrix; it is used in the same way for simulated and for real runs.
def make_matrix(runs, start_indexes, calibrations):
    """Take the runs, the wave starts and the calibrations of every signal and season; return a table with one line per detector."""
    # Start an empty list for the lines of the matrix.
    lines = []
    # Go through the detectors one by one.
    for detector_name in detectors:
        # Start the line with the detector name.
        line = {"Method": detector_name}
        # Go through the signals one by one.
        for name in signals:
            # Start an empty list that notes for each summer whether there was a false alarm.
            false_alarms = []
            # Go through the seasons one by one.
            for season_year in seasons:
                # Take the calibration of this detector.
                calibration = calibrations[(name, season_year)][detector_name]
                # Start an empty list for the delays.
                delays = []
                # Go through all runs of this signal and season.
                for run in runs[(name, season_year)]:
                    # Find the week of the first alarm in the season.
                    alarm_week = detectors[detector_name](run["season"], calibration["threshold"], calibration["settings"])
                    # Treat "no alarm at all" as an alarm at the end of the season.
                    if alarm_week is None:
                        # Use the season length as the alarm week.
                        alarm_week = len(run["season"])
                    # Store how many weeks after the wave start the alarm came (negative = before it).
                    delays.append(alarm_week - start_indexes[season_year])
                    # Look for an alarm in the summer, which is a false alarm because there is no flu wave.
                    summer_alarm = detectors[detector_name](run["summer"], calibration["threshold"], calibration["settings"])
                    # Note whether there was one.
                    false_alarms.append(summer_alarm is not None)
                # Write the median delay, the middle value, because a few very early false alarms hardly move it.
                line[f"{name} {season_name(season_year)}"] = f"{np.median(delays):+.0f}"
            # Write the share of summers with a false alarm.
            line[f"{name} false alarms"] = f"{100 * np.mean(false_alarms):.0f} %"
        # Keep the finished line.
        lines.append(line)
    # Return the lines as a table.
    return pd.DataFrame(lines)


# -----------------------------------------------------------------------------
# 6. Running the experiment
# -----------------------------------------------------------------------------

# Run the whole experiment only when this file is started directly.
if __name__ == "__main__":
    # 6.1 Calibrate every detector and get the weeks of every signal and season.
    # Simulate the outbreak-free series for calibration once, so every detector is calibrated on the same data.
    normal_series_list = make_calibration_series(rng)
    # Store the position of the official wave start in each season (0 = week 40).
    start_indexes = {}
    # Store the calibrations.
    calibrations = {}
    # Store the simulated runs.
    simulated = {}
    # Store the real runs.
    real = {}
    # Print the title of the calibration results.
    print(f"Calibration: every detector must reach ARL0 >= {config.ARL0_TARGET_WEEKS} weeks on outbreak-free data")
    # Go through the signals one by one.
    for name in signals:
        # Go through the seasons one by one.
        for season_year in seasons:
            # Fit the normal level and the noise from the summer before, and express the season in noise units.
            monitor = run_season(signals[name], season_year, normal_series_list)
            # Find the position of RKI's official wave start in the season.
            start_indexes[season_year] = monitor["season"]["week_label"].tolist().index(config.RKI_FLU_WAVE_START[season_year])
            # Calibrate every detector.
            calibrations[(name, season_year)] = calibrate_all(monitor, normal_series_list)
            # Take the real weeks.
            real[(name, season_year)] = real_runs(signals[name], monitor)
            # Simulate seasons with the same length, wave start and noise.
            simulated[(name, season_year)] = simulated_runs(real[(name, season_year)][0], start_indexes[season_year], monitor)
            # Go through the detectors one by one.
            for detector_name in detectors:
                # Take the calibration of this detector.
                calibration = calibrations[(name, season_year)][detector_name]
                # Print the threshold and the ARL0 it actually reached.
                print(f"  {name:<15} {season_name(season_year)} {detector_name:<16} threshold = {calibration['threshold']:.3f}  ARL0 reached = {calibration['arl0_weeks']:6.1f} weeks")

    # 6.2 Fill the same matrix with the simulated and with the real seasons.
    # Fill the matrix with the simulated seasons.
    simulation_matrix = make_matrix(simulated, start_indexes, calibrations)
    # Fill the matrix with the real seasons.
    real_matrix = make_matrix(real, start_indexes, calibrations)

    # 6.3 Save and print both matrices.
    # Create the results folder if it does not exist yet.
    Path("iteration_2_wastewater/results").mkdir(parents=True, exist_ok=True)
    # Save the matrix of the simulation.
    simulation_matrix.to_csv("iteration_2_wastewater/results/matrix_simulation.csv", index=False)
    # Save the matrix of the real data.
    real_matrix.to_csv("iteration_2_wastewater/results/matrix_real_data.csv", index=False)
    # Explain how to read both matrices.
    print("\nSeason columns: weeks from the wave start to the alarm (negative = before it). False alarms: share of summers with an alarm.")
    # Print the title of the first matrix.
    print(f"\nMatrix 1: simulation (median of {config.N_OUTBREAK_SERIES} simulated seasons per column)")
    # Print the first matrix without row numbers.
    print(simulation_matrix.to_string(index=False))
    # Print the title of the second matrix.
    print("\nMatrix 2: real data (one real season per column, wave start = RKI's official start)")
    # Print the second matrix without row numbers.
    print(real_matrix.to_string(index=False))
