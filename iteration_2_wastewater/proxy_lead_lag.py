# =============================================================================
# Iteration 2a: does wastewater lead reported cases?
# -----------------------------------------------------------------------------
# What this script does:
#   For influenza, RSV and SARS-CoV-2 it lines up the national weekly wastewater
#   curve with the weekly notified cases and measures, for lags of -4 to +4 weeks,
#   how strongly this week's wastewater moves with the cases some weeks later.
#   A positive best lag means wastewater moves first. This answers which proxy to
#   pick and why, with numbers.
#
# Agenda:
#   1. Settings and shared code
#   2. Pairing each wastewater virus with its case file
#   3. Joining the two signals week by week
#   4. Measuring the correlation at each lag
#   5. Running the experiment
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 iteration_2_wastewater/proxy_lead_lag.py
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import sys to tell Python where the shared code files are.
import sys
# Import timedelta to step from one week to the next.
from datetime import timedelta
# Import Path to find the Code folder and to create output folders.
from pathlib import Path

# Import numpy to take logarithms.
import numpy as np
# Import pandas for tables, shifting and correlations.
import pandas as pd

# Add the Code folder (one level above iteration_2_wastewater/) to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import the settings file with every fixed number.
from shared import config
# Import the functions that load the RKI files and handle week labels.
from shared.rki_data import iso_week_label, load_cases_weekly, load_wastewater_weekly


# -----------------------------------------------------------------------------
# 2. Pairing each wastewater virus with its case file
# -----------------------------------------------------------------------------

# Store which case file belongs to which wastewater virus type.
virus_pairs = {}
# Pair influenza A and B in wastewater with notified influenza cases.
virus_pairs["Influenza A+B"] = config.FLU_CASES_FILE
# Pair RSV A and B in wastewater with notified RSV cases.
virus_pairs["RSV A+B"] = config.RSV_CASES_FILE
# Pair SARS-CoV-2 in wastewater with notified COVID-19 cases.
virus_pairs["SARS-CoV-2"] = config.COVID_CASES_FILE


# -----------------------------------------------------------------------------
# 3. Joining the two signals week by week
# -----------------------------------------------------------------------------

# Define a function that puts wastewater and cases of one virus side by side, one row per week.
def join_weekly(virus, case_file):
    """Take a wastewater virus type and a case file; return one row per week with both values on a log10 scale."""
    # Load the wastewater curve of this virus.
    wastewater = load_wastewater_weekly(virus)
    # Load the notified cases.
    cases = load_cases_weekly(case_file)
    # Keep only the weeks that appear in both tables.
    joined = wastewater[["week_label", "value"]].merge(cases[["week_label", "value"]], on="week_label", suffixes=("_wastewater", "_cases"))
    # Find the Sunday of the first common week, starting from the Wednesday of the first wastewater week.
    first_sunday = wastewater["week_end"].min() + timedelta(days=4)
    # Start an empty list for every week label between the first and the last common week.
    all_weeks = []
    # Start stepping from the first Sunday.
    day = first_sunday
    # Step one week at a time until the newest week, so missing weeks show up as gaps.
    while iso_week_label(day) <= joined["week_label"].max():
        # Store the label of this week.
        all_weeks.append(iso_week_label(day))
        # Move on by seven days.
        day = day + timedelta(days=7)
    # Give the table one row for every week; weeks missing in the data get empty values.
    joined = joined.set_index("week_label").reindex(all_weeks)
    # Take log10 of the wastewater values, so a doubling is always the same step.
    joined["log_wastewater"] = np.log10(joined["value_wastewater"])
    # Take log10 of the cases plus one, because a week can have zero cases and log10(0) does not exist.
    joined["log_cases"] = np.log10(joined["value_cases"] + 1)
    # Return the table with the week label as a normal column again.
    return joined.reset_index(names="week_label")


# -----------------------------------------------------------------------------
# 4. Measuring the correlation at each lag
# -----------------------------------------------------------------------------

