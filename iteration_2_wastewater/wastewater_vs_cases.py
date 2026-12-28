# =============================================================================
# Iteration 2: fair comparison of outbreak detectors on wastewater and cases
# -----------------------------------------------------------------------------
# What this script does:
#   Repeats iteration 1 for two real signals: influenza virus in wastewater and
#   reported influenza cases. Every detector gets the same false-alarm budget
#   (ARL0), then the delay is measured on simulated and on real outbreaks. The
#   website imports the settings and functions of this file.
#
# Agenda (parts 1 to 5 as in iteration 1, part 6 is new):
#   1. Settings
#   2. Detectors
#   3. Simulating weekly values
#   4. Calibrating every detector to the same ARL0
#   5. Measuring the detection delay
#   6. Loading the real data
#   7. Running the experiment
#
# How to run:
#   Click the run button in VS Code, or type: python3 iteration_2_wastewater/wastewater_vs_cases.py
# =============================================================================

# Import Path to find the data files next to this folder.
from pathlib import Path

# Import numpy to draw random numbers and to take logarithms.
import numpy as np
# Import pandas to read the data files and to save the results.
import pandas as pd


# -----------------------------------------------------------------------------
# 1. Settings
# -----------------------------------------------------------------------------

# Set the false-alarm budget: on average one false alarm per 52 weeks, so about one per year (plan).
ARL0_TARGET_WEEKS = 52
# Set the outbreak size every detector looks for: a doubling of the normal level (modelling choice).
OUTBREAK_SEVERITY = 2.0
# Set the outbreak sizes to simulate, from small (+10 %, supervisor feedback) to a full flu wave (10x).
TEST_OUTBREAK_SIZES = [1.1, 1.2, 1.3, 1.5, 2.0, 3.0, 10.0]
# Set how much a simulated outbreak grows per week until it reaches its size (modelling choice, close to the real flu waves).
WEEKLY_GROWTH = 1.4
# Set how many outbreak-free series are used to calibrate each threshold (as in iteration 1).
N_CALIBRATION_SERIES = 500
# Set the length of each outbreak-free series (as in iteration 1).
CALIBRATION_SERIES_WEEKS = 1000
# Set how many outbreak series are used to measure the delay (as in iteration 1).
N_OUTBREAK_SERIES = 2000
# Set the week in which the simulated outbreak starts (counting from week 0), the same as in the real data.
ONSET_WEEK = 15
# Set how many weeks follow the onset in each series: one year (modelling choice).
WEEKS_AFTER_ONSET = 52
# Set the start value of the random numbers so every run gives the same numbers (as in iteration 1).
RANDOM_SEED = 42

# Set the first of the quiet weeks that define the normal level (modelling choice: first quiet stretch in the data).
BASELINE_FIRST_WEEK = "2024-W22"
# Set how many quiet weeks in a row define the normal level (modelling choice).
BASELINE_WEEKS = 14
# Set the official start week of the real flu outbreak (RKI influenza weekly report KW 20/2025).
OUTBREAK_START_WEEK = "2024-W51"

# Set the virus to study, as it is named in the wastewater file (RKI).
VIRUS = "Influenza A+B"
# Find the folder with the downloaded RKI files.
DATA_FOLDER = Path(__file__).resolve().parent.parent / "data" / "raw"
# Set the file with the national weekly wastewater values (RKI, see data/SOURCES.md).
WASTEWATER_FILE = DATA_FOLDER / "amelag" / "amelag_aggregierte_kurve.tsv"
# Set the file with the weekly reported influenza cases (RKI, see data/SOURCES.md).
CASES_FILE = DATA_FOLDER / "rki_cases" / "IfSG_Influenzafaelle.tsv"
# Set the folder for the result tables.
RESULTS_FOLDER = Path(__file__).resolve().parent / "results"


# -----------------------------------------------------------------------------
# 2. Detectors
# -----------------------------------------------------------------------------
# All detectors work with "rises": how far a week lies above the normal level on
# the log10 scale. A rise of 0 is the normal level, a rise of 0.3 is a doubling.

# Define a function that computes the border between a normal week and an outbreak week.
def outbreak_border(severity):
    """Take the outbreak severity; return half of it on the log10 scale, the point at which a week is as close to normal as to an outbreak."""
    # Return the border; for a doubling it is a rise to 1.41 times the normal level.
    return np.log10(severity) / 2


