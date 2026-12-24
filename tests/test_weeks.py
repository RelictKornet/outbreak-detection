# =============================================================================
# Tests for week labels and seasons
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the ISO week labels, the end day of a week and the season a week
#   belongs to, on dates whose answer can be looked up in a calendar.
#
# Agenda:
#   1. Imports
#   2. Week labels
#   3. Seasons
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import date to build test dates.
from datetime import date

# Import the week functions under test.
from shared.rki_data import iso_week_label, week_label_to_sunday
# Import the season function under test.
from shared.season_monitor import season_of_week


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

# Define a test: weeks from week 40 on belong to the season of the same year, earlier weeks to the one before.
def test_season_of_week():
    """Week 40 of 2026 starts season 2026/27; week 39 of 2027 still belongs to it."""
    # Check the first week of the season.
    assert season_of_week("2026-W40") == 2026
    # Check the last week of the season.
    assert season_of_week("2027-W39") == 2026
    # Check the last week of the season before.
    assert season_of_week("2026-W39") == 2025
