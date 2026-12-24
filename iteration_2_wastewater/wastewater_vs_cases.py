# =============================================================================
# Iteration 2b: wastewater against reported cases - who raises the flu alarm first?
# -----------------------------------------------------------------------------
# What this script does:
#   Runs the same CUSUM, with the same false-alarm budget, once on the national
#   influenza wastewater curve and once on the notified influenza cases. For each
#   season it records when each signal raises the alarm, when that alarm could
#   have been known (publication day), and how this compares with RKI's official
#   start of the flu wave.
#
# Agenda:
#   1. Settings and shared code
#   2. Comparing one season with RKI's official start
#   3. Checking the following summer for false alarms
#   4. Drawing the figure
#   5. Running the experiment
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 iteration_2_wastewater/wastewater_vs_cases.py
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import sys to tell Python where the shared code files are.
import sys
# Import Path to find the Code folder and to create output folders.
from pathlib import Path

# Import matplotlib to draw the figure.
import matplotlib
# Draw into files only, without opening a window.
matplotlib.use("Agg")
# Import the plotting functions.
import matplotlib.pyplot as plt
# Import numpy for logarithms and the random number generator.
import numpy as np
# Import pandas for tables.
import pandas as pd

# Add the Code folder (one level above iteration_2_wastewater/) to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import the settings file with every fixed number.
from shared import config
# Import the normal CUSUM for the summer check.
from shared.detectors import normal_cusum_first_alarm
# Import the functions that load the RKI files and handle week labels.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly, week_label_to_sunday
# Import the season method shared with the website.
from shared.season_monitor import make_calibration_series, rows_between, run_season, season_of_week

# Create the random number generator with a fixed seed so every run gives the same numbers.
rng = np.random.default_rng(config.RANDOM_SEED)


# -----------------------------------------------------------------------------
# 2. Comparing one season with RKI's official start
# -----------------------------------------------------------------------------

# Define a function that turns the monitor of one season into a result row.
def season_result(signal_table, monitor):
    """Take a weekly table and the monitor dict of one season; return a result row with the alarm and the comparison with RKI."""
    # Read the season start year.
    season_year = monitor["season_year"]
    # Read the season's weekly values.
    season = monitor["season"]
    # Read the position of the alarm week, or None.
    alarm_index = monitor["alarm_index"]
    # Read RKI's official wave start of this season (None if not announced yet).
    rki_start = config.RKI_FLU_WAVE_START.get(season_year)
    # Start the result row with the season and the fitted numbers.
    row = {"season": f"{season_year}/{str(season_year + 1)[2:]}", "summer_level": 10 ** monitor["baseline_mean"], "noise_sd_log10": monitor["noise_sd"], "shift_sd": monitor["shift_sd"], "threshold": monitor["threshold"], "arl0_reached": monitor["arl0_weeks"]}
    # Start with an empty alarm.
    row["alarm_week"] = None
    # Start with an empty publication day.
    row["alarm_published"] = None
    # Start with an empty level at the alarm.
    row["level_at_alarm_vs_summer"] = None
    # Fill in the alarm when the CUSUM raised one.
    if alarm_index is not None:
        # Store the week of the alarm.
        row["alarm_week"] = season.loc[alarm_index, "week_label"]
        # Store the day the alarm could first have been known, because the data are published with a delay.
        row["alarm_published"] = season.loc[alarm_index, "published"]
        # Store how many times the summer level the signal had reached in the alarm week.
        row["level_at_alarm_vs_summer"] = round(season.loc[alarm_index, "times_summer_level"], 2)
    # Store RKI's official start week.
    row["rki_wave_start"] = rki_start
    # Start with an empty comparison.
    row["weeks_before_rki_start"] = None
    # Compare with RKI only when both the alarm and the official start exist.
    if alarm_index is not None and rki_start is not None:
        # Count the weeks from the alarm week to the official start (positive = alarm before the official start).
        row["weeks_before_rki_start"] = (week_label_to_sunday(rki_start) - week_label_to_sunday(row["alarm_week"])).days // 7
    # Add the false-alarm check of the following summer.
    row["false_alarm_next_summer"] = check_next_summer(signal_table, monitor)
    # Return the result row.
    return row