# Define the simplest rule: raise an alarm as soon as one week's rise is above the threshold.
def fixed_threshold_first_alarm(rises, threshold, severity):
    """Take weekly rises, a threshold and the outbreak severity (not used); return the first week above the threshold, or None."""
    # Go through the weeks one by one.
    for week in range(len(rises)):
        # Check whether this week's rise is above the threshold.
        if rises[week] > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when no week was above the threshold.
    return None


# Define the jump rule: raise an alarm when the value rises sharply compared with last week.
def jump_rule_first_alarm(rises, threshold, severity):
    """Take weekly rises, a threshold and the outbreak severity (not used); return the first week that rose by more than the threshold, or None."""
    # Start at week 1, because week 0 has no previous week to compare with.
    for week in range(1, len(rises)):
        # Check whether the increase since last week is larger than the threshold.
        if rises[week] - rises[week - 1] > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when no sharp increase was found.
    return None


# Define the CUSUM, which adds up evidence for an outbreak week after week.
def cusum_first_alarm(rises, threshold, severity):
    """Take weekly rises, a threshold and the outbreak severity; return the first week the CUSUM statistic exceeds the threshold, or None."""
    # Compute the border between a normal week and an outbreak week.
    border = outbreak_border(severity)
    # Start the CUSUM statistic at zero.
    statistic = 0.0
    # Go through the weeks one by one.
    for week in range(len(rises)):
        # Compute this week's evidence: positive above the border, negative below it.
        evidence = rises[week] - border
        # Add the evidence and reset to zero if the statistic would become negative.
        statistic = max(0.0, statistic + evidence)
        # Check whether the accumulated evidence is above the threshold.
        if statistic > threshold:
            # Return the week of the first alarm.
            return week
    # Return None when the statistic never crossed the threshold.
    return None


# Store each detector function under a readable name.
detectors = {}
# Add the fixed-threshold rule.
detectors["Fixed threshold"] = fixed_threshold_first_alarm
# Add the jump rule.
detectors["Jump rule"] = jump_rule_first_alarm
# Add the CUSUM.
detectors["CUSUM"] = cusum_first_alarm


# -----------------------------------------------------------------------------
# 3. Simulating weekly values
# -----------------------------------------------------------------------------

# Define a function that simulates one series without any outbreak.
def make_normal_series(n_weeks, noise_sd, rng):
    """Take a number of weeks, the noise of a signal and a random generator; return outbreak-free rises."""
    # Draw random rises around zero with the noise of the signal and turn them into a plain Python list.
    return rng.normal(0, noise_sd, n_weeks).tolist()


# Define a function that simulates one series with an outbreak starting at ONSET_WEEK.
def make_outbreak_series(outbreak_size, noise_sd, rng):
    """Take an outbreak size, the noise of a signal and a random generator; return rises that are normal before ONSET_WEEK and raised from then on."""
    # Start with weeks that contain only noise.
    series = make_normal_series(ONSET_WEEK + WEEKS_AFTER_ONSET, noise_sd, rng)
    # Start the outbreak at the normal level.
    outbreak_level = 1.0
    # Go through the outbreak weeks.
    for week in range(ONSET_WEEK, len(series)):
        # Let the outbreak grow until it reaches its size.
        outbreak_level = min(outbreak_level * WEEKLY_GROWTH, outbreak_size)
        # Add the outbreak to the noise on the log10 scale.
        series[week] = series[week] + np.log10(outbreak_level)
    # Return the finished series.
    return series


# -----------------------------------------------------------------------------
# 4. Calibrating every detector to the same ARL0
# -----------------------------------------------------------------------------

# Define a function that measures how many weeks a detector stays quiet on outbreak-free data, on average.
def estimate_arl0(detector, threshold, severity, normal_series_list):
    """Take a detector, a threshold, the outbreak severity and outbreak-free series; return the average number of weeks until the first false alarm."""
    # Start an empty list for the number of quiet weeks in each series.
    quiet_weeks = []
    # Run the detector on every outbreak-free series.
    for series in normal_series_list:
        # Find the week of the first alarm, which is a false alarm because there is no outbreak.
        alarm_week = detector(series, threshold, severity)
        # Count a series without any alarm as quiet for its whole length.
        if alarm_week is None:
            # Use the series length as the alarm week.
            alarm_week = len(series)
        # Store the number of quiet weeks, which is the alarm week plus one because weeks start at 0.
        quiet_weeks.append(alarm_week + 1)
    # Return the average number of weeks until the first false alarm.
    return sum(quiet_weeks) / len(quiet_weeks)


