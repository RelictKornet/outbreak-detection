# =============================================================================
# Prediction of the coming weeks with its uncertainty (website)
# -----------------------------------------------------------------------------
# What this file does:
#   Predicts a weekly curve (wastewater or reported cases) and measures how wrong the
#   same prediction was in the past. The result is a funnel: for every coming week
#   a low and a high value between which about 80 % of the past values lay. The
#   prediction starts with the trend of the last weeks and moves to the usual level
#   of the calendar week, so the funnel stops widening after some months.
#
# Agenda:
#   1. Imports
#   2. Predicting the coming weeks
#   3. Measuring past errors and building the funnel
#
# How to use:
#   funnel = prediction_funnel(load_wastewater_weekly("Influenza A+B"))
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import timedelta to step from week to week.
from datetime import timedelta

# Import numpy for logarithms, the straight line and quantiles.
import numpy as np

# Import the settings file with every fixed number.
from shared import config


# -----------------------------------------------------------------------------
# 2. Predicting the coming weeks
# -----------------------------------------------------------------------------

# Define a function that finds the usual level of a calendar week.
def usual_level(day, first_day, log_by_day):
    """Take a day, the first day of the series and the known log10 values by day; return the mean of the same week in all earlier years, or None when no earlier year has it."""
    # Start an empty list.
    values = []
    # Go back 52 weeks, so the same weekday is compared and a week 53 has a partner, too.
    earlier_day = day - timedelta(days=7 * config.WEEKS_PER_YEAR)
    # Go on until the start of the series.
    while earlier_day >= first_day:
        # Use the week when its value is known.
        if earlier_day in log_by_day:
            # Keep the value.
            values.append(log_by_day[earlier_day])
        # Go back another year.
        earlier_day = earlier_day - timedelta(days=7 * config.WEEKS_PER_YEAR)
    # Return nothing when no earlier year has this week.
    if len(values) == 0:
        # Say so.
        return None
    # Return the mean.
    return float(np.mean(values))


# Define a function that predicts the log10 values of the coming weeks, using only the weeks up to one position.
def predict_log_values(week_ends, log_values, position, n_weeks):
    """Take the last days and log10 values of a weekly series, the position of the last known week and the number of weeks to predict; return the predicted log10 values."""
    # Take the last known day and value.
    newest_day, newest_value = week_ends[position], log_values[position]
    # Look up the known values by day.
    log_by_day = dict(zip(week_ends[:position + 1], log_values[:position + 1]))
    # Take the recent weeks that define the trend.
    recent_values = log_values[position + 1 - config.PREDICTION_TREND_WEEKS:position + 1]
    # Fit a straight line; its slope is the change in log10 per week.
    slope = np.polyfit(range(len(recent_values)), recent_values, 1)[0]
    # Find the usual level of the last known week.
    level = usual_level(newest_day, week_ends[0], log_by_day)
    # Use the last known value when no earlier year has this week.
    if level is None:
        # Take the value itself.
        level = newest_value
    # Measure how far the last value lies from the usual level.
    distance = newest_value - level
    # Start the continued trend at the last value.
    trend_value = newest_value
    # Start with the full weight of the trend.
    trend_weight = config.PREDICTION_TREND_WEIGHT
    # Start an empty list for the predictions.
    predictions = []
    # Go through the weeks ahead.
    for weeks_ahead in range(1, n_weeks + 1):
        # Forecast 1, the fading trend: every further week adds less than the week before.
        trend_value = trend_value + slope * config.PREDICTION_TREND_FADING ** weeks_ahead
        # Find the usual level of the predicted week.
        predicted_level = usual_level(newest_day + timedelta(days=7 * weeks_ahead), week_ends[0], log_by_day)
        # Keep the level of the week before when no earlier year has this week.
        if predicted_level is not None:
            # Take the new level.
            level = predicted_level
        # Forecast 2, the usual level plus what is left of today's distance from it.
        usual_value = level + distance * config.PREDICTION_DISTANCE_FADING ** weeks_ahead
        # Combine both forecasts.
        predictions.append(trend_weight * trend_value + (1 - trend_weight) * usual_value)
        # Give the trend less weight in the next week.
        trend_weight = trend_weight * config.PREDICTION_TREND_FADING
    # Return the predictions.
    return predictions


# -----------------------------------------------------------------------------
# 3. Measuring past errors and building the funnel
# -----------------------------------------------------------------------------

# Define a function that makes the same prediction for every past week and collects its errors.
def past_errors(week_ends, log_values):
    """Take the last days and log10 values of a weekly series; return, for 1 to 52 weeks ahead, the list of errors (measured minus predicted, in log10)."""
    # Look up every value by its day.
    log_by_day = dict(zip(week_ends, log_values))
    # Start an empty list of errors for every week ahead.
    errors = [[] for week in range(config.WEEKS_PER_YEAR)]
    # Go through the past weeks, from the first one with a full year of data before it.
    for position in range(config.WEEKS_PER_YEAR, len(week_ends) - 1):
        # Predict the following year with the data known at that time.
        predictions = predict_log_values(week_ends, log_values, position, config.WEEKS_PER_YEAR)
        # Go through the predicted weeks.
        for index in range(config.WEEKS_PER_YEAR):
            # Find the day of this week.
            day = week_ends[position] + timedelta(days=7 * (index + 1))
            # Skip weeks without a measured value.
            if day in log_by_day:
                # Keep the error.
                errors[index].append(log_by_day[day] - predictions[index])
    # Return the errors.
    return errors


# Define a function that predicts the coming weeks as a funnel.
def prediction_funnel(table):
    """Take a weekly table (week_end, value), oldest week first; return the newest week and the predicted weeks as rows of [day, low value, high value]."""
    # List the last days of the weeks.
    week_ends = table["week_end"].tolist()
    # List the log10 values.
    log_values = np.log10(table["value"]).tolist()
    # Measure how wrong the prediction was in the past.
    errors = past_errors(week_ends, log_values)
    # Predict the coming weeks.
    predictions = predict_log_values(week_ends, log_values, len(week_ends) - 1, config.PREDICTION_WEEKS)
    # Read the newest value.
    newest_value = float(table["value"].iloc[-1])
    # Start the funnel at the newest week, where nothing is uncertain.
    funnel = [[str(week_ends[-1]), newest_value, newest_value]]
    # Start with no distance below and above the prediction.
    error_below, error_above = 0.0, 0.0
    # Go through the predicted weeks.
    for index in range(config.PREDICTION_WEEKS):
        # Measure the width while there are enough past errors; later weeks keep the last width.
        if index < len(errors) and len(errors[index]) >= config.PREDICTION_MIN_ERRORS:
            # Take the error at the lower end of the wanted share; the funnel never gets narrower again.
            error_below = min(error_below, np.quantile(errors[index], (1 - config.PREDICTION_COVERAGE) / 2))
            # Take the error at the upper end.
            error_above = max(error_above, np.quantile(errors[index], (1 + config.PREDICTION_COVERAGE) / 2))
        # Find the day of this week.
        day = week_ends[-1] + timedelta(days=7 * (index + 1))
        # Keep the low and the high value, back on the normal scale.
        funnel.append([str(day), float(10 ** (predictions[index] + error_below)), float(10 ** (predictions[index] + error_above))])
    # Return the funnel.
    return funnel
