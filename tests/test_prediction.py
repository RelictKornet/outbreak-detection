# =============================================================================
# Tests for the prediction and its uncertainty
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the prediction of the coming weeks and the funnel around it on made-up
#   series whose answer can be worked out by hand.
#
# Agenda:
#   1. Imports
#   2. Predicted values
#   3. Funnel
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import date and timedelta to build test weeks.
from datetime import date, timedelta

# Import numpy to compare lists of numbers.
import numpy as np
# Import pandas to build small weekly tables.
import pandas as pd

# Import the settings file with every fixed number.
from shared import config
# Import the prediction functions under test.
from shared.prediction import predict_log_values, prediction_funnel


# -----------------------------------------------------------------------------
# 2. Predicted values
# -----------------------------------------------------------------------------

# Define a function that lists the last days of consecutive weeks.
def week_ends_until(last_day, n_weeks):
    """Take the last day of the last week and the number of weeks; return the last days of all weeks, oldest first."""
    # Start an empty list.
    week_ends = []
    # Go through the weeks.
    for index in range(n_weeks):
        # Add the last day of this week.
        week_ends.append(last_day - timedelta(days=7 * (n_weeks - 1 - index)))
    # Return the days.
    return week_ends


# Define a test: without earlier years, half the forecast follows the fading trend.
def test_trend_fades():
    """Values 0, 1, 2, 3: the trend adds 0.8 and has half the weight in the first week, so 3.4; in the second it adds 0.64 and has the weight 0.4, so 3.576."""
    # Predict two weeks from four weeks of the same year.
    predictions = predict_log_values(week_ends_until(date(2026, 12, 16), 4), [0.0, 1.0, 2.0, 3.0], 3, 2)
    # Check both values.
    assert np.allclose(predictions, [3.4, 3 + 0.4 * 1.44])


# Define a test: a flat curve moves to the usual level of the calendar week.
def test_prediction_moves_to_the_usual_level():
    """Last year the level was 1 in every week, now it is 2: the distance of 1 fades to 0.9 in the usual forecast, so the first week is (2 + 1.9) / 2, and after two years it is 1."""
    # List 56 weeks: a year at level 1 and four weeks at level 2.
    week_ends = week_ends_until(date(2026, 12, 16), 56)
    # Predict two years.
    predictions = predict_log_values(week_ends, [1.0] * 52 + [2.0] * 4, 55, 104)
    # Check the first week.
    assert abs(predictions[0] - 1.95) < 1e-9
    # Check a week whose earlier year had level 1, long after the distance has faded.
    assert abs(predictions[90] - 1.0) < 1e-3


# -----------------------------------------------------------------------------
# 3. Funnel
# -----------------------------------------------------------------------------

# Define a test: a curve that never surprised has a funnel without width.
def test_predictable_curve_has_no_width():
    """A flat curve of 100 is predicted as 100 to 100 in every week."""
    # Build 80 flat weeks.
    table = pd.DataFrame({"week_end": week_ends_until(date(2026, 12, 16), 80), "value": 100.0})
    # Check the newest week and all predicted weeks.
    assert np.allclose([row[1:] for row in prediction_funnel(table)], [[100.0, 100.0]] * (config.PREDICTION_WEEKS + 1))


# Define a test: the funnel of a noisy curve starts at the newest value and never gets narrower.
def test_funnel_only_widens():
    """For random values, high divided by low never falls from one week to the next and is constant after 52 weeks."""
    # Simulate 150 weeks.
    values = 10 ** np.random.default_rng(config.RANDOM_SEED).normal(2, 0.3, 150)
    # Build the funnel.
    funnel = prediction_funnel(pd.DataFrame({"week_end": week_ends_until(date(2026, 12, 16), 150), "value": values}))
    # Compute the width of every week.
    widths = np.array([row[2] / row[1] for row in funnel])
    # Check the newest week.
    assert funnel[0] == ["2026-12-16", values[-1], values[-1]]
    # Check that the width never falls.
    assert np.all(np.diff(widths) > -1e-9)
    # Check that it stays constant after a year.
    assert np.allclose(widths[config.WEEKS_PER_YEAR:], widths[-1])
