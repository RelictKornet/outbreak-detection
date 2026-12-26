# =============================================================================
# Tests for week labels and combined viruses
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the ISO week labels and the end day of a week on dates whose answer can be
#   looked up in a calendar, and combined viruses on values whose answer is known.
#
# Agenda:
#   1. Imports
#   2. Week labels
#   3. Combining viruses
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import date and timedelta to build test dates.
from datetime import date, timedelta

# Import pandas to build small weekly tables.
import pandas as pd

# Import the week functions under test.
from shared.rki_data import iso_week_label, week_label_to_sunday
# Import the function that combines viruses.
from shared.signal_monitor import combine_viruses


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
# 3. Combining viruses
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
