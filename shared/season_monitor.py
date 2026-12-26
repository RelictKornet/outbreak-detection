# =============================================================================
# Monitoring one flu season with one detector
# -----------------------------------------------------------------------------
# What this file does:
#   Holds the method of iteration 2, which the website uses as well: fit the
#   outbreak-free level and noise from the summer before a season, calibrate the
#   chosen detector (fixed threshold, jump rule or CUSUM) to the false-alarm
#   budget, and run it week by week from the week after the baseline.
#
# Agenda:
#   1. Imports
#   2. Selecting weeks
#   3. Fitting the outbreak-free baseline
#   4. Simulating outbreak-free weeks for the calibration
#   5. Running one season
#   6. Predicting the rest of the calendar year (website)
#   7. Combining several viruses (website)
#   8. Finding the actual outbreak in the reported cases (website)
#
# How to use:
#   monitor = run_season(signal_table, 2026, make_calibration_series(rng), "CUSUM")
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import timedelta to step from week to week.
from datetime import timedelta

# Import numpy for logarithms and standard deviations.
import numpy as np

# Import the settings file with every fixed number.
from shared import config
# Import the shared calibration function.
from shared.calibration import calibrate_threshold
# Import the list of detectors to choose from.
from shared.detectors import SEASON_DETECTORS
# Import the function that writes ISO week labels.
from shared.rki_data import iso_week_label
# Import the function that simulates outbreak-free standardised values.
from shared.simulation import make_standard_normal_series


# -----------------------------------------------------------------------------
# 2. Selecting weeks
# -----------------------------------------------------------------------------

# Define a function that returns the rows of a signal between two week labels (both included).
def rows_between(signal_table, first_label, last_label):
    """Take a weekly table and two ISO week labels; return the rows from the first to the last label."""
    # Mark the rows at or after the first label (labels such as "2025-W22" sort correctly as text).
    after_first = signal_table["week_label"] >= first_label
    # Mark the rows at or before the last label.
    before_last = signal_table["week_label"] <= last_label
    # Return the rows that meet both conditions.
    return signal_table[after_first & before_last].reset_index(drop=True)


# Define a function that finds the season a week belongs to.
def season_of_week(week_label):
    """Take an ISO week label; return the start year of its season (seasons start in the week after the baseline)."""
    # Read the year from the label.
    year = int(week_label[:4])
    # Read the week number from the label.
    week = int(week_label[6:])
    # Weeks after the baseline belong to the season that starts in the same year.
    if week >= config.SEASON_FIRST_WEEK:
        # Return the same year.
        return year
    # Earlier weeks belong to the season that started the year before.
    return year - 1


# -----------------------------------------------------------------------------
# 3. Fitting the outbreak-free baseline
# -----------------------------------------------------------------------------

# Define a function that fits the normal level and the normal week-to-week noise from the summer before a season.
def fit_baseline(signal_table, season_year):
    """Take a weekly table with log_value and the start year of a season; return the mean and the noise standard deviation in that summer."""
    # Take the summer weeks of the season's start year, which is all a health agency knows when the season begins.
    summer = rows_between(signal_table, f"{season_year}-W{config.BASELINE_FIRST_WEEK:02d}", f"{season_year}-W{config.BASELINE_LAST_WEEK:02d}")
    # Use the mean summer level as the normal level.
    baseline_mean = summer["log_value"].mean()
    # Measure the noise from the week-to-week jumps; divide by the square root of 2 because each jump contains the noise of two weeks.
    noise_sd = np.std(summer["log_value"].diff().dropna(), ddof=1) / np.sqrt(2)
    # Return the normal level and the noise.
    return baseline_mean, noise_sd


# -----------------------------------------------------------------------------
# 4. Simulating outbreak-free weeks for the calibration
# -----------------------------------------------------------------------------

# Define a function that simulates the outbreak-free standardised series once, so every calibration uses the same data.
def make_calibration_series(rng):
    """Take a random generator; return the list of outbreak-free standardised series used for calibration."""
    # Start an empty list for the series.
    normal_series_list = []
    # Repeat for the chosen number of calibration series.
    for run in range(config.N_CALIBRATION_SERIES):
        # Add one new series of independent standard normal values.
        normal_series_list.append(make_standard_normal_series(config.CALIBRATION_SERIES_WEEKS, rng))
    # Return the finished list.
    return normal_series_list


# -----------------------------------------------------------------------------
# 5. Running one season
# -----------------------------------------------------------------------------

