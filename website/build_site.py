# =============================================================================
# Website: building the outbreak detector
# -----------------------------------------------------------------------------
# What this script does:
#   Writes the website to website/public/: the page with its settings
#   sentence, and inside it the weekly wastewater data of every virus and the settings
#   of shared/config.py. In the browser, website/monitor.js runs the method
#   of iteration 2 (shared/season_monitor.py) on these data with the settings the
#   visitor chooses; it opens with the defaults from shared/config.py.
#
# Agenda:
#   1. Settings and shared code
#   2. Collecting the data for the page
#   3. Writing the settings sentence
#   4. Writing the page
#   5. Running the build
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 website/build_site.py
#   Then open website/public/index.html in a browser.
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import json to write the data into the page.
import json
# Import shutil to copy the files that need no changes.
import shutil
# Import sys to tell Python where the shared code files are.
import sys
# Import Path to find the Code folder and to create folders.
from pathlib import Path
# Import combinations to go through every selection of viruses.
from itertools import combinations

# Add the Code folder (one level above website/) to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import the settings file with every fixed number.
from shared import config
# Import the estimate of reported cases from wastewater.
from shared.case_estimate import estimate_cases_per_100k, fit_cases_from_wastewater, join_wastewater_and_cases
# Import the detectors of iteration 2, which are the methods a visitor can choose.
from shared.detectors import SEASON_DETECTORS
# Import the functions that load the wastewater curve and the reported cases.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly
# Import the functions that add up cases and compute the normal number of cases.
from shared.season_monitor import combine_cases, normal_case_level

# List the files copied unchanged into the website folder (style.css and monitor.js are written into the page itself).
FILES_TO_COPY = ["tum-logo.svg"]


# -----------------------------------------------------------------------------
# 2. Collecting the data for the page
# -----------------------------------------------------------------------------

# Define a function that turns the weekly wastewater table of one virus into plain lists.
def weekly_rows(virus):
    """Take an AMELAG virus type; return a list of [week label, week end, published, value], oldest week first."""
    # Load the national weekly curve of this virus.
    table = load_wastewater_weekly(virus)
    # Start an empty list for the rows.
    rows = []
    # Go through the weeks.
    for index in range(len(table)):
        # Take one week.
        row = table.iloc[index]
        # Keep its label, its end day, its publication day and its measured value.
        rows.append([row["week_label"], str(row["week_end"]), str(row["published"]), float(row["value"])])
    # Return the rows.
    return rows


# Define a function that turns the reported cases of one virus into plain lists.
def case_rows(virus, first_label):
    """Take a wastewater virus type and the first week label; return a list of [week label, Sunday of the week, reported cases per 100,000 people, reported cases], oldest week first."""
    # Load the reported cases per 100,000 people of this virus.
    table = load_cases_weekly(config.CASE_FILE_OF_VIRUS[virus], "Inzidenz")
    # Add the number of reported cases, which the detectors use as in iteration 2; both tables come from the same file and have the same weeks.
    table["count"] = load_cases_weekly(config.CASE_FILE_OF_VIRUS[virus])["value"]
    # Keep the weeks from the first week on.
    table = table[table["week_label"] >= first_label]
    # Start an empty list for the rows.
    rows = []
    # Go through the weeks.
    for index in range(len(table)):
        # Take one week.
        row = table.iloc[index]
        # Keep its label, its Sunday, its value per 100,000 people and its number of cases.
        rows.append([row["week_label"], str(row["week_end"]), float(row["value"]), int(row["count"])])
    # Return the rows.
    return rows


# Define a function that computes the normal number of cases per week, for every selection of viruses a visitor can tick.
def normal_case_levels():
    """Return a dict from the ticked viruses (joined with commas) to their normal number of cases per week."""
    # List the names of the viruses in the order of the page.
    names = [row[0] for row in config.WEBSITE_VIRUSES]
    # Start an empty dict for the levels.
    levels = {}
    # Go through the possible numbers of ticked viruses.
    for n_ticked in range(1, len(names) + 1):
        # Go through every selection of this size.
        for selection in combinations(names, n_ticked):
            # Add up the reported cases of the selection.
            case_table = combine_cases([load_cases_weekly(config.CASE_FILE_OF_VIRUS[name]) for name in selection])
            # Store the normal number of cases of this selection.
            levels[",".join(selection)] = normal_case_level(case_table)
    # Return the levels.
    return levels


