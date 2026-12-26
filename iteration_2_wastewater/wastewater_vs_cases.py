# =============================================================================
# Iteration 2: which detector on which signal finds a flu outbreak best?
# -----------------------------------------------------------------------------
# What this script does:
#   Compares three detectors (fixed threshold, jump rule, CUSUM) on two signals
#   (influenza wastewater, reported influenza cases), all with the same false-alarm
#   budget (ARL0). As in iteration 1, every run has normal weeks, then one outbreak,
#   and ends with the first alarm. The same function fills the matrix twice: first
#   with simulated weeks, then with the real weeks.
#
# Agenda:
#   1. Settings and shared code
#   2. Loading the two signals
#   3. Calibrating every detector to the same ARL0
#   4. Simulating outbreaks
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
# Import the three detectors, the same list the website uses.
from shared.detectors import SIGNAL_DETECTORS as detectors
# Import the functions that load the RKI files.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly
# Import the method shared with the website.
from shared.signal_monitor import make_calibration_series, prepare_monitor
# Import the function that simulates weeks with a flu wave.
from shared.simulation import make_wave_series

# Create the random number generator with a fixed seed so every run gives the same numbers.
rng = np.random.default_rng(config.RANDOM_SEED)


# -----------------------------------------------------------------------------
# 2. Loading the two signals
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


# -----------------------------------------------------------------------------
# 3. Calibrating every detector to the same ARL0
# -----------------------------------------------------------------------------

# Define a function that calibrates all detectors for one signal.
def calibrate_all(signal_table, normal_series_list):
    """Take a weekly table and outbreak-free series; return the monitor dict of every detector (threshold, reached ARL0, settings, noise, monitored weeks)."""
    # Store the calibration of each detector.
    calibration = {}
    # Go through the detectors one by one.
    for detector_name in detectors:
        # Fit the baseline and find the smallest threshold that meets the false-alarm budget.
        calibration[detector_name] = prepare_monitor(signal_table, normal_series_list, detector_name)
    # Return the calibration of all detectors.
    return calibration


# -----------------------------------------------------------------------------
# 4. Simulating outbreaks
# -----------------------------------------------------------------------------

# Define a function that simulates many runs like the real one.
def simulated_runs(start_index, noise_sd):
    """Take the number of normal weeks before the outbreak and the noise of a signal; return a list of simulated runs in noise units (0 = normal level)."""
    # Compute how much the wave rises per week, in noise units.
    rise_per_week = np.log10(config.WAVE_WEEKLY_GROWTH) / noise_sd
    # Start an empty list for the runs.
    runs = []
    # Repeat for the chosen number of simulated outbreaks.
    for run in range(config.N_OUTBREAK_SERIES):
        # Simulate normal weeks followed by a flu wave that starts in the same week as the real one.
        runs.append(make_wave_series(start_index + config.SIMULATED_WAVE_WEEKS, start_index, rise_per_week, rng))
    # Return all runs.
    return runs


# -----------------------------------------------------------------------------
# 5. Filling the matrix
# -----------------------------------------------------------------------------

# Define a function that fills the matrix; it is used in the same way for simulated and for real runs.
def make_matrix(runs, start_index, calibrations):
    """Take the runs of every signal, the position of the outbreak start and the calibrations; return a table with one line per detector."""
    # Start an empty list for the lines of the matrix.
    lines = []
    # Go through the detectors one by one.
    for detector_name in detectors:
        # Start the line with the detector name.
        line = {"Method": detector_name}
        # Go through the signals one by one.
        for name in signals:
            # Take the calibration of this detector.
            calibration = calibrations[name][detector_name]
            # Start an empty list for the delays.
            delays = []
            # Go through all runs of this signal.
            for run in runs[name]:
                # Find the week of the first alarm.
                alarm_week = detectors[detector_name](run, calibration["threshold"], calibration["settings"])
                # Treat "no alarm at all" as an alarm at the end of the run.
                if alarm_week is None:
                    # Use the length of the run as the alarm week.
                    alarm_week = len(run)
                # Store how many weeks after the outbreak start the alarm came (negative = before it).
                delays.append(alarm_week - start_index)
            # Write the median delay, the middle value, because a few very early false alarms hardly move it.
            line[f"{name} delay"] = f"{np.median(delays):+.0f}"
            # Write the share of runs with an alarm before the outbreak start.
            line[f"{name} early alarms"] = f"{100 * np.mean(np.array(delays) < 0):.0f} %"
        # Keep the finished line.
        lines.append(line)
    # Return the lines as a table.
    return pd.DataFrame(lines)


# -----------------------------------------------------------------------------
# 6. Running the experiment
# -----------------------------------------------------------------------------

# Run the whole experiment only when this file is started directly.
if __name__ == "__main__":
    # 6.1 Calibrate every detector and get the weeks of both signals.
    # Simulate the outbreak-free series for calibration once, so every detector is calibrated on the same data.
    normal_series_list = make_calibration_series(rng)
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
        # Calibrate every detector.
        calibrations[name] = calibrate_all(signals[name], normal_series_list)
        # Take the noise and the monitored weeks, which are the same for every detector.
        monitor = calibrations[name]["CUSUM"]
        # Find the position of the official outbreak start (0 = first week after the baseline).
        start_index = monitor["weeks"]["week_label"].tolist().index(config.OUTBREAK_START_WEEK)
        # Take the real weeks as the only real run.
        real[name] = [monitor["weeks"]["z"].tolist()]
        # Simulate runs with the same number of normal weeks and the same noise.
        simulated[name] = simulated_runs(start_index, monitor["noise_sd"])
        # Go through the detectors one by one.
        for detector_name in detectors:
            # Take the calibration of this detector.
            calibration = calibrations[name][detector_name]
            # Print the threshold and the ARL0 it actually reached.
            print(f"  {name:<15} {detector_name:<16} threshold = {calibration['threshold']:.3f}  ARL0 reached = {calibration['arl0_weeks']:6.1f} weeks")

    # 6.2 Fill the same matrix with the simulated and with the real weeks.
    # Fill the matrix with the simulated runs.
    simulation_matrix = make_matrix(simulated, start_index, calibrations)
    # Fill the matrix with the real run, whose early alarms are already visible as a negative delay.
    real_matrix = make_matrix(real, start_index, calibrations)[["Method", "Wastewater delay", "Reported cases delay"]]

    # 6.3 Save and print both matrices.
    # Create the results folder if it does not exist yet.
    Path("iteration_2_wastewater/results").mkdir(parents=True, exist_ok=True)
    # Save the matrix of the simulation.
    simulation_matrix.to_csv("iteration_2_wastewater/results/matrix_simulation.csv", index=False)
    # Save the matrix of the real data.
    real_matrix.to_csv("iteration_2_wastewater/results/matrix_real_data.csv", index=False)
    # Explain how to read both matrices.
    print("\nDelay: weeks from the outbreak start to the first alarm (negative = before it). Early alarms: share of runs with an alarm before the outbreak start.")
    # Print the title of the first matrix.
    print(f"\nMatrix 1: simulation (median of {config.N_OUTBREAK_SERIES} simulated outbreaks)")
    # Print the first matrix without row numbers.
    print(simulation_matrix.to_string(index=False))
    # Print the title of the second matrix.
    print(f"\nMatrix 2: real data (one outbreak, official start {config.OUTBREAK_START_WEEK})")
    # Print the second matrix without row numbers.
    print(real_matrix.to_string(index=False))
