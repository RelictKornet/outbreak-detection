# =============================================================================
# Estimating reported cases from wastewater
# -----------------------------------------------------------------------------
# What this file does:
#   Fits a straight line between log10 of the wastewater value and log10 of the
#   reported cases per 100,000 people, week by week, and uses it to estimate the
#   reported cases of the newest wastewater week and, from the wastewater
#   prediction, of every week until 31 December. Cases that are never reported
#   (people who are ill but not tested) are not part of the estimate.
#
# Agenda:
#   1. Imports
#   2. Joining wastewater and reported cases
#   3. Fitting the line
#   4. Estimating the cases of one week
#   5. Predicting reported cases until 31 December
#
# How to use:
#   joined = join_wastewater_and_cases("Influenza A+B")
#   fit = fit_cases_from_wastewater(joined)
#   cases_per_100k = estimate_cases_per_100k(fit, joined["wastewater"].iloc[-1])
#   prediction = predict_cases_rest_of_year(load_wastewater_weekly(virus), fit, 4)
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import numpy for logarithms and the straight-line fit.
import numpy as np

# Import the settings file with the case files and the first week of the fit.
from shared import config
# Import the functions that load the RKI files and turn a week label into its Sunday.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly, week_label_to_sunday
# Import the wastewater prediction until 31 December.
from shared.season_monitor import predict_rest_of_year


# -----------------------------------------------------------------------------
# 2. Joining wastewater and reported cases
# -----------------------------------------------------------------------------

# Define a function that puts the wastewater value and the reported cases per 100,000 people of one virus side by side.
def join_wastewater_and_cases(virus):
    """Take a wastewater virus type; return one row per week with week_label, wastewater and reported_per_100k, from config.CASE_FIT_FIRST_WEEK on."""
    # Load the wastewater curve of this virus.
    wastewater = load_wastewater_weekly(virus)
    # Load the reported cases per 100,000 people of the same virus.
    cases = load_cases_weekly(config.CASE_FILE_OF_VIRUS[virus], "Inzidenz")
    # Keep only the weeks that appear in both tables.
    joined = wastewater[["week_label", "value"]].merge(cases[["week_label", "value"]], on="week_label", suffixes=("_wastewater", "_cases"))
    # Give the two value columns readable names.
    joined = joined.rename(columns={"value_wastewater": "wastewater", "value_cases": "reported_per_100k"})
    # Keep the weeks from the first week of the fit on.
    joined = joined[joined["week_label"] >= config.CASE_FIT_FIRST_WEEK]
    # Keep only weeks with at least some reported cases, because log10(0) does not exist.
    joined = joined[joined["reported_per_100k"] > 0]
    # Return the table, oldest week first.
    return joined.reset_index(drop=True)


# -----------------------------------------------------------------------------
# 3. Fitting the line
# -----------------------------------------------------------------------------

# Define a function that fits log10(reported cases per 100,000) = intercept + slope * log10(wastewater).
def fit_cases_from_wastewater(joined):
    """Take the joined weekly table; return a dict with intercept, slope, r_squared and n_weeks of the straight-line fit on the log10 scale."""
    # Take log10 of the wastewater values.
    log_wastewater = np.log10(joined["wastewater"].to_numpy())
    # Take log10 of the reported cases per 100,000 people.
    log_cases = np.log10(joined["reported_per_100k"].to_numpy())
    # Fit the straight line by least squares; polyfit returns the slope first, then the intercept.
    slope, intercept = np.polyfit(log_wastewater, log_cases, 1)
    # Measure how well the line fits: the squared correlation, between 0 (no link) and 1 (perfect line).
    r_squared = np.corrcoef(log_wastewater, log_cases)[0, 1] ** 2
    # Return the fit.
    return {"intercept": float(intercept), "slope": float(slope), "r_squared": float(r_squared), "n_weeks": len(joined)}


# -----------------------------------------------------------------------------
# 4. Estimating the cases of one week
# -----------------------------------------------------------------------------

# Define a function that turns one wastewater value into estimated reported cases per 100,000 people.
def estimate_cases_per_100k(fit, wastewater_value):
    """Take the fit and a wastewater value; return the estimated reported cases per 100,000 people."""
    # Put the value on the fitted line and go back from log10.
    return 10 ** (fit["intercept"] + fit["slope"] * np.log10(wastewater_value))


# -----------------------------------------------------------------------------
# 5. Predicting reported cases until 31 December
# -----------------------------------------------------------------------------

# Define a function that turns the wastewater prediction of one virus into predicted reported cases.
def predict_cases_rest_of_year(wastewater_table, fit, weeks_used):
    """Take the weekly wastewater table of one virus, its fit and the weeks of the trend; return a list of [week label, Sunday of the week, reported cases per 100,000 people] from the newest week until 31 December."""
    # Take the newest wastewater week.
    newest = wastewater_table.iloc[-1]
    # Start the list with the estimate of the newest week, where the prediction begins.
    predictions = [[newest["week_label"], week_label_to_sunday(newest["week_label"]), estimate_cases_per_100k(fit, newest["value"])]]
    # Go through the predicted wastewater weeks; the history of the cases is not used.
    for week_label, week_end, wastewater_value in predict_rest_of_year(wastewater_table, weeks_used):
        # Turn the predicted wastewater value into reported cases with the fitted line.
        predictions.append([week_label, week_label_to_sunday(week_label), estimate_cases_per_100k(fit, wastewater_value)])
    # Return the predictions.
    return predictions
