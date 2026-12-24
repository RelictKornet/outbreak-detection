# =============================================================================
# Monitoring one flu season with the normal CUSUM
# -----------------------------------------------------------------------------
# What this file does:
#   Holds the method of iteration 2, which the website uses as well: fit the
#   outbreak-free level and noise from the summer before a season, calibrate the
#   normal CUSUM to the false-alarm budget, and run it week by week from week 40.
#
# Agenda:
#   1. Imports
#   2. Selecting weeks
#   3. Fitting the outbreak-free baseline
#   4. Calibrating the CUSUM to the same ARL0
#   5. Running one season
#   6. Continuing the current trend
#
# How to use:
#   monitor = run_season(signal_table, 2026, make_calibration_series(rng))
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import numpy for logarithms and standard deviations.
import numpy as np

# Import the settings file with every fixed number.
from shared import config
# Import the shared calibration function.
from shared.calibration import calibrate_threshold
# Import the normal CUSUM, which suits values that are roughly normal on a log scale.
from shared.detectors import normal_cusum_first_alarm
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
    """Take an ISO week label; return the start year of its season (seasons run from week 40 to week 39)."""
    # Read the year from the label.
    year = int(week_label[:4])
    # Read the week number from the label.
    week = int(week_label[6:])
    # Weeks from week 40 on belong to the season that starts in the same year.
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
# 4. Calibrating the CUSUM to the same ARL0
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


# Define a function that finds the CUSUM threshold for a given shift.
def calibrate_cusum(shift_sd, normal_series_list):
    """Take the shift the CUSUM is tuned for (in noise standard deviations) and outbreak-free series; return the threshold and the ARL0 it reached."""
    # Put the shift into the settings dict the detector expects.
    settings = {"shift_sd": shift_sd}
    # Search the smallest threshold with ARL0 >= target; for very large shifts even threshold 0 never alarms on pure noise.
    return calibrate_threshold(normal_cusum_first_alarm, settings, normal_series_list, config.ARL0_TARGET_WEEKS, 0.0, config.MAX_CUSUM_THRESHOLD, False, config.N_BISECTION_STEPS)


# -----------------------------------------------------------------------------
# 5. Running one season
# -----------------------------------------------------------------------------

# Define a function that runs the calibrated CUSUM through one season of one signal.
def run_season(signal_table, season_year, normal_series_list):
    """Take a weekly table with log_value, a season start year and outbreak-free series; return a dict with the fitted numbers, the season's weeks and the alarm position."""
    # Fit the normal level and noise from the summer before the season.
    baseline_mean, noise_sd = fit_baseline(signal_table, season_year)
    # Express the doubling the CUSUM looks for in noise standard deviations.
    shift_sd = np.log10(config.CUSUM_OUTBREAK_FACTOR) / noise_sd
    # Find the threshold that gives the target ARL0 on outbreak-free data.
    threshold, arl0_weeks = calibrate_cusum(shift_sd, normal_series_list)
    # Take the season's weeks from week 40 of the start year to week 39 of the next year.
    season = rows_between(signal_table, f"{season_year}-W{config.SEASON_FIRST_WEEK:02d}", f"{season_year + 1}-W{config.SEASON_FIRST_WEEK - 1:02d}")
    # Standardise each week: how many noise standard deviations it lies above the summer level.
    season["z"] = (season["log_value"] - baseline_mean) / noise_sd
    # Express each week as "times the summer level", which is easier to read.
    season["times_summer_level"] = 10 ** (season["log_value"] - baseline_mean)
    # Run the CUSUM from week 40 with the statistic at zero and the frozen threshold.
    alarm_index = normal_cusum_first_alarm(season["z"].tolist(), threshold, {"shift_sd": shift_sd})
    # Collect everything in one dict.
    monitor = {}
    # Store the season start year.
    monitor["season_year"] = season_year
    # Store the normal level on the log10 scale.
    monitor["baseline_mean"] = baseline_mean
    # Store the noise on the log10 scale.
    monitor["noise_sd"] = noise_sd
    # Store the shift in noise standard deviations.
    monitor["shift_sd"] = shift_sd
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
# 6. Continuing the current trend
# -----------------------------------------------------------------------------

# Define a function that continues the growth of the last weeks as a straight line on the log scale.
def continue_trend(levels, weeks_used, weeks_ahead):
    """Take the weekly levels so far, how many recent weeks to fit and how many weeks to continue; return the continued levels (first = newest observed level), or None with fewer than 2 weeks."""
    # Take the most recent weeks that define the trend.
    recent_levels = list(levels)[-weeks_used:]
    # A trend needs at least two weeks.
    if len(recent_levels) < 2:
        # Return no trend.
        return None
    # Number the recent weeks 0, 1, 2, ...
    week_numbers = np.arange(len(recent_levels))
    # Fit a straight line to log10 of the levels; its slope is the change in log10 per week.
    slope_per_week = np.polyfit(week_numbers, np.log10(recent_levels), 1)[0]
    # Start the continued line at the newest observed level, so it joins the curve.
    continued_levels = [recent_levels[-1]]
    # Go through the weeks ahead.
    for week_ahead in range(1, weeks_ahead + 1):
        # Multiply the newest level by the weekly growth factor once per week ahead.
        continued_levels.append(recent_levels[-1] * 10 ** (slope_per_week * week_ahead))
    # Return the continued levels.
    return continued_levels