# -----------------------------------------------------------------------------
# 3. Checking the following summer for false alarms
# -----------------------------------------------------------------------------

# Define a function that runs the season's CUSUM, restarted at zero, through the next summer, when there is no flu wave.
def check_next_summer(signal_table, monitor):
    """Take a weekly table and the monitor dict of one season; return the week of a false alarm in the next summer, "none", or "no data yet"."""
    # Read the season start year.
    season_year = monitor["season_year"]
    # Take the summer weeks of the next year.
    summer = rows_between(signal_table, f"{season_year + 1}-W{config.BASELINE_FIRST_WEEK:02d}", f"{season_year + 1}-W{config.SEASON_FIRST_WEEK - 1:02d}")
    # Report missing data when the next summer has not happened yet.
    if len(summer) == 0:
        # Return a note instead of a week.
        return "no data yet"
    # Standardise the summer weeks with this season's baseline.
    z_values = ((summer["log_value"] - monitor["baseline_mean"]) / monitor["noise_sd"]).tolist()
    # Run the CUSUM through the summer with the frozen threshold.
    alarm_index = normal_cusum_first_alarm(z_values, monitor["threshold"], {"shift_sd": monitor["shift_sd"]})
    # Report "none" when the summer stayed quiet, as it should.
    if alarm_index is None:
        # Return the note for a quiet summer.
        return "none"
    # Return the week of the false alarm otherwise.
    return summer.loc[alarm_index, "week_label"]


# -----------------------------------------------------------------------------
# 4. Drawing the figure
# -----------------------------------------------------------------------------

# Define a function that draws one panel per season with both signals, their alarms and RKI's official start.
def draw_figure(monitors, seasons, file_path):
    """Take the monitor dicts per signal and season, the list of seasons and a file path; save the figure as PDF."""
    # Create one panel per season, side by side, with the same y axis.
    figure, axes = plt.subplots(1, len(seasons), figsize=(4.4 * len(seasons), 4), sharey=True)
    # Store one colour per signal.
    colours = {"Wastewater": "tab:blue", "Reported cases": "tab:orange"}
    # Go through the seasons and their panels.
    for panel_number in range(len(seasons)):
        # Take the season start year of this panel.
        season_year = seasons[panel_number]
        # Take the panel.
        axis = axes[panel_number]
        # Go through both signals.
        for signal_name in colours:
            # Take the monitor of this signal and season.
            monitor = monitors[(signal_name, season_year)]
            # Take the weekly values.
            season = monitor["season"]
            # Draw the signal as "times the summer level" against the week number since week 40.
            axis.plot(range(len(season)), season["times_summer_level"], color=colours[signal_name], label=signal_name)
            # Mark the alarm when there is one.
            if monitor["alarm_index"] is not None:
                # Draw a dot at the alarm week.
                axis.plot(monitor["alarm_index"], season.loc[monitor["alarm_index"], "times_summer_level"], "o", color=colours[signal_name], markersize=8)
        # Read RKI's official start of this season.
        rki_start = config.RKI_FLU_WAVE_START.get(season_year)
        # Draw the official start when RKI has announced it.
        if rki_start is not None:
            # Count the weeks from week 40 to the official start.
            start_position = (week_label_to_sunday(rki_start) - week_label_to_sunday(f"{season_year}-W{config.SEASON_FIRST_WEEK}")).days // 7
            # Draw a dashed vertical line at the official start.
            axis.axvline(start_position, color="grey", linestyle="--", label="RKI official wave start")
        # Use a log scale, so a doubling is the same height everywhere.
        axis.set_yscale("log")
        # Name the season in the panel title.
        axis.set_title(f"Season {season_year}/{str(season_year + 1)[2:]}")
        # Label the x axis with its unit.
        axis.set_xlabel("Weeks since calendar week 40")
        # Show only the first 26 weeks, where the waves start.
        axis.set_xlim(0, 26)
    # Label the shared y axis with its unit.
    axes[0].set_ylabel("Times the summer level (log scale)")
    # Put the legend into the first panel.
    axes[0].legend(fontsize=8)
    # Remove empty space around the panels.
    figure.tight_layout()
    # Save the figure as PDF without a creation date, so an unchanged figure gives an unchanged file.
    figure.savefig(file_path, metadata={"CreationDate": None})