# Define a function that correlates wastewater with cases shifted by each lag.
def lag_correlations(joined, virus):
    """Take the joined weekly table of one virus; return one row per lag with the correlations of levels and of weekly changes."""
    # Compute the week-to-week change of log wastewater; changes remove the shared winter peak that makes levels look related.
    wastewater_change = joined["log_wastewater"].diff()
    # Compute the week-to-week change of log cases.
    cases_change = joined["log_cases"].diff()
    # Start an empty list for the result rows.
    rows = []
    # Try every lag from -MAX_LAG_WEEKS to +MAX_LAG_WEEKS.
    for lag_weeks in range(-config.MAX_LAG_WEEKS, config.MAX_LAG_WEEKS + 1):
        # Move the case changes up by the lag, so wastewater in week t meets cases in week t + lag.
        later_cases_change = cases_change.shift(-lag_weeks)
        # Move the case levels up by the lag in the same way.
        later_cases_level = joined["log_cases"].shift(-lag_weeks)
        # Correlate the weekly changes (weeks with a gap are left out automatically).
        correlation_changes = wastewater_change.corr(later_cases_change)
        # Correlate the levels for comparison.
        correlation_levels = joined["log_wastewater"].corr(later_cases_level)
        # Count the weeks that entered the correlation of changes.
        n_weeks = int((wastewater_change.notna() & later_cases_change.notna()).sum())
        # Store the row for this lag.
        rows.append({"virus": virus, "lag_weeks": lag_weeks, "n_weeks": n_weeks, "corr_changes": correlation_changes, "corr_levels": correlation_levels})
    # Return the rows as a table.
    return pd.DataFrame(rows)


# -----------------------------------------------------------------------------
# 5. Running the experiment
# -----------------------------------------------------------------------------

# Run the whole experiment only when this file is started directly.
if __name__ == "__main__":
    # 5.1 Prepare the output folder.
    # Create the results folder of iteration 2 if it does not exist yet.
    Path("iteration_2_wastewater/results").mkdir(parents=True, exist_ok=True)

    # 5.2 Join and correlate every virus.
    # Start an empty list for the joined tables.
    joined_tables = []
    # Start an empty list for the correlation tables.
    result_tables = []
    # Go through the virus pairs one by one.
    for virus in virus_pairs:
        # Join wastewater and cases of this virus.
        joined = join_weekly(virus, virus_pairs[virus])
        # Add the virus name as a column, so the saved file says which rows belong to which virus.
        joined.insert(0, "virus", virus)
        # Keep the joined table for saving.
        joined_tables.append(joined)
        # Keep the correlations of this virus.
        result_tables.append(lag_correlations(joined, virus))

    # 5.3 Save the tables.
    # Save the joined weekly data, rounded to 6 decimals, so it can be checked in Excel.
    pd.concat(joined_tables).round(6).to_csv("iteration_2_wastewater/results/wastewater_and_cases_weekly.csv", index=False)
    # Combine the correlation tables of all viruses.
    results = pd.concat(result_tables)
    # Round to 4 decimals, so tiny rounding differences between runs do not change the file.
    results = results.round(4)
    # Save the correlations.
    results.to_csv("iteration_2_wastewater/results/proxy_lead_lag.csv", index=False)

    # 5.4 Print the results.
    # Print the title.
    print("Correlation of wastewater in week t with cases in week t + lag (positive lag = wastewater moves first)")
    # Go through the viruses one by one.
    for virus in virus_pairs:
        # Take the rows of this virus.
        virus_rows = results[results["virus"] == virus]
        # Find the row with the strongest correlation of weekly changes.
        best_row = virus_rows.loc[virus_rows["corr_changes"].idxmax()]
        # Print the virus and its best lag.
        print(f"\n  {virus}: strongest link of weekly changes at lag {int(best_row['lag_weeks']):+d} weeks (r = {best_row['corr_changes']:.2f}, {int(best_row['n_weeks'])} weeks)")
        # Print the column headings.
        print("    lag   weeks   r(changes)   r(levels)")
        # Go through the lags of this virus.
        for index, row in virus_rows.iterrows():
            # Print one line per lag.
            print(f"    {int(row['lag_weeks']):+d}    {int(row['n_weeks']):5d}      {row['corr_changes']:5.2f}       {row['corr_levels']:5.2f}")