# Define a function that collects the data and settings the browser needs.
def website_data():
    """Return a dict with the defaults, the fixed values of the method, and the weekly data and estimated reported cases of every virus."""
    # Start with the default of every setting; the ones of the method are taken from iteration 2.
    defaults = {"virus": config.CASE_STUDY_VIRUS, "signal": config.WEBSITE_SIGNALS[0], "method": config.WEBSITE_DEFAULT_METHOD, "arl0_weeks": config.ARL0_TARGET_WEEKS, "false_alarm_number": config.ARL0_TARGET_WEEKS // config.WEEKS_PER_YEAR, "false_alarm_unit": "year", "severity": config.OUTBREAK_SEVERITY, "baseline_first_week": config.BASELINE_FIRST_WEEK, "baseline_last_week": config.BASELINE_LAST_WEEK, "trend_weeks_used": config.WEBSITE_TREND_WEEKS_USED}
    # Store the fixed values of the method that the visitor does not change.
    fixed = {"first_outbreak_season": config.OUTBREAK_FIRST_SEASON, "signals": config.WEBSITE_SIGNALS, "min_baseline_weeks": config.WEBSITE_MIN_BASELINE_WEEKS, "random_seed": config.RANDOM_SEED, "n_calibration_series": config.N_CALIBRATION_SERIES, "calibration_series_weeks": config.CALIBRATION_SERIES_WEEKS, "n_bisection_steps": config.N_BISECTION_STEPS, "max_cusum_threshold": config.MAX_CUSUM_THRESHOLD, "weeks_per_year": config.WEEKS_PER_YEAR, "max_false_alarm_years": config.WEBSITE_MAX_FALSE_ALARM_YEARS}
    # Start an empty dict for the viruses.
    viruses = {}
    # Go through the viruses a visitor can choose.
    for virus, short_name in config.WEBSITE_VIRUSES:
        # Fit reported cases to wastewater for this virus.
        fit = fit_cases_from_wastewater(join_wastewater_and_cases(virus))
        # Collect the weekly data.
        weeks = weekly_rows(virus)
        # Estimate the reported cases per 100,000 people of the newest wastewater week.
        cases_per_100k = round(float(estimate_cases_per_100k(fit, weeks[-1][3])), 4)
        # Store the reported cases from the first calendar year of this virus's wastewater data on.
        cases = case_rows(virus, weeks[0][1][:4] + "-W01")
        # Find the day on which the newest reported cases were published.
        cases_published = str(load_cases_weekly(config.CASE_FILE_OF_VIRUS[virus])["published"].iloc[-1])
        # Store the short name, the weekly data, the estimate, the reported cases, their publication day and the fitted line, with which monitor.js predicts them.
        viruses[virus] = {"short_name": short_name, "weeks": weeks, "cases_per_100k": cases_per_100k, "cases": cases, "cases_published": cases_published, "case_fit": {"intercept": fit["intercept"], "slope": fit["slope"]}}
    # Find the calendar year of the newest influenza week, which the page shows first.
    defaults["year"] = int(viruses[config.CASE_STUDY_VIRUS]["weeks"][-1][1][:4])
    # Return everything in one dict.
    return {"defaults": defaults, "fixed": fixed, "viruses": viruses, "normal_case_levels": normal_case_levels()}


# -----------------------------------------------------------------------------
# 3. Writing the settings sentence
# -----------------------------------------------------------------------------

# Define a function that writes one drop-down list of choices with the default selected.
def choice_list(name, choices, default, labels):
    """Take the setting name, its choices (numbers or texts), its default and the text shown for each choice; return the HTML of a <select>."""
    # Make sure the default is one of the choices, so the page opens with the evaluated method.
    if default not in choices:
        # Stop with a clear message.
        raise ValueError(f"Default {default} of {name} is not among its choices {choices}")
    # Start an empty list for the options.
    options = []
    # Go through the choices.
    for index in range(len(choices)):
        # Write the choice as text, a whole number without ".0" as the browser does.
        value = str(choices[index]).removesuffix(".0")
        # Mark the default as selected.
        if choices[index] == default:
            # Add the selected option.
            options.append(f'<option value="{value}" selected>{labels[index]}</option>')
        # Leave every other choice unmarked.
        else:
            # Add the option.
            options.append(f'<option value="{value}">{labels[index]}</option>')
    # Return the drop-down list.
    return f'<select name="{name}">' + "".join(options) + "</select>"


# Define a function that writes one field for typing a number.
def number_field(name, limits, step, default):
    """Take the setting name, its [smallest, largest] value, the step of the arrows and the default; return the HTML of an <input>."""
    # Return the field; monitor.js corrects typed values outside the limits.
    return f'<input type="number" name="{name}" min="{limits[0]}" max="{limits[1]}" step="{step}" value="{default:g}">'


# Define a function that writes the settings as one sentence with drop-down lists and number fields inside.
def settings_sentence(data):
    """Take the data of the page; return the HTML of the settings sentence, built from the choices and defaults in shared/config.py."""
    # Start the tick boxes of the viruses.
    virus_boxes = []
    # Go through the viruses.
    for virus, short_name in config.WEBSITE_VIRUSES:
        # Tick the default virus.
        if virus == config.CASE_STUDY_VIRUS:
            # Add the ticked box.
            virus_boxes.append(f'<label><input type="checkbox" name="virus" value="{virus}" checked>{short_name}</label>')
        # Leave every other virus unticked.
        else:
            # Add the box.
            virus_boxes.append(f'<label><input type="checkbox" name="virus" value="{virus}">{short_name}</label>')
    # Find the short name of the default virus, shown before monitor.js names the ticked ones.
    default_name = dict(config.WEBSITE_VIRUSES)[config.CASE_STUDY_VIRUS]
    # Start with the year the page shows first.
    newest_year = data["defaults"]["year"]
    # Start the search for the first year with that year.
    first_year = newest_year
    # Go through the viruses.
    for virus in data["viruses"]:
        # Keep the earliest year with wastewater data of any virus.
        first_year = min(first_year, int(data["viruses"][virus]["weeks"][0][1][:4]))
    # List the years, newest first; monitor.js switches off the years without data for the ticked viruses.
    years = list(range(newest_year, first_year - 1, -1))
    # List the names of the methods.
    methods = list(SEASON_DETECTORS)
    # Start an empty list for the parts of the sentence.
    parts = []
    # Add the viruses as a drop-down of tick boxes; the summary shows the ticked ones.
    parts.append(f'Show me <details class="picker" id="virus-picker"><summary title="Viruses measured in wastewater; tick several to combine them" id="virus-summary">{default_name}</summary><div class="picker-menu">' + "".join(virus_boxes) + "</div></details>")
    # Write the weeks of the trend used by the prediction; monitor.js hides this part for earlier years, which have no prediction.
    trend_setting = f'<span id="trend-setting"> (with a prediction from the last {number_field("trend_weeks_used", config.WEBSITE_TREND_WEEKS_LIMITS, 1, config.WEBSITE_TREND_WEEKS_USED)} weeks)</span>'
    # Add the calendar year and the trend.
    parts.append(f'in {choice_list("year", years, newest_year, years)}{trend_setting},')
    # Add the outbreak severity, the one number that both the actual outbreak and the alarm of every method depend on.
    parts.append(f'where an outbreak is a rise to {number_field("severity", config.WEBSITE_SEVERITY_LIMITS, 0.1, config.OUTBREAK_SEVERITY)}× the normal level.')
    # Start an empty list for the signal names in lower case, as they appear in the sentence.
    signal_labels = []
    # Go through the signals.
    for signal in config.WEBSITE_SIGNALS:
        # Add the name in lower case.
        signal_labels.append(signal.lower())
    # Add the signal the alarm uses.
    parts.append(f'Raise the alarm from the {choice_list("signal", config.WEBSITE_SIGNALS, config.WEBSITE_SIGNALS[0], signal_labels)}')
    # Add the method that raises the alarm.
    parts.append(f'with the {choice_list("method", methods, config.WEBSITE_DEFAULT_METHOD, methods)} method')
    # Add the false-alarm budget as a number and a unit.
    parts.append(f'with at most one false alarm in {number_field("false_alarm_number", [1, config.WEBSITE_MAX_FALSE_ALARM_YEARS], 1, data["defaults"]["false_alarm_number"])}{choice_list("false_alarm_unit", ["year", "month"], "year", ["year", "month"])}.')
    # Add the button that restores the defaults.
    parts.append('<button type="reset" title="Back to the settings of the evaluated method">reset</button>')
    # Join the parts into one form.
    return '<form class="settings" id="settings">\n' + "\n".join(parts) + "\n</form>"


# -----------------------------------------------------------------------------
# 4. Writing the page
# -----------------------------------------------------------------------------

# Define a function that replaces every {{NAME}} in a text with its value.
def fill_placeholders(text, values):
    """Take a text with {{NAME}} placeholders and the dict of values; return the filled text."""
    # Go through every value.
    for name, value in values.items():
        # Replace its placeholder.
        text = text.replace("{{" + name + "}}", value)
    # Return the filled text.
    return text


# Define a function that builds the sections listed in the settings file.
def build_sections():
    """Return the HTML of all sections in the order of config.WEBSITE_SECTIONS."""
    # Start an empty list for the sections.
    sections = []
    # Go through the sections in the order of the settings file.
    for file_name, heading in config.WEBSITE_SECTIONS:
        # Read the section's HTML.
        body = Path("website/sections", file_name + ".html").read_text(encoding="utf-8")
        # Wrap the section in a block with its heading.
        sections.append(f'<section class="section">\n<h2>{heading}</h2>\n{body}</section>')
    # Join the sections into one block of HTML.
    return "\n".join(sections)


# Define a function that writes the page and the unchanged files.
def write_website():
    """Write index.html (with the data inside) and the copied files into the website folder."""
    # Create the output folder if it does not exist yet.
    Path(config.WEBSITE_FOLDER).mkdir(parents=True, exist_ok=True)
    # Collect the data and settings.
    data = website_data()
    # Write the data as compact JSON; "<\/" keeps the text "</" from ending the script block early.
    data_json = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    # Collect the texts that go into the page.
    values = {"DATA_JSON": data_json, "TITLE": config.WEBSITE_TITLE, "SETTINGS": settings_sentence(data), "SECTIONS": build_sections(), "STUDENT": config.WEBSITE_STUDENT, "SUPERVISOR": config.WEBSITE_SUPERVISOR, "PROFESSOR": config.WEBSITE_PROFESSOR}
    # Add the style, written into the page so it always matches the page.
    values["STYLE"] = Path("website/style.css").read_text(encoding="utf-8")
    # Add the script, written into the page for the same reason.
    values["SCRIPT"] = Path("website/monitor.js").read_text(encoding="utf-8")
    # Read the page template and fill in every value.
    page = fill_placeholders(Path("website/template.html").read_text(encoding="utf-8"), values)
    # Write the finished page.
    Path(config.WEBSITE_FOLDER, "index.html").write_text(page, encoding="utf-8")
    # Go through the files that need no changes.
    for file_name in FILES_TO_COPY:
        # Copy the file unchanged.
        shutil.copyfile(Path("website", file_name), Path(config.WEBSITE_FOLDER, file_name))


# -----------------------------------------------------------------------------
# 5. Running the build
# -----------------------------------------------------------------------------

# Run the build only when this file is started directly.
if __name__ == "__main__":
    # Write the website.
    write_website()
    # Print where the website is.
    print(f"Website written to {config.WEBSITE_FOLDER}/index.html")