# -----------------------------------------------------------------------------
# 5. Running the experiment
# -----------------------------------------------------------------------------

# Run the whole experiment only when this file is started directly.
if __name__ == "__main__":
    # 5.1 Load both signals and put them on a log10 scale.
    # Store both weekly tables under a readable name.
    signals = {}
    # Load the national influenza wastewater curve.
    signals["Wastewater"] = load_wastewater_weekly(config.CASE_STUDY_VIRUS)
    # Load the notified influenza cases.
    signals["Reported cases"] = load_cases_weekly(config.FLU_CASES_FILE)
    # Take log10 of the wastewater values.
    signals["Wastewater"]["log_value"] = np.log10(signals["Wastewater"]["value"])
    # Take log10 of the cases plus one, because a week can have zero cases.
    signals["Reported cases"]["log_value"] = np.log10(signals["Reported cases"]["value"] + 1)

    # 5.2 List the seasons from the first evaluable one to the season of the newest wastewater week.
    # Find the season of the newest wastewater week.
    last_season = season_of_week(signals["Wastewater"]["week_label"].max())
    # List every season in between.
    seasons = list(range(config.FIRST_CASE_STUDY_SEASON, last_season + 1))

    # 5.3 Replay every season for both signals.
    # Simulate the outbreak-free series for calibration once.
    normal_series_list = make_calibration_series(rng)
    # Store the monitor of each signal and season.
    monitors = {}
    # Store the result rows.
    rows = []
    # Store the weekly values of each signal and season for the saved file.
    weekly_tables = []
    # Go through the seasons.
    for season_year in seasons:
        # Go through both signals.
        for signal_name in signals:
            # Run the CUSUM through this season.
            monitor = run_season(signals[signal_name], season_year, normal_series_list)
            # Keep the monitor for the figure.
            monitors[(signal_name, season_year)] = monitor
            # Turn it into a result row.
            row = season_result(signals[signal_name], monitor)
            # Add the signal name to the row.
            row["signal"] = signal_name
            # Keep the row.
            rows.append(row)
            # Keep the weekly values, with the signal and season added.
            weekly_tables.append(monitor["season"].assign(signal=signal_name, season_year=season_year))

    # 5.4 Save the tables and the figure.
    # Create the results folder of iteration 2 if it does not exist yet.
    Path("iteration_2_wastewater/results").mkdir(parents=True, exist_ok=True)
    # Create the figures folder of iteration 2 if it does not exist yet.
    Path("iteration_2_wastewater/figures").mkdir(parents=True, exist_ok=True)
    # Save the result table, rounded to 6 decimals, so tiny rounding differences between computers do not change the file.
    pd.DataFrame(rows).round(6).to_csv("iteration_2_wastewater/results/wastewater_vs_cases.csv", index=False)
    # Save the weekly values of every season and signal, rounded the same way, so each alarm can be checked in Excel.
    pd.concat(weekly_tables).round(6).to_csv("iteration_2_wastewater/results/wastewater_vs_cases_series.csv", index=False)
    # Draw and save the figure.
    draw_figure(monitors, seasons, "iteration_2_wastewater/figures/flu_season_alarms.pdf")

    # 5.5 Print the results.
    # Print the title.
    print(f"Same CUSUM (tuned for a doubling, ARL0 >= {config.ARL0_TARGET_WEEKS} weeks) on influenza wastewater and on notified cases")
    # Go through the result rows.
    for row in rows:
        # Print the season, signal, fitted noise and threshold.
        print(f"\n  {row['season']} {row['signal']:<15} noise = {row['noise_sd_log10']:.3f} log10, shift = {row['shift_sd']:5.1f} SD, threshold = {row['threshold']:.2f}, ARL0 = {row['arl0_reached']:.0f} weeks")
        # Print the alarm, its publication day and the comparison with RKI.
        print(f"    alarm in {row['alarm_week']} (published {row['alarm_published']}), level {row['level_at_alarm_vs_summer']}x summer, RKI start {row['rki_wave_start']}, weeks before RKI start: {row['weeks_before_rki_start']}, false alarm next summer: {row['false_alarm_next_summer']}")