# Define a function that calibrates one detector and runs it through one season of one signal.
def run_season(signal_table, season_year, normal_series_list, detector_name):
    """Take a weekly table with log_value, a season start year, outbreak-free series and the name of a detector; return a dict with the fitted numbers, the season's weeks and the alarm position."""
    # Fit the normal level and noise from the summer before the season.
    baseline_mean, noise_sd = fit_baseline(signal_table, season_year)
    # Take the detector with this name.
    detector = SEASON_DETECTORS[detector_name]
    # Express the outbreak severity in noise standard deviations.
    settings = {"shift_sd": np.log10(config.OUTBREAK_SEVERITY) / noise_sd}
    # Require a rise of at least half the severity (on the log scale), because smaller values fit the normal level better than an outbreak of this severity.
    lowest_threshold = settings["shift_sd"] / 2
    # The CUSUM already subtracts half the severity from every week.
    if detector_name == "CUSUM":
        # Start its threshold at zero, so it has the same requirement and does not count it twice.
        lowest_threshold = 0.0
    # Find the smallest threshold that gives the target ARL0 on outbreak-free data, starting at the lowest threshold the severity allows.
    threshold, arl0_weeks = calibrate_threshold(detector, settings, normal_series_list, config.ARL0_TARGET_WEEKS, lowest_threshold, config.MAX_CUSUM_THRESHOLD, False, config.N_BISECTION_STEPS)
    # Take the season's weeks from the week after the baseline to the last baseline week of the next year.
    season = rows_between(signal_table, f"{season_year}-W{config.SEASON_FIRST_WEEK:02d}", f"{season_year + 1}-W{config.SEASON_FIRST_WEEK - 1:02d}")
    # Standardise each week: how many noise standard deviations it lies above the summer level.
    season["z"] = (season["log_value"] - baseline_mean) / noise_sd
    # Express each week as "times the summer level", which is easier to read.
    season["times_summer_level"] = 10 ** (season["log_value"] - baseline_mean)
    # Run the detector from the first week of the season with the frozen threshold.
    alarm_index = detector(season["z"].tolist(), threshold, settings)
    # Collect everything in one dict.
    monitor = {}
    # Store the season start year.
    monitor["season_year"] = season_year
    # Store the normal level on the log10 scale.
    monitor["baseline_mean"] = baseline_mean
    # Store the noise on the log10 scale.
    monitor["noise_sd"] = noise_sd
    # Store the settings of the detector.
    monitor["settings"] = settings
    # Store the threshold.
    monitor["threshold"] = threshold
    # Store the ARL0 the threshold reached.
    monitor["arl0_weeks"] = arl0_weeks
    # Store the season's weekly values.
    monitor["season"] = season
    # Store the position of the alarm week in the season, or None.
    monitor["alarm_index"] = alarm_index
    # Return the dict.
    return monitor


# -----------------------------------------------------------------------------
# 6. Predicting the rest of the calendar year (website)
# -----------------------------------------------------------------------------

# Define a function that moves a week label such as "2026-W51" a number of years back.
def label_years_back(week_label, years_back):
    """Take a week label and a number of years; return the same week that many years earlier, such as "2025-W51"."""
    # Subtract the years from the year part and keep the week part.
    return f"{int(week_label[:4]) - years_back}{week_label[4:]}"


# Define a function that predicts every remaining week of the newest week's calendar year.
def predict_rest_of_year(signal_table, weeks_used):
    """Take the weekly table (week_label, week_end, value), oldest week first, and the weeks of the trend; return a list of [week label, week end, predicted value] up to 31 December."""
    # Take the newest week.
    newest = signal_table.iloc[-1]
    # Take the most recent weeks that define the trend.
    recent_values = signal_table["value"].tail(weeks_used).tolist()
    # Start with no trend, for a series that is too short.
    slope_per_week = 0.0
    # Fit a straight line to log10 of the recent values when there are at least two weeks.
    if len(recent_values) >= 2:
        # Its slope is the change in log10 per week.
        slope_per_week = np.polyfit(np.arange(len(recent_values)), np.log10(recent_values), 1)[0]
    # Look up every value by its week label.
    value_by_label = dict(zip(signal_table["week_label"], signal_table["value"]))
    # Count how many earlier years the data could contain.
    n_earlier_years = int(newest["week_label"][:4]) - int(signal_table["week_label"].iloc[0][:4])
    # Start an empty list for the predictions.
    predictions = []
    # Start one week after the newest week.
    week_end = newest["week_end"] + timedelta(days=7)
    # Count the weeks ahead.
    weeks_ahead = 1
    # Go on until the week ends in the next calendar year.
    while week_end.year == newest["week_end"].year:
        # Write the label of the predicted week.
        week_label = iso_week_label(week_end)
        # Forecast 1, the trend: continue the slope of the recent weeks.
        trend_log_change = slope_per_week * weeks_ahead
        # Start an empty list for forecast 2, the change in earlier years over the same calendar weeks.
        earlier_log_changes = []
        # Go through the earlier years.
        for years_back in range(1, n_earlier_years + 1):
            # Look up the value in the same week as the newest week, that many years earlier.
            start_value = value_by_label.get(label_years_back(newest["week_label"], years_back))
            # Look up the value in the predicted week, that many years earlier.
            end_value = value_by_label.get(label_years_back(week_label, years_back))
            # Use the year only when both weeks have data.
            if start_value is not None and end_value is not None:
                # Keep its change on the log scale.
                earlier_log_changes.append(np.log10(end_value / start_value))
        # Combine both forecasts with equal weights when earlier years exist, otherwise use the trend alone.
        if len(earlier_log_changes) > 0:
            # Average the trend and the mean change of the earlier years.
            log_change = (trend_log_change + np.mean(earlier_log_changes)) / 2
        # Use the trend alone otherwise.
        else:
            # Keep the trend.
            log_change = trend_log_change
        # Keep the predicted week.
        predictions.append([week_label, week_end, newest["value"] * 10 ** log_change])
        # Move one week on.
        week_end = week_end + timedelta(days=7)
        # Count it.
        weeks_ahead = weeks_ahead + 1
    # Return the predictions.
    return predictions


