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
# Set the outbreak size every CUSUM is tuned for: a doubling of the normal level (modelling choice).
CUSUM_OUTBREAK_FACTOR = 2.0
# Set the seed of the random number generator so every run gives the same numbers (modelling choice).
RANDOM_SEED = 42
# Set how many outbreak-free series are used to calibrate each threshold (modelling choice).
N_CALIBRATION_SERIES = 500
# Set the length of each outbreak-free series, long enough that almost every series has a false alarm (modelling choice).
CALIBRATION_SERIES_WEEKS = 1000
# Set how many halving steps the threshold search makes for decimal thresholds (2^25 steps is far below 0.001).
N_BISECTION_STEPS = 25
# Set the largest decimal threshold tried for a CUSUM (modelling choice).
MAX_CUSUM_THRESHOLD = 20.0


# -----------------------------------------------------------------------------
# 2. Iteration 1: simulation study
# -----------------------------------------------------------------------------

# Set the normal weekly mean number of cases (modelling choice).
BASELINE_MEAN = 10.0
# Set the outbreak sizes to test, from small (+10 %) to large (3x), because the winner may depend on the size (supervisor feedback, 4 Dec 2026).
TEST_OUTBREAK_FACTORS = [1.1, 1.2, 1.3, 1.5, 2.0, 3.0]
# Set how many outbreak series are used to measure the delay (modelling choice).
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
# Set the weekly share of people with a new acute respiratory illness, estimated from the GrippeWeb panel (RKI, see data/SOURCES.md).
ILLNESS_FILE = "data/raw/grippeweb/GrippeWeb_Daten_des_Wochenberichts.tsv"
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
# The share of people ill comes from the GrippeWeb repository.
RAW_FILE_SOURCES[ILLNESS_FILE] = ("robert-koch-institut/GrippeWeb_Daten_des_Wochenberichts", "GrippeWeb_Daten_des_Wochenberichts.tsv")
# Set the region name for the whole of Germany in the GrippeWeb file (RKI).
GRIPPEWEB_GERMANY = "Bundesweit"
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
# Set the first calendar week of the summer weeks that define the outbreak-free baseline (modelling choice).
BASELINE_FIRST_WEEK = 22
# Set the last calendar week of the summer baseline (modelling choice).
BASELINE_LAST_WEEK = 35
# Set the calendar week in which every season starts, as in RKI reports (RKI).
SEASON_FIRST_WEEK = 40
# Set the first season to evaluate by its start year; 2023/24 has no wastewater summer before it (AMELAG flu starts Nov 2023).
FIRST_CASE_STUDY_SEASON = 2024
# Store RKI's official start week of each flu wave, from RKI's end-of-season weekly reports.
RKI_FLU_WAVE_START = {}
# Season 2024/25: wave from week 51/2024 to week 14/2025 (RKI influenza weekly report KW 20/2025; first announced as week 1/2025).
RKI_FLU_WAVE_START[2024] = "2024-W51"
# Season 2025/26: wave from week 48/2025 to week 10/2026 (RKI influenza weekly report KW 13/2026).
RKI_FLU_WAVE_START[2025] = "2025-W48"
# Set the largest lag in weeks tested between wastewater and cases (modelling choice).
MAX_LAG_WEEKS = 4


# -----------------------------------------------------------------------------
# 5. Website
# -----------------------------------------------------------------------------

# 5.1 Where the website is written and when data come
# Set the folder the website is written to; its content is published as it is.
WEBSITE_FOLDER = "website/public"
# Set how many days after a wastewater release the next one is expected (AMELAG publishes weekly).
DAYS_BETWEEN_RELEASES = 7

# 5.2 Settings bar on the website (one line at the top; visitors change these values in the browser)
# The default of every setting is the value used in iteration 2 above, so the website opens with the evaluated method.
# Set the viruses a visitor can tick, alone or combined: [AMELAG column typ, short name on the page,
# GrippeWeb illness shown when only this virus is ticked] (RKI AMELAG, RKI GrippeWeb).
# ILI = flu-like illness (fever with cough or sore throat), the usual symptom measure of flu activity;
# ARE = any acute respiratory illness, used whenever no closer symptom measure exists.
WEBSITE_VIRUSES = [
    ["Influenza A+B", "Flu", "ILI"],
    ["RSV A+B", "RSV", "ARE"],
    ["SARS-CoV-2", "COVID-19", "ARE"],
]
# Set the GrippeWeb illness shown when several viruses are ticked (RKI GrippeWeb).
WEBSITE_ILLNESS_COMBINED = "ARE"
# Set the first year of the chart of people ill (modelling choice: from the start of the COVID-19 pandemic).
WEBSITE_ILLNESS_FIRST_YEAR = 2020
# Set the choices for the false-alarm budget in weeks (default ARL0_TARGET_WEEKS).
WEBSITE_ARL0_CHOICES = [13, 26, 52, 104, 156]
# Set the choices for the rise the CUSUM is tuned for (default CUSUM_OUTBREAK_FACTOR).
WEBSITE_OUTBREAK_FACTOR_CHOICES = [1.25, 1.5, 2.0, 3.0, 4.0]
# Set the choices for the first summer baseline week (default BASELINE_FIRST_WEEK).
WEBSITE_BASELINE_FIRST_WEEK_CHOICES = list(range(18, 31))
# Set the choices for the last summer baseline week (default BASELINE_LAST_WEEK).
WEBSITE_BASELINE_LAST_WEEK_CHOICES = list(range(30, 39))
# Set the default number of recent weeks whose trend enters the prediction to 31 December (modelling choice: one month).
WEBSITE_TREND_WEEKS_USED = 4
# Set the choices for the weeks of the trend.
WEBSITE_TREND_WEEKS_USED_CHOICES = [2, 3, 4, 5, 6, 8]
# Set the fewest summer weeks with data a season needs to be shown (modelling choice: RSV data start in autumn 2024).
WEBSITE_MIN_BASELINE_WEEKS = 6

# 5.3 Page layout
# Set the title in the top left corner of the page.
WEBSITE_TITLE = "Outbreak detector Germany"
# List the sections below the status line, in the order they appear.
# Each entry: [file in website/sections/ without .html, heading on the page, "shown" = always visible, "dropdown" = folded until clicked].
# Delete an entry to remove its section; move an entry to change the order.
WEBSITE_SECTIONS = [
    ["chart", "Virus in wastewater, January to December", "shown"],
    ["illness", "People ill with a respiratory infection, 2020 to today", "shown"],
    ["track_record", "Track record", "shown"],
    ["sources", "Data sources (official, free to download)", "dropdown"],
    ["method", "How the alarm and the prediction work", "dropdown"],
]

# 5.4 People named in the imprint
# Set the student who built the project.
WEBSITE_STUDENT = "Jonas Schmidt"
# Set the supervisor.
WEBSITE_SUPERVISOR = "Yingze Hou"
# Set the professor who heads the Business Analytics professorship.
WEBSITE_PROFESSOR = "Prof. Jingui Xie"
