# =============================================================================
# Tests for week labels, seasons and the prediction
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the ISO week labels, the end day of a week and the season a week
#   belongs to, on dates whose answer can be looked up in a calendar, and the
#   prediction and the normal number of cases on values whose answer is known.
#
# Agenda:
#   1. Imports
#   2. Week labels
#   3. Seasons
#   4. Prediction
#   5. Combining viruses
#   6. Normal number of cases
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import date and timedelta to build test dates.
from datetime import date, timedelta

# Import numpy for the square root.
import numpy as np
# Import pandas to build small weekly tables.
import pandas as pd

# Import the week functions under test.
from shared.rki_data import iso_week_label, week_label_to_sunday
# Import the season and prediction functions under test.
from shared.season_monitor import combine_viruses, normal_case_level, predict_rest_of_year, season_of_week


# -----------------------------------------------------------------------------
# 2. Week labels
# -----------------------------------------------------------------------------

# Define a test: a Wednesday in December gets the right ISO week label.
def test_iso_week_label_of_a_wednesday():
    """Wednesday 16 Dec 2026 lies in ISO week 51 of 2026."""
    # Check the label.
    assert iso_week_label(date(2026, 12, 16)) == "2026-W51"


# Define a test: early January can belong to the last ISO week of the year before.
def test_iso_week_label_at_the_turn_of_the_year():
    """Friday 1 Jan 2027 still lies in ISO week 53 of 2026."""
    # Check the label.
    assert iso_week_label(date(2027, 1, 1)) == "2026-W53"


# Define a test: the end day of a reporting week is its Sunday.
def test_week_label_to_sunday():
    """ISO week 51 of 2026 ends on Sunday 20 Dec 2026."""
    # Check the end day.
    assert week_label_to_sunday("2026-W51") == date(2026, 12, 20)


# -----------------------------------------------------------------------------
# 3. Seasons
# -----------------------------------------------------------------------------

# Define a test: weeks after the baseline (week 36 on) belong to the season of the same year, earlier weeks to the one before.
def test_season_of_week():
    """Week 36 of 2026 starts season 2026/27; week 35 of 2027 still belongs to it."""
    # Check the first week of the season.
    assert season_of_week("2026-W36") == 2026
    # Check the last week of the season.
    assert season_of_week("2027-W35") == 2026
    # Check the last week of the season before.
    assert season_of_week("2026-W35") == 2025


# -----------------------------------------------------------------------------
# 4. Prediction
# -----------------------------------------------------------------------------

# Define a function that builds a small weekly table with Wednesdays as week ends.
def weekly_table(first_wednesday, values):
    """Take the first Wednesday and the weekly values; return a table with week_label, week_end and value."""
    # Start an empty list for the rows.
    rows = []
    # Go through the values.
    for index in range(len(values)):
        # Find the Wednesday of this week.
        week_end = first_wednesday + timedelta(days=7 * index)
        # Keep label, end day and value.
        rows.append({"week_label": iso_week_label(week_end), "week_end": week_end, "value": values[index]})
    # Return the table.
    return pd.DataFrame(rows)


# Define a test: without earlier years, a doubling trend keeps doubling until 31 December.
def test_prediction_follows_the_trend():
    """Values 1, 2, 4, 8 ending Wed 16 Dec 2026 continue as 16 (23 Dec) and 32 (30 Dec)."""
    # Build four weeks ending on Wednesday 16 Dec 2026.
    table = weekly_table(date(2026, 11, 25), [1, 2, 4, 8])
    # Predict the rest of the year with a trend over 4 weeks.
    predictions = predict_rest_of_year(table, 4)
    # Check the predicted weeks and values.
    assert [(row[0], round(row[2], 6)) for row in predictions] == [("2026-W52", 16), ("2026-W53", 32)]


# Define a test: a flat trend and an earlier year that doubled give the average of both on the log scale.
def test_prediction_combines_trend_and_earlier_year():
    """Flat trend (x1) and last year doubling from week 51 to 52 (x2) give x sqrt(2) in week 52; week 53 has no earlier year."""
    # Build last year: weeks 51 and 52 of 2025 (Wednesdays 17 and 24 Dec 2025) with a doubling.
    last_year = weekly_table(date(2025, 12, 17), [10, 20])
    # Build the current year: three flat weeks ending on Wednesday 16 Dec 2026 (week 51).
    this_year = weekly_table(date(2026, 12, 2), [5, 5, 5])
    # Join both years, oldest first.
    table = pd.concat([last_year, this_year], ignore_index=True)
    # Predict the rest of the year.
    predictions = predict_rest_of_year(table, 3)
    # Check week 52: the average of no change and a doubling on the log scale.
    assert predictions[0][0] == "2026-W52" and abs(predictions[0][2] - 5 * np.sqrt(2)) < 1e-9
    # Check week 53: no earlier year has week 53, so the flat trend alone.
    assert predictions[1][0] == "2026-W53" and abs(predictions[1][2] - 5) < 1e-9


# -----------------------------------------------------------------------------
# 5. Combining viruses
# -----------------------------------------------------------------------------

# Define a test: two viruses give the geometric mean in the weeks both have.
def test_combine_viruses_keeps_shared_weeks():
    """Values 10 and 1000 in the same week give 100; a week only one virus has is left out."""
    # Build the first virus with two weeks.
    first = weekly_table(date(2026, 12, 2), [10, 10])
    # Build the second virus with only the second week.
    second = weekly_table(date(2026, 12, 9), [1000])
    # Add the publication day both tables need.
    first["published"] = first["week_end"]
    # Add it to the second table too.
    second["published"] = second["week_end"]
    # Combine them.
    combined = combine_viruses([first, second])
    # Check that only the shared week is kept, with the geometric mean.
    assert combined["week_label"].tolist() == ["2026-W50"] and abs(combined["value"].iloc[0] - 100) < 1e-9


# -----------------------------------------------------------------------------
# 6. Normal number of cases
# -----------------------------------------------------------------------------

# Define a test: the normal number of cases is the mean of the quiet weeks and ignores the wave.
def test_normal_case_level():
    """A finished season with quiet weeks of 10 and 20 cases and two weeks of 5,000 cases: the normal level is 15."""
    # List the weeks 36 to 52 of 2023 and 1 to 35 of 2024.
    labels = [f"2023-W{week:02d}" for week in range(36, 53)] + [f"2024-W{week:02d}" for week in range(1, 36)]
    # Give the weeks 10 and 20 cases in turn.
    cases = [10, 20] * 26
    # Add a wave of two weeks.
    cases[20:22] = [5000, 5000]
    # Build the table.
    table = pd.DataFrame({"week_label": labels, "value": cases})
    # Check the mean of the 25 weeks with 10 and the 25 weeks with 20 cases.
    assert normal_case_level(table) == 15
