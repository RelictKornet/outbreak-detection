# =============================================================================
# Website: building the outbreak detector
# -----------------------------------------------------------------------------
# What this script does:
#   Writes the website to website/public/. All numbers come from site_data.py, which
#   runs the functions of iteration 2; monitor.js only displays them. A change in
#   iteration 2 reaches the website when this script runs again.
#
# Agenda:
#   1. Settings
#   2. Writing the settings sentence
#   3. Writing the page
#   4. Running the build
#
# How to run:
#   Click the run button in VS Code, or type: python3 website/build_site.py
#   Then open website/public/index.html in a browser.
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings
# -----------------------------------------------------------------------------

# Import json to write the data into the page.
import json
# Import shutil to copy the logo.
import shutil
# Import sys to tell Python where the code files are.
import sys
# Import Path to find the files of the website.
from pathlib import Path

# Find the folder of this file.
WEBSITE_FOLDER = Path(__file__).resolve().parent
# Add the Code folder to the places Python looks for code files.
sys.path.append(str(WEBSITE_FOLDER.parent))

# Import the choices of the settings and the function that computes all results.
from website.site_data import ARL0_CHOICES, SEVERITIES, SIGNALS, VIRUSES, website_data

# Set the folder of the finished website.
PUBLIC_FOLDER = WEBSITE_FOLDER / "public"
# Set the title in the top left corner of the page.
TITLE = "Outbreak Detector Germany"
# List the sections in the order of the page: [file in website/sections/ without .html, heading].
SECTIONS = [
    # Show the chart first.
    ["chart", "Wastewater, reported cases and alarm"],
    # Compare the methods below it.
    ["comparison", "Wastewater or reported cases: which alarm comes first?"],
    # List the coming weeks.
    ["prediction", "Prediction (range of likely values)"],
    # Name the data sources last.
    ["sources", "Data sources (official, free to download)"],
]
# Set the student named in the imprint.
STUDENT = "Jonas Schmidt"
# Set the supervisor named in the imprint.
SUPERVISOR = "Yingze Hou"
# Set the professor named in the imprint.
PROFESSOR = "Prof. Jingui Xie"


# -----------------------------------------------------------------------------
# 2. Writing the settings sentence
# -----------------------------------------------------------------------------

# Define a function that writes one drop-down list.
def choice_list(name, values, labels, default):
    """Take the setting name, its values, the text shown for each value and the default value; return the HTML of the list."""
    # Start the list.
    html = f'<select name="{name}">'
    # Go through the values and their texts.
    for value, label in zip(values, labels):
        # Leave most choices unmarked.
        mark = ""
        # Check whether this is the default.
        if value == default:
            # Select it when the page opens.
            mark = " selected"
        # Add the choice.
        html = html + f'<option value="{value}"{mark}>{label}</option>'
    # Close the list and return it.
    return html + "</select>"


# Define a function that writes one date field.
def date_field(name, default, label):
    """Take the setting name, its default day and a description for screen readers; return the HTML of the field."""
    # Return the field; monitor.js sets the first and the last day.
    return f'<input type="date" name="{name}" value="{default}" aria-label="{label}" required>'


# Define a function that describes a false-alarm budget in words.
def budget_text(arl0_weeks):
    """Take a budget in weeks; return a text such as "1 year" or "6 months"."""
    # Check whether the budget is shorter than a year.
    if arl0_weeks < 52:
        # Write it in months.
        return f"{round(arl0_weeks / 52 * 12)} months"
    # Check whether it is exactly one year.
    if arl0_weeks == 52:
        # Use the singular.
        return "1 year"
    # Write it in years.
    return f"{arl0_weeks / 52:g} years"


