# =============================================================================
# Loading the RKI data
# -----------------------------------------------------------------------------
# What this file does:
#   Reads the national weekly wastewater curve (AMELAG), the weekly notified
#   cases (IfSG) and the weekly share of people ill (GrippeWeb) from data/raw/
#   and gives all of them the same week label ("2025-W48"), so they can be
#   compared week by week.
#
# Agenda:
#   1. Imports
#   2. Week labels
#   3. Wastewater
#   4. Reported cases
#   5. People ill (GrippeWeb)
#
# How to use:
#   wastewater = load_wastewater_weekly("Influenza A+B")
#   cases = load_cases_weekly(config.FLU_CASES_FILE)
#   ill = load_illness_weekly("ARE")
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import date and timedelta to turn week labels into calendar dates.
from datetime import date, timedelta

# Import pandas to read the tab-separated RKI files.
import pandas as pd

# Import the settings file with the file paths and codes.
from shared import config


# -----------------------------------------------------------------------------
# 2. Week labels
# -----------------------------------------------------------------------------

# Define a function that turns a calendar date into an ISO week label such as "2025-W48".
def iso_week_label(day):
    """Take a date; return its ISO week label, for example "2025-W48"."""
    # Get the ISO year and ISO week number of the date (an ISO week runs Monday to Sunday).
    iso_year, iso_week, weekday = day.isocalendar()
    # Join year and week into a label, with the week always written with two digits.
    return f"{iso_year}-W{iso_week:02d}"


# Define a function that returns the Sunday on which an ISO week ends.
def week_label_to_sunday(week_label):
    """Take an ISO week label such as "2025-W48"; return the Sunday that ends this week."""
    # Read the year from the first four characters.
    iso_year = int(week_label[:4])
    # Read the week number from the characters after "-W".
    iso_week = int(week_label[6:])
    # Return day 7 (Sunday) of that ISO week.
    return date.fromisocalendar(iso_year, iso_week, 7)


# -----------------------------------------------------------------------------
# 3. Wastewater
# -----------------------------------------------------------------------------

# Define a function that loads the national weekly wastewater curve of one virus.
def load_wastewater_weekly(virus):
    """Take an AMELAG virus type such as "Influenza A+B"; return a table with week_label, week_end, published and value."""
    # Read the national curve; each row is one week and one virus type.
    table = pd.read_csv(config.WASTEWATER_FILE, sep="\t")
    # Keep only the rows of the chosen virus.
    table = table[table["typ"] == virus]
    # Start empty lists for the columns of the result.
    week_labels = []
    # Start an empty list for the last day of each wastewater week.
    week_ends = []
    # Start an empty list for the day each value was published.
    published = []
    # Go through the weeks; datum is the Wednesday that ends an AMELAG week (Thursday to Wednesday).
    for datum in table["datum"]:
        # Turn the text "2025-12-03" into a date.
        week_end = date.fromisoformat(datum)
        # Label the week by the ISO week of its Wednesday, which puts the wastewater about half a week late (conservative).
        week_labels.append(iso_week_label(week_end))
        # Store the Wednesday that ends the week.
        week_ends.append(week_end)
        # Store the publication day: RKI publishes each week one week after it ends.
        published.append(week_end + timedelta(days=config.WASTEWATER_PUBLICATION_DELAY_DAYS))
    # Build the result table from the lists and the measured viral load (not the smoothed curve, which uses later data).
    result = pd.DataFrame({"week_label": week_labels, "week_end": week_ends, "published": published, "value": table["viruslast"].to_numpy()})
    # Return the table sorted from the oldest to the newest week.
    return result.sort_values("week_label").reset_index(drop=True)


# -----------------------------------------------------------------------------
# 4. Reported cases
# -----------------------------------------------------------------------------

# Define a function that loads weekly notified cases for the whole of Germany and all ages.
def load_cases_weekly(case_file):
    """Take the path of an RKI IfSG case file; return a table with week_label, week_end, published and value."""
    # Read the file; utf-8-sig removes the hidden byte-order mark at the start, and dtype=str keeps codes such as "00".
    table = pd.read_csv(case_file, sep="\t", encoding="utf-8-sig", dtype=str)
    # Keep only the rows for the whole of Germany.
    table = table[table["Region_Id"] == config.GERMANY_REGION_ID]
    # Keep only the rows for all ages together.
    table = table[table["Altersgruppe"] == config.ALL_AGES]
    # Start empty lists for the columns of the result.
    week_ends = []
    # Start an empty list for the day each count was published.
    published = []
    # Go through the reporting weeks, which are already ISO week labels.
    for week_label in table["Meldewoche"]:
        # Find the Sunday that ends the reporting week.
        week_end = week_label_to_sunday(week_label)
        # Store the Sunday.
        week_ends.append(week_end)
        # Store the publication day: RKI publishes the counts on the Thursday after the week.
        published.append(week_end + timedelta(days=config.CASES_PUBLICATION_DELAY_DAYS))
    # Turn the case counts from text into whole numbers.
    counts = table["Fallzahl"].astype(int).to_numpy()
    # Build the result table from the lists and the counts.
    result = pd.DataFrame({"week_label": table["Meldewoche"].to_numpy(), "week_end": week_ends, "published": published, "value": counts})
    # Return the table sorted from the oldest to the newest week.
    return result.sort_values("week_label").reset_index(drop=True)


# -----------------------------------------------------------------------------
# 5. People ill (GrippeWeb)
# -----------------------------------------------------------------------------

# Define a function that loads the weekly share of people with a new respiratory illness for the whole of Germany and all ages.
def load_illness_weekly(illness):
    """Take "ARE" (any acute respiratory illness) or "ILI" (flu-like illness); return a table with week_label, week_end and value (new illnesses per 100,000 people)."""
    # Read the GrippeWeb file.
    table = pd.read_csv(config.ILLNESS_FILE, sep="\t")
    # Keep only the chosen illness.
    table = table[table["Erkrankung"] == illness]
    # Keep only all ages together.
    table = table[table["Altersgruppe"] == config.ALL_AGES]
    # Keep only the whole of Germany.
    table = table[table["Region"] == config.GRIPPEWEB_GERMANY]
    # Start an empty list for the last day of each week.
    week_ends = []
    # Go through the weeks, which are already ISO week labels.
    for week_label in table["Kalenderwoche"]:
        # Store the Sunday that ends the week.
        week_ends.append(week_label_to_sunday(week_label))
    # Build the result table; the incidence is already weighted to the population by the RKI.
    result = pd.DataFrame({"week_label": table["Kalenderwoche"].to_numpy(), "week_end": week_ends, "value": table["Inzidenz"].to_numpy()})
    # Return the table sorted from the oldest to the newest week.
    return result.sort_values("week_label").reset_index(drop=True)