# Define a function that lists the thresholds to try for one detector.
def make_candidates(name, severity):
    """Take a detector name and the outbreak severity; return the thresholds to try, from low to high."""
    # Start at the border, because smaller rises are closer to the normal level than to an outbreak.
    lowest = outbreak_border(severity)
    # Start the CUSUM at zero, because it already subtracts this border every week.
    if name == "CUSUM":
        # Use zero as the lowest threshold.
        lowest = 0.0
    # Start an empty list for the thresholds.
    candidates = []
    # Take 500 small steps.
    for step in range(500):
        # Add the next threshold, 0.002 higher than the one before.
        candidates.append(lowest + step * 0.002)
    # Return the thresholds.
    return candidates


# Define the one shared calibration function used for every detector.
def calibrate_threshold(detector, severity, arl0_target_weeks, normal_series_list, candidate_thresholds):
    """Take a detector, the outbreak severity, the ARL0 target, normal series and thresholds; return the first threshold reaching the target and its ARL0."""
    # Try the thresholds from the lowest (many false alarms) to the highest (few false alarms).
    for threshold in candidate_thresholds:
        # Measure the ARL0 of this threshold.
        arl0_weeks = estimate_arl0(detector, threshold, severity, normal_series_list)
        # Stop at the first threshold that meets the false-alarm budget.
        if arl0_weeks >= arl0_target_weeks:
            # Return the threshold and the ARL0 it reached.
            return threshold, arl0_weeks
    # Return None when even the highest threshold does not meet the budget.
    return None, None


# Define a function that calibrates all detectors for one signal.
def calibrate_all(noise_sd, severity, arl0_target_weeks):
    """Take the noise of a signal, the outbreak severity and the ARL0 target; return the threshold and the reached ARL0 of every detector."""
    # Create the random generator here, so the same settings always give the same thresholds.
    rng = np.random.default_rng(RANDOM_SEED)
    # Start an empty list for the outbreak-free series.
    normal_series_list = []
    # Repeat for the chosen number of calibration series.
    for run in range(N_CALIBRATION_SERIES):
        # Add one new outbreak-free series.
        normal_series_list.append(make_normal_series(CALIBRATION_SERIES_WEEKS, noise_sd, rng))
    # Store the threshold of each detector.
    thresholds = {}
    # Store the ARL0 each detector reached.
    arl0_reached = {}
    # Go through the detectors one by one.
    for name in detectors:
        # List the thresholds to try.
        candidates = make_candidates(name, severity)
        # Find the threshold that meets the false-alarm budget.
        threshold, arl0_weeks = calibrate_threshold(detectors[name], severity, arl0_target_weeks, normal_series_list, candidates)
        # Remember the threshold.
        thresholds[name] = threshold
        # Remember the ARL0.
        arl0_reached[name] = arl0_weeks
    # Return both dicts.
    return thresholds, arl0_reached


# -----------------------------------------------------------------------------
# 5. Measuring the detection delay
# -----------------------------------------------------------------------------

# Define a function that measures how fast a calibrated detector finds a simulated outbreak.
def average_delay(detector, threshold, outbreak_series_list):
    """Take a detector, its threshold and outbreak series; return the average delay in weeks and the number of runs used."""
    # Start an empty list for the delays.
    delays = []
    # Run the detector on every outbreak series.
    for series in outbreak_series_list:
        # Find the week of the first alarm.
        alarm_week = detector(series, threshold, OUTBREAK_SEVERITY)
        # Treat "no alarm at all" as an alarm at the end of the series.
        if alarm_week is None:
            # Use the series length as the alarm week.
            alarm_week = len(series)
        # Keep only runs where the alarm came at or after the onset, because earlier alarms are false alarms.
        if alarm_week >= ONSET_WEEK:
            # Store the delay: how many weeks after the onset the alarm came (0 = in the onset week itself).
            delays.append(alarm_week - ONSET_WEEK)
    # Return the average delay and how many runs it is based on.
    return sum(delays) / len(delays), len(delays)


