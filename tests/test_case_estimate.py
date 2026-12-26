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
#
# How to run (from the Code folder):
#   python3 -m pytest
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import pandas to build a small weekly table.
import pandas as pd

# Import the functions under test.
from shared.case_estimate import estimate_cases_per_100k, fit_cases_from_wastewater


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