# -----------------------------------------------------------------------------
# 7. Combining several viruses (website)
# -----------------------------------------------------------------------------

# Define a function that combines the weekly curves of several viruses into one.
def combine_viruses(tables):
    """Take a list of weekly tables (week_label, week_end, published, value); return one table with the weeks all of them have and the average of their log10 values as value (the geometric mean)."""
    # Start with the first table.
    combined = tables[0][["week_label", "week_end", "published"]].copy()
    # Start the sum of log10 values with the first virus.
    combined["log_sum"] = np.log10(tables[0]["value"].to_numpy())
    # Go through the other viruses.
    for table in tables[1:]:
        # Keep only the weeks this virus has too, and add its log10 value.
        combined = combined.merge(table[["week_label", "value"]], on="week_label", how="inner")
        # Add its log10 value to the sum.
        combined["log_sum"] = combined["log_sum"] + np.log10(combined["value"])
        # Drop its value column again.
        combined = combined.drop(columns="value")
    # Average the log10 values, so every virus counts the same whatever its amount, and go back from log10.
    combined["value"] = 10 ** (combined["log_sum"] / len(tables))
    # Return the table without the helper column, oldest week first.
    return combined.drop(columns="log_sum").sort_values("week_label").reset_index(drop=True)


# Define a function that adds up the reported cases of several viruses.
def combine_cases(tables):
    """Take a list of weekly case tables (week_label, week_end, value); return one table with the weeks all of them have and the sum of their cases as value."""
    # Start with the weeks and cases of the first virus.
    combined = tables[0][["week_label", "week_end", "value"]].copy()
    # Go through the other viruses.
    for table in tables[1:]:
        # Keep only the weeks this virus has too, with its cases in a second column.
        combined = combined.merge(table[["week_label", "value"]], on="week_label", suffixes=("", "_other"))
        # Add its cases.
        combined["value"] = combined["value"] + combined["value_other"]
        # Drop the second column again.
        combined = combined.drop(columns="value_other")
    # Return the table.
    return combined


# -----------------------------------------------------------------------------
# 8. Finding the actual outbreak in the reported cases (website)
# -----------------------------------------------------------------------------

# Define a function that computes the normal number of cases per week from the quiet weeks of all finished seasons.
def normal_case_level(case_table):
    """Take a weekly case table; return the mean number of cases of all quiet weeks (each under 2 % of its season's cases) of every finished season."""
    # Start an empty list for the cases of the quiet weeks.
    quiet_cases = []
    # Start with the first comparable season.
    season_year = config.OUTBREAK_FIRST_SEASON
    # Go on as long as the season is finished, which means its last week is in the table.
    while case_table["week_label"].max() >= f"{season_year + 1}-W{config.BASELINE_LAST_WEEK:02d}":
        # Take the cases of this season.
        cases = rows_between(case_table, f"{season_year}-W{config.SEASON_FIRST_WEEK:02d}", f"{season_year + 1}-W{config.BASELINE_LAST_WEEK:02d}")["value"]
        # Keep the weeks that hold less than 2 % of all cases of the season.
        quiet_cases.extend(cases[cases < config.OUTBREAK_QUIET_WEEK_SHARE * cases.sum()].tolist())
        # Go to the next season.
        season_year = season_year + 1
    # Return the mean.
    return float(np.mean(quiet_cases))
