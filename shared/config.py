# =============================================================================
# Settings for all scripts
# -----------------------------------------------------------------------------
# What this file does:
#   Holds every fixed number and file path of the project in one place, each with
#   its source (plan, RKI, supervisor feedback, or modelling choice), so the
#   simulation, the wastewater study and the website use the same values.
#
# Agenda:
#   1. Shared settings
#   2. Iteration 1: simulation study
#   3. RKI data files and their sources
#   4. Iteration 2: wastewater against reported cases
#   5. Website
#
# How to use:
#   from shared import config
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Shared settings
# -----------------------------------------------------------------------------

# Set the false-alarm budget: on average one false alarm per 52 weeks, so about one per year (plan).
ARL0_TARGET_WEEKS = 52
# Set the outbreak severity: the multiple of the normal level that counts as an outbreak and that every method should detect, a doubling (modelling choice).
OUTBREAK_SEVERITY = 2.0
# Set the seed of the random number generator so every run gives the same numbers (modelling choice).
RANDOM_SEED = 42
# Set how many outbreak-free series are used to calibrate each threshold (modelling choice).
N_CALIBRATION_SERIES = 500
# Set the length of each outbreak-free series, long enough that almost every series has a false alarm (modelling choice).
CALIBRATION_SERIES_WEEKS = 1000
# Set how many halving steps the threshold search makes for decimal thresholds (2^25 steps is far below 0.001).
N_BISECTION_STEPS = 25
# Set the largest decimal threshold tried for a CUSUM, and for every detector in iteration 2 and on the website (modelling choice).
MAX_CUSUM_THRESHOLD = 20.0


# -----------------------------------------------------------------------------
# 2. Iteration 1: simulation study
# -----------------------------------------------------------------------------

# Set the normal weekly mean number of cases (modelling choice).
BASELINE_MEAN = 10.0
# Set the outbreak sizes to test, from small (+10 %) to large (3x), because the winner may depend on the size (supervisor feedback, 4 Dec 2026).
TEST_OUTBREAK_FACTORS = [1.1, 1.2, 1.3, 1.5, 2.0, 3.0]
# Set how many outbreak series are used to measure the delay, also in iteration 2 (modelling choice).
N_OUTBREAK_SERIES = 2000
# Set the week in which the outbreak starts, counting from week 0 (modelling choice).
ONSET_WEEK = 20
# Set how many outbreak weeks follow the onset in each series (modelling choice).
WEEKS_AFTER_ONSET = 300
# Set the largest whole-number threshold tried for the fixed threshold and the jump rule (modelling choice).
MAX_WHOLE_NUMBER_THRESHOLD = 60


# -----------------------------------------------------------------------------
# 3. RKI data files and their sources
# -----------------------------------------------------------------------------

# Set the national weekly wastewater curve from AMELAG (RKI, see data/SOURCES.md).
WASTEWATER_FILE = "data/raw/amelag/amelag_aggregierte_kurve.tsv"
# Set the weekly notified influenza cases (RKI, see data/SOURCES.md).
FLU_CASES_FILE = "data/raw/rki_cases/IfSG_Influenzafaelle.tsv"
# Set the weekly notified RSV cases (RKI, see data/SOURCES.md).
RSV_CASES_FILE = "data/raw/rki_cases/IfSG_RSVfaelle.tsv"
# Set the weekly notified COVID-19 cases (RKI, see data/SOURCES.md).
COVID_CASES_FILE = "data/raw/rki_cases/IfSG_COVID-19-Faelle.tsv"
# Set the file in which the download script records the version of every raw file.
VERSIONS_FILE = "data/raw/versions.csv"
# Store, for every raw file, the RKI repository and the file path inside it (RKI open data on GitHub).
RAW_FILE_SOURCES = {}
# The national wastewater curve comes from the AMELAG repository.
RAW_FILE_SOURCES[WASTEWATER_FILE] = ("robert-koch-institut/Abwassersurveillance_AMELAG", "amelag_aggregierte_kurve.tsv")
# The influenza cases come from the influenza repository.
RAW_FILE_SOURCES[FLU_CASES_FILE] = ("robert-koch-institut/Influenzafaelle_in_Deutschland", "IfSG_Influenzafaelle.tsv")
# The RSV cases come from the RSV repository.
RAW_FILE_SOURCES[RSV_CASES_FILE] = ("robert-koch-institut/Respiratorische_Synzytialvirusfaelle_in_Deutschland", "IfSG_RSVfaelle.tsv")
# The COVID-19 cases come from the COVID-19 repository.
RAW_FILE_SOURCES[COVID_CASES_FILE] = ("robert-koch-institut/COVID-19-Faelle_in_Deutschland", "IfSG_COVID-19-Faelle.tsv")
# Set the region code for the whole of Germany in the RKI case files (RKI).
GERMANY_REGION_ID = "00"
# Set the age group code for all ages in the RKI case files (RKI).
ALL_AGES = "00+"
# Set how many days after the end of a wastewater week its value is published (AMELAG: data to Wednesday, published the next Wednesday).
WASTEWATER_PUBLICATION_DELAY_DAYS = 7
# Set how many days after the end of a reporting week (Sunday) the case count is published (RKI: Thursday).
CASES_PUBLICATION_DELAY_DAYS = 4


# -----------------------------------------------------------------------------
# 4. Iteration 2: wastewater against reported cases
# -----------------------------------------------------------------------------