# Define a function that writes the settings as one sentence.
def settings_sentence(data):
    """Take the data of the page; return the HTML of the settings sentence."""
    # Read the settings the page opens with.
    defaults = data["defaults"]
    # Start an empty list for the names of the viruses.
    virus_names = []
    # Start an empty list for their short names.
    virus_labels = []
    # Go through the viruses.
    for row in VIRUSES:
        # Store the name in the data.
        virus_names.append(row[0])
        # Store the name on the page.
        virus_labels.append(row[1])
    # Start an empty list for the severities as text.
    severity_values = []
    # Start an empty list for the severities with a multiplication sign.
    severity_labels = []
    # Go through the severities.
    for severity in SEVERITIES:
        # Write the number without ".0".
        severity_values.append(f"{severity:g}")
        # Add the sign.
        severity_labels.append(f"{severity:g}×")
    # Start an empty list for the budgets as text.
    budget_values = []
    # Start an empty list for the budgets in words.
    budget_labels = []
    # Go through the budgets.
    for arl0_weeks in ARL0_CHOICES:
        # Write the number of weeks.
        budget_values.append(str(arl0_weeks))
        # Write it in words.
        budget_labels.append(budget_text(arl0_weeks))
    # Start the form.
    html = '<form class="settings" id="settings">\n'
    # Add the virus.
    html = html + f'Show me {choice_list("virus", virus_names, virus_labels, defaults["virus"])}\n'
    # Add the first day.
    html = html + f'from {date_field("from", defaults["from"], "First day")}\n'
    # Add the last day; days after the newest data show the prediction.
    html = html + f'to {date_field("to", defaults["to"], "Last day")},\n'
    # Add the outbreak severity.
    html = html + f'where an outbreak is a rise to {choice_list("severity", severity_values, severity_labels, defaults["severity"])} the normal level.\n'
    # Add the signal of the alarm in lower case.
    html = html + f'Raise the alarm from the {choice_list("signal", SIGNALS, [SIGNALS[0].lower(), SIGNALS[1].lower()], defaults["signal"])}\n'
    # Add the detector.
    html = html + f'with the {choice_list("method", data["methods"], data["methods"], defaults["method"])} method\n'
    # Add the false-alarm budget.
    html = html + f'with at most one false alarm in {choice_list("arl0_weeks", budget_values, budget_labels, defaults["arl0_weeks"])}.\n'
    # Add the button that restores the defaults.
    html = html + '<button type="reset" title="Back to the settings evaluated in the project">reset</button>\n'
    # Close the form and return it.
    return html + "</form>"


# -----------------------------------------------------------------------------
# 3. Writing the page
# -----------------------------------------------------------------------------

# Define a function that builds all sections.
def build_sections():
    """Return the HTML of all sections in the order of SECTIONS."""
    # Start with an empty text.
    html = ""
    # Go through the sections.
    for file_name, heading in SECTIONS:
        # Read the content of the section.
        body = (WEBSITE_FOLDER / "sections" / f"{file_name}.html").read_text(encoding="utf-8")
        # Add the section with its heading and its name, so monitor.js can hide it.
        html = html + f'<section class="section" id="{file_name}-section">\n<h2>{heading}</h2>\n{body}</section>\n'
    # Return all sections.
    return html


# Define a function that writes the website.
def write_website():
    """Write index.html, with the data, the style and the script inside, and copy the logo."""
    # Compute everything the page shows.
    data = website_data()
    # Collect the texts that replace the placeholders of the template.
    texts = {}
    # Add the style, written into the page so it always matches the page.
    texts["STYLE"] = (WEBSITE_FOLDER / "style.css").read_text(encoding="utf-8")
    # Add the script for the same reason.
    texts["SCRIPT"] = (WEBSITE_FOLDER / "monitor.js").read_text(encoding="utf-8")
    # Add the title.
    texts["TITLE"] = TITLE
    # Add the settings sentence.
    texts["SETTINGS"] = settings_sentence(data)
    # Add the sections.
    texts["SECTIONS"] = build_sections()
    # Add the student.
    texts["STUDENT"] = STUDENT
    # Add the supervisor.
    texts["SUPERVISOR"] = SUPERVISOR
    # Add the professor.
    texts["PROFESSOR"] = PROFESSOR
    # Add the data as compact text.
    texts["DATA_JSON"] = json.dumps(data, separators=(",", ":"))
    # Read the template.
    page = (WEBSITE_FOLDER / "template.html").read_text(encoding="utf-8")
    # Go through the texts.
    for name in texts:
        # Replace the placeholder with its text.
        page = page.replace("{{" + name + "}}", texts[name])
    # Create the output folder if it does not exist yet.
    PUBLIC_FOLDER.mkdir(exist_ok=True)
    # Write the finished page.
    (PUBLIC_FOLDER / "index.html").write_text(page, encoding="utf-8")
    # Copy the logo unchanged.
    shutil.copyfile(WEBSITE_FOLDER / "tum-logo.svg", PUBLIC_FOLDER / "tum-logo.svg")


# -----------------------------------------------------------------------------
# 4. Running the build
# -----------------------------------------------------------------------------

# Run the build only when this file is started directly.
if __name__ == "__main__":
    # Write the website.
    write_website()
    # Print where the website is.
    print(f"Website written to {PUBLIC_FOLDER / 'index.html'}")