# Define a function that measures the delays of all detectors for one outbreak size.
def simulate_delays(signal_name, outbreak_size, noise_sd, thresholds, rng):
    """Take a signal name, an outbreak size, the noise, the thresholds and a random generator; return one result row per detector."""
    # Start an empty list for the outbreak series.
    outbreak_series_list = []
    # Repeat for the chosen number of outbreak series.
    for run in range(N_OUTBREAK_SERIES):
        # Add one new outbreak series, so every detector sees the same data.
        outbreak_series_list.append(make_outbreak_series(outbreak_size, noise_sd, rng))
    # Start an empty list for the result rows.
    rows = []
    # Go through the detectors one by one.
    for name in detectors:
        # Measure the average delay with the frozen threshold.
        delay_weeks, n_runs_used = average_delay(detectors[name], thresholds[name], outbreak_series_list)
        # Compute the share of runs with a false alarm before the outbreak.
        early_alarms_percent = 100 * (1 - n_runs_used / N_OUTBREAK_SERIES)
        # Store the result as one row.
        rows.append([signal_name, outbreak_size, name, round(delay_weeks, 2), round(early_alarms_percent, 1)])
    # Return the rows.
    return rows


# -----------------------------------------------------------------------------
# 6. Loading the real data
# -----------------------------------------------------------------------------

# Define a function that loads the weekly wastewater values of one virus.
def load_wastewater(virus):
    """Take a virus name; return a table with week_label, week_end, value and log_value, oldest week first."""
    # Read the file, whose columns are separated by tabs.
    table = pd.read_csv(WASTEWATER_FILE, sep="\t")
    # Keep only the rows of this virus, sorted by date.
    table = table[table["typ"] == virus].sort_values("datum")
    # Start the result table.
    result = pd.DataFrame()
    # Read the Wednesday that ends each wastewater week as a date.
    result["week_end"] = pd.to_datetime(table["datum"])
    # Write the calendar week as a label such as "2024-W51".
    result["week_label"] = result["week_end"].dt.strftime("%G-W%V")
    # Take the measured amount of virus, not the smoothed curve, because that one uses later data.
    result["value"] = table["viruslast"]
    # Take log10, so a doubling is always the same step.
    result["log_value"] = np.log10(result["value"])
    # Return the table with row numbers from 0.
    return result.reset_index(drop=True)


# Define a function that loads the weekly reported cases of one disease.
def load_cases(cases_file):
    """Take the path of a case file; return a table with week_label, value, per_100k and log_value, oldest week first."""
    # Read the file as text, so codes such as "00" keep their zeros.
    table = pd.read_csv(cases_file, sep="\t", encoding="utf-8-sig", dtype=str)
    # Keep only the rows for the whole of Germany.
    table = table[table["Region_Id"] == "00"]
    # Keep only the rows for all ages together, sorted by week.
    table = table[table["Altersgruppe"] == "00+"].sort_values("Meldewoche")
    # Start the result table.
    result = pd.DataFrame()
    # Take the calendar week, which already looks like "2024-W51".
    result["week_label"] = table["Meldewoche"]
    # Turn the number of cases from text into numbers.
    result["value"] = pd.to_numeric(table["Fallzahl"])
    # Turn the cases per 100,000 people from text into numbers.
    result["per_100k"] = pd.to_numeric(table["Inzidenz"])
    # Take log10 of the cases plus one, because log10 of zero does not exist.
    result["log_value"] = np.log10(result["value"] + 1)
    # Return the table with row numbers from 0.
    return result.reset_index(drop=True)


# Define a function that measures the normal level and the noise of a signal and prepares the weeks to monitor.
def prepare_signal(table, baseline_first_week):
    """Take a weekly table and the first baseline week; return the normal level, the noise and the table of the weeks after the baseline with their rise."""
    # Find the row of the first baseline week.
    first_row = table["week_label"].tolist().index(baseline_first_week)
    # Find the row of the first week after the baseline.
    end_row = first_row + BASELINE_WEEKS
    # Take the values of the baseline weeks.
    quiet_values = table["log_value"].iloc[first_row:end_row]
    # Use their mean as the normal level.
    baseline_mean = quiet_values.mean()
    # Compute the changes from week to week.
    changes = np.diff(quiet_values)
    # Measure the noise of one week; divide by the square root of 2 because each change contains the noise of two weeks.
    noise_sd = np.std(changes, ddof=1) / np.sqrt(2)
    # Monitor only the weeks after the baseline.
    monitored = table.iloc[end_row:].reset_index(drop=True)
    # Compute how far each week lies above the normal level.
    monitored["rise"] = monitored["log_value"] - baseline_mean
    # Return the normal level, the noise and the weeks to monitor.
    return baseline_mean, noise_sd, monitored


