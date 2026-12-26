# =============================================================================
# Simulated weekly series
# -----------------------------------------------------------------------------
# What this file does:
#   Draws the synthetic series used to calibrate thresholds and to measure
#   detection delays: outbreak-free Poisson counts, Poisson counts with an
#   outbreak, and standardised values (in noise units) without and with a flu wave.
#
# Agenda:
#   1. Imports
#   2. Poisson case counts
#   3. Standardised values
#
# How to use:
#   rng = np.random.default_rng(config.RANDOM_SEED)
#   series = make_normal_series(1000, 10.0, rng)
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Imports
# -----------------------------------------------------------------------------

# Import numpy for the random number generator type used in the type hints.
import numpy as np


# -----------------------------------------------------------------------------
# 2. Poisson case counts
# -----------------------------------------------------------------------------

# Define a function that simulates one series without any outbreak.
def make_normal_series(n_weeks: int, baseline_mean: float, rng: np.random.Generator) -> list[int]:
    """Take a number of weeks, the normal mean and a random generator; return outbreak-free Poisson counts."""
    # Draw n_weeks Poisson counts with the normal mean and turn them into a plain Python list.
    return rng.poisson(baseline_mean, n_weeks).tolist()


# Define a function that simulates one series with an outbreak that starts at the onset week and never ends.
def make_outbreak_series(baseline_mean, outbreak_factor, onset_week, weeks_after_onset, rng):
    """Take the normal mean, outbreak size, onset week, outbreak length and a generator; return counts with an outbreak."""
    # Draw the normal weeks before the outbreak.
    normal_part = rng.poisson(baseline_mean, onset_week).tolist()
    # Draw the outbreak weeks with the raised mean.
    outbreak_part = rng.poisson(outbreak_factor * baseline_mean, weeks_after_onset).tolist()
    # Join the two parts into one series.
    return normal_part + outbreak_part


# -----------------------------------------------------------------------------
# 3. Standardised values
# -----------------------------------------------------------------------------

# Define a function that simulates outbreak-free standardised values (mean 0, standard deviation 1).
def make_standard_normal_series(n_weeks: int, rng: np.random.Generator) -> list[float]:
    """Take a number of weeks and a random generator; return independent standard normal values."""
    # Draw n_weeks values from the standard normal distribution and turn them into a plain Python list.
    return rng.standard_normal(n_weeks).tolist()


# Define a function that simulates standardised values with a flu wave that starts in a given week and keeps growing.
def make_wave_series(n_weeks, start_index, rise_per_week, rng):
    """Take a number of weeks, the week of the wave start, the rise per week in noise units and a generator; return standardised values with a wave."""
    # Start with weeks that contain only noise.
    values = make_standard_normal_series(n_weeks, rng)
    # Go through the weeks from the wave start on.
    for week in range(start_index, n_weeks):
        # Add the wave, which has risen by one more step every week.
        values[week] = values[week] + (week - start_index + 1) * rise_per_week
    # Return the series.
    return values
