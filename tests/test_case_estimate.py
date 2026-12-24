# =============================================================================
# Tests for the estimate of reported cases from wastewater
# -----------------------------------------------------------------------------
# What this file does:
#   Checks the straight-line fit on the log10 scale with made-up weeks whose
#   cases follow an exact rule, so slope, intercept and estimate are known, and
#   the prediction of reported cases from a flat wastewater curve.
#
# Agenda:
#   1. Imports
#   2. Fit and estimate
#   3. Prediction until 31 December
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import date and timedelta to build test weeks.
from datetime import date, timedelta

# Import pandas to build a small weekly table.
import pandas as pd

# Import the functions under test.
from shared.case_estimate import estimate_cases_per_100k, fit_cases_from_wastewater, predict_cases_rest_of_year
# Import the function that writes ISO week labels.
from shared.rki_data import iso_week_label


# -----------------------------------------------------------------------------
# 2. Fit and estimate
# -----------------------------------------------------------------------------

# Define a test: cases = 10 * wastewater^2 gives slope 2, intercept 1 and a perfect fit.
def test_fit_recovers_an_exact_rule():
    """Wastewater 1, 10, 100 with cases 10, 1000, 100000 give slope 2, intercept 1, R² 1, and 40 cases for wastewater 2."""
    # Build three weeks that follow the rule exactly.
    joined = pd.DataFrame({"wastewater": [1.0, 10.0, 100.0], "reported_per_100k": [10.0, 1000.0, 100000.0]})
    # Fit the line.
    fit = fit_cases_from_wastewater(joined)
    # Check the slope.
    assert abs(fit["slope"] - 2) < 1e-9
    # Check the intercept.
    assert abs(fit["intercept"] - 1) < 1e-9
    # Check the fit quality and the number of weeks.
    assert abs(fit["r_squared"] - 1) < 1e-9 and fit["n_weeks"] == 3
    # Check the estimate for a new wastewater value: 10 * 2^2 = 40.
    assert abs(estimate_cases_per_100k(fit, 2.0) - 40) < 1e-9


# -----------------------------------------------------------------------------
# 3. Prediction until 31 December
# -----------------------------------------------------------------------------

# Define a test: a flat wastewater curve gives the same predicted cases in every week until 31 December.
def test_prediction_of_cases_from_flat_wastewater():
    """Wastewater 100 in four weeks ending Wed 16 Dec 2026, cases = 10 * wastewater^2: 100000 cases in weeks 51, 52 and 53."""
    # Start an empty list for the weekly rows.
    rows = []
    # Go through four weeks ending on Wednesday 16 Dec 2026.
    for index in range(4):
        # Find the Wednesday of this week.
        week_end = date(2026, 11, 25) + timedelta(days=7 * index)
        # Keep label, end day and a flat value.
        rows.append({"week_label": iso_week_label(week_end), "week_end": week_end, "value": 100.0})
    # Predict the reported cases with the exact rule of the test above.
    predictions = predict_cases_rest_of_year(pd.DataFrame(rows), {"intercept": 1.0, "slope": 2.0}, 4)
    # Check the weeks: the newest week, then the rest of the year.
    assert [row[0] for row in predictions] == ["2026-W51", "2026-W52", "2026-W53"]
    # Check the values: 10 * 100^2 = 100000 in every week.
    assert all(abs(row[2] - 100000) < 1e-6 for row in predictions)
