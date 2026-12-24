# =============================================================================
# Iteration 2c: how many reported cases does the wastewater level stand for?
# -----------------------------------------------------------------------------
# What this script does:
#   For influenza, RSV and SARS-CoV-2 it fits a straight line between the
#   wastewater value and the reported cases per 100,000 people (both on a log10
#   scale) and uses it to estimate the reported cases of the newest wastewater
#   week, before the case numbers of that week are complete, and of every week
#   until 31 December from the wastewater prediction. Cases that are never
#   reported are not included. The website shows the same estimates.
#
# Agenda:
#   1. Settings and shared code
#   2. Running the estimate
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 iteration_2_wastewater/cases_from_wastewater.py
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import sys to tell Python where the shared code files are.
import sys
# Import Path to find the Code folder and to create output folders.
from pathlib import Path

# Import pandas for tables.
import pandas as pd

# Add the Code folder (one level above iteration_2_wastewater/) to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import the settings file with every fixed number.
from shared import config
# Import the estimate shared with the website.
from shared.case_estimate import estimate_cases_per_100k, fit_cases_from_wastewater, join_wastewater_and_cases, predict_cases_rest_of_year
# Import the function that loads the wastewater curve.
from shared.rki_data import load_wastewater_weekly


# -----------------------------------------------------------------------------
# 2. Running the estimate
# -----------------------------------------------------------------------------

# Run the estimate only when this file is started directly.
if __name__ == "__main__":
    # 2.1 Prepare the output folder.
    # Create the results folder of iteration 2 if it does not exist yet.
    Path("iteration_2_wastewater/results").mkdir(parents=True, exist_ok=True)

    # 2.2 Fit every virus and estimate its newest week.
    # Start an empty list for the result rows.
    rows = []
    # Start an empty list for the weekly tables.
    weekly_tables = []
    # Start an empty list for the predicted weeks.
    prediction_rows = []
    # Go through the viruses one by one.
    for virus in config.CASE_FILE_OF_VIRUS:
        # Join wastewater and reported cases of this virus.
        joined = join_wastewater_and_cases(virus)
        # Fit the straight line.
        fit = fit_cases_from_wastewater(joined)
        # Add the estimate of every week, so fitted and reported values can be compared in Excel.
        joined["estimated_per_100k"] = estimate_cases_per_100k(fit, joined["wastewater"])
        # Add the virus name as a column, so the saved file says which rows belong to which virus.
        joined.insert(0, "virus", virus)
        # Keep the weekly table for saving.
        weekly_tables.append(joined)
        # Load the wastewater curve of this virus.
        wastewater = load_wastewater_weekly(virus)
        # Take the newest wastewater week, which may be newer than the newest complete case week.
        newest = wastewater.iloc[-1]
        # Go through the predicted weeks until 31 December, with the default weeks of the trend.
        for week_label, week_end, cases_per_100k in predict_cases_rest_of_year(wastewater, fit, config.WEBSITE_TREND_WEEKS_USED):
            # Keep one row per virus and week.
            prediction_rows.append({"virus": virus, "week_label": week_label, "week_end": week_end, "predicted_per_100k": cases_per_100k})
        # Store the fit and the estimate of the newest week.
        rows.append({"virus": virus, "first_week": config.CASE_FIT_FIRST_WEEK, "n_weeks": fit["n_weeks"], "intercept": fit["intercept"], "slope": fit["slope"], "r_squared": fit["r_squared"], "newest_week": newest["week_label"], "estimated_per_100k": estimate_cases_per_100k(fit, newest["value"])})

    # 2.3 Save the tables.
    # Combine the result rows into a table, rounded to 4 decimals so tiny rounding differences do not change the file.
    results = pd.DataFrame(rows).round(4)
    # Save the fits and estimates.
    results.to_csv("iteration_2_wastewater/results/cases_from_wastewater.csv", index=False)
    # Save the weekly values behind the fits, rounded to 6 decimals.
    pd.concat(weekly_tables).round(6).to_csv("iteration_2_wastewater/results/cases_from_wastewater_weekly.csv", index=False)
    # Save the predicted reported cases until 31 December, rounded to 4 decimals.
    pd.DataFrame(prediction_rows).round(4).to_csv("iteration_2_wastewater/results/cases_prediction.csv", index=False)

    # 2.4 Print the results.
    # Print the title.
    print(f"Reported cases per 100,000 people estimated from wastewater (fit on log10 scale, weeks from {config.CASE_FIT_FIRST_WEEK})")
    # Go through the result rows.
    for index, row in results.iterrows():
        # Print one line per virus.
        print(f"  {row['virus']:14s} slope {row['slope']:.2f}, R² {row['r_squared']:.2f} ({row['n_weeks']} weeks); {row['newest_week']}: {row['estimated_per_100k']:.1f} reported cases per 100,000")