# Define a function that measures the delays of all detectors for the real outbreak.
def real_delays(signal_name, monitored, thresholds):
    """Take a signal name, the weeks to monitor and the thresholds; return one result row per detector."""
    # List the calendar weeks.
    week_labels = monitored["week_label"].tolist()
    # List the rises.
    rises = monitored["rise"].tolist()
    # Find the official start of the outbreak.
    onset_week = week_labels.index(OUTBREAK_START_WEEK)
    # Start an empty list for the result rows.
    rows = []
    # Go through the detectors one by one.
    for name in detectors:
        # Find the week of the first alarm.
        alarm_week = detectors[name](rises, thresholds[name], OUTBREAK_SEVERITY)
        # Store the alarm week and the delay (negative = before the official start).
        rows.append([signal_name, name, week_labels[alarm_week], alarm_week - onset_week])
    # Return the rows.
    return rows


# -----------------------------------------------------------------------------
# 7. Running the experiment
# -----------------------------------------------------------------------------

# Run the whole experiment only when this file is started directly.
if __name__ == "__main__":
    # 7.1 Load the two signals.
    # Store the weekly table of each signal under a readable name.
    signals = {}
    # Add the influenza virus in wastewater.
    signals["Wastewater"] = load_wastewater(VIRUS)
    # Add the reported influenza cases.
    signals["Reported cases"] = load_cases(CASES_FILE)
    # Create the random generator for the simulated outbreaks.
    rng = np.random.default_rng(RANDOM_SEED)
    # Start an empty list for the results of the simulation.
    simulation_rows = []
    # Start an empty list for the results on real data.
    real_rows = []

    # 7.2 Calibrate and test every detector on each signal.
    # Print the title of the calibration results.
    print(f"Calibration: every detector must reach ARL0 >= {ARL0_TARGET_WEEKS} weeks on outbreak-free data")
    # Go through the signals one by one.
    for signal_name in signals:
        # Measure the normal level and the noise.
        baseline_mean, noise_sd, monitored = prepare_signal(signals[signal_name], BASELINE_FIRST_WEEK)
        # Calibrate every detector to the same false-alarm budget.
        thresholds, arl0_reached = calibrate_all(noise_sd, OUTBREAK_SEVERITY, ARL0_TARGET_WEEKS)
        # Go through the detectors one by one.
        for name in detectors:
            # Print the threshold and the ARL0 it actually reached.
            print(f"  {signal_name:<15} {name:<16} threshold = {thresholds[name]:.3f}  ARL0 reached = {arl0_reached[name]:6.1f} weeks")
        # Go through the outbreak sizes from small to large.
        for outbreak_size in TEST_OUTBREAK_SIZES:
            # Measure the delays on simulated outbreaks of this size.
            simulation_rows.extend(simulate_delays(signal_name, outbreak_size, noise_sd, thresholds, rng))
        # Measure the delays on the real outbreak.
        real_rows.extend(real_delays(signal_name, monitored, thresholds))

    # 7.3 Save and print the results.
    # Turn the simulation results into a table.
    simulation_table = pd.DataFrame(simulation_rows, columns=["Signal", "Outbreak size", "Method", "Delay (weeks)", "Early alarms (%)"])
    # Turn the results on real data into a table.
    real_table = pd.DataFrame(real_rows, columns=["Signal", "Method", "Alarm week", "Delay (weeks)"])
    # Create the results folder if it does not exist yet.
    RESULTS_FOLDER.mkdir(exist_ok=True)
    # Save the simulation results.
    simulation_table.to_csv(RESULTS_FOLDER / "matrix_simulation.csv", index=False)
    # Save the results on real data.
    real_table.to_csv(RESULTS_FOLDER / "matrix_real_data.csv", index=False)
    # Print the title of the simulation results.
    print(f"\nSimulated outbreaks: average delay in weeks (lower is better, {WEEKS_AFTER_ONSET} = never found)")
    # Print the simulation results without row numbers.
    print(simulation_table.to_string(index=False))
    # Print the title of the results on real data.
    print(f"\nReal outbreak: delay in weeks after the official start {OUTBREAK_START_WEEK} (negative = before it)")
    # Print the results on real data without row numbers.
    print(real_table.to_string(index=False))