# Set the wastewater virus type used in the case study and on the website (AMELAG column typ).
CASE_STUDY_VIRUS = "Influenza A+B"
# Set the first week of the outbreak-free baseline: the first quiet stretch in the flu wastewater data, which start in the middle of a wave in November 2023 (modelling choice).
BASELINE_FIRST_WEEK = "2024-W22"
# Set how many weeks in a row form the baseline, also on the website (modelling choice: 2024-W22 to W35, the quietest 14 weeks of wastewater in 2024).
BASELINE_WEEKS = 14
# Set the official start week of the outbreak that follows the baseline (RKI influenza weekly report KW 20/2025; first announced as week 1/2025).
OUTBREAK_START_WEEK = "2024-W51"
# Set how many weeks a simulated flu wave lasts, long enough for every detector to raise an alarm (modelling choice).
SIMULATED_WAVE_WEEKS = 20
# Set how much a simulated flu wave grows per week, for both signals (modelling choice: in the six weeks after the RKI wave starts 2024-W51 and 2025-W48, wastewater grew 1.3x-1.4x and cases 1.4x-1.5x per week).
WAVE_WEEKLY_GROWTH = 1.4
# Store which case file belongs to which wastewater virus type (RKI).
CASE_FILE_OF_VIRUS = {}
# Pair influenza A and B in wastewater with notified influenza cases.
CASE_FILE_OF_VIRUS["Influenza A+B"] = FLU_CASES_FILE
# Pair RSV A and B in wastewater with notified RSV cases.
CASE_FILE_OF_VIRUS["RSV A+B"] = RSV_CASES_FILE
# Pair SARS-CoV-2 in wastewater with notified COVID-19 cases.
CASE_FILE_OF_VIRUS["SARS-CoV-2"] = COVID_CASES_FILE
# Set the first week used to fit reported cases to wastewater, after COVID-19 testing rules ended in spring 2023 (modelling choice).
CASE_FIT_FIRST_WEEK = "2023-W40"


# -----------------------------------------------------------------------------
# 5. Website
# -----------------------------------------------------------------------------

# 5.1 Where the website is written and when data come
# Set the folder the website is written to; its content is published as it is.
WEBSITE_FOLDER = "website/public"

# 5.2 Settings on the website (one sentence at the top; visitors change these values in the browser)
# The default of every setting is the value used in iteration 2 above, so the website opens with the evaluated method.
# Set the viruses a visitor can tick, alone or combined: [AMELAG column typ, short name on the page] (RKI AMELAG).
WEBSITE_VIRUSES = [
    ["Influenza A+B", "flu"],
    ["RSV A+B", "RSV"],
    ["SARS-CoV-2", "COVID-19"],
]
# Set the method the website opens with, a name from SIGNAL_DETECTORS in shared/detectors.py (no false alarms on wastewater in iteration 2).
WEBSITE_DEFAULT_METHOD = "CUSUM"
# List the signals the alarm can use, with the names of iteration 2; the page opens with the first one.
WEBSITE_SIGNALS = ["Wastewater", "Reported cases"]
# Set the longest false-alarm budget a visitor can type, in years (modelling choice: the simulated series are 1,000 weeks long, so much longer budgets cannot be measured).
WEBSITE_MAX_FALSE_ALARM_YEARS = 5
# Set the weeks of a year, to turn a budget typed in years or months into weeks.
WEEKS_PER_YEAR = 52
# Set the smallest and the largest outbreak severity a visitor can type, as a multiple of the baseline (default OUTBREAK_SEVERITY; 1.1 is the smallest outbreak of iteration 1).
WEBSITE_SEVERITY_LIMITS = [1.1, 50]
# Set how many weeks in a row the signal must be back to normal before an alarm or an outbreak is over (modelling choice: one month, so a short dip does not split a wave in two).
WEBSITE_QUIET_WEEKS = 4
# Set how many predicted weeks the page shows at first (modelling choice: half a year, enough for the rest of a winter wave).
WEBSITE_DEFAULT_PREDICTION_WEEKS = 26
# Set how many years ahead a visitor can look at most (only protects the page from typing errors in the date).
WEBSITE_LONGEST_PREDICTION_YEARS = 10

# 5.3 Prediction of the coming weeks (shared/prediction.py)
# Set how many weeks are computed; later weeks repeat the last year, because only the usual level of the calendar week is left by then.
PREDICTION_WEEKS = 104
# Set how many recent weeks define the trend (modelling choice: one month).
PREDICTION_TREND_WEEKS = 4
# Set how much of the weekly trend is left after every further week (0.8 had about the smallest past errors for all three viruses, while a constant trend overshoots).
PREDICTION_TREND_FADING = 0.8
# Set the weight of the trend in the first predicted week; it fades in the same way (modelling choice: half trend, half usual level).
PREDICTION_TREND_WEIGHT = 0.5
# Set how much of today's distance from the usual level is left after every further week (0.8, 0.9 and 0.95 gave similar past errors).
PREDICTION_DISTANCE_FADING = 0.9
# Set the share of past values that lies inside the funnel (modelling choice).
PREDICTION_COVERAGE = 0.8
# Set how many past errors are needed to measure the width; for weeks with fewer the funnel keeps its width (modelling choice).
PREDICTION_MIN_ERRORS = 10

# 5.4 Page layout
# Set the title in the top left corner of the page.
WEBSITE_TITLE = "Outbreak Detector Germany"
# List the sections below the status line, in the order they appear.
# Each entry: [file in website/sections/ without .html, heading on the page].
WEBSITE_SECTIONS = [
    ["chart", "Wastewater, reported cases and alarm"],
    ["comparison", "Wastewater or reported cases: which alarm comes first?"],
    ["prediction", "Prediction (range of likely values)"],
    ["sources", "Data sources (official, free to download)"],
]

# 5.5 People named in the imprint
# Set the student who built the project.
WEBSITE_STUDENT = "Jonas Schmidt"
# Set the supervisor.
WEBSITE_SUPERVISOR = "Yingze Hou"
# Set the professor who heads the Business Analytics professorship.
WEBSITE_PROFESSOR = "Prof. Jingui Xie"
