# =============================================================================
# Website: computing everything the page shows
# -----------------------------------------------------------------------------
# What this file does:
#   Reads the settings and functions of iteration 2 and runs them on the newest
#   data for every choice a visitor can make. The page only displays these results,
#   so a change in iteration 2 changes the website with the next build. Added here,
#   for the website only: starting again after an alarm, the last week of an
#   outbreak, false alarms and the situation now.
#
# Agenda:
#   1. Settings
#   2. Finding alarms and outbreaks
#   3. Comparing alarms with outbreaks
#   4. Results of one signal
#   5. Collecting the data of one virus
#   6. Collecting the data of the page
#
# How to use:
#   data = website_data()
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings
# -----------------------------------------------------------------------------

# Import sys to tell Python where the code of iteration 2 is.
import sys
# Import date and timedelta to compute with days.
from datetime import date, timedelta
# Import Path to find the Code folder.
from pathlib import Path

# Import numpy for logarithms and the straight line.
import numpy as np

# Add the Code folder to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import iteration 2, the one place with the settings and the method.
from website.load_notebook import iteration_2

# Set the name of each virus of iteration 2 on the page.
SHORT_NAMES = {"Influenza A+B": "flu", "RSV A+B": "RSV", "SARS-CoV-2": "COVID-19"}
# Offer every outbreak size that iteration 2 tests as severity, and its own severity.
SEVERITIES = sorted({*iteration_2.TEST_OUTBREAK_FACTORS, iteration_2.OUTBREAK_FACTOR})
# Set the false-alarm budgets a visitor can choose, in weeks: half a year, two years and the value of iteration 2.
ARL0_CHOICES = sorted({26, 104, iteration_2.ARL0_TARGET_WEEKS})
# List the two signals of iteration 2; the page opens with the first one.
SIGNALS = ["Wastewater", "Reported cases"]
# Set the virus the page opens with.
DEFAULT_VIRUS = "Influenza A+B"
# Set the detector the page opens with (modelling choice).
DEFAULT_METHOD = "CUSUM"
# Use the number of quiet weeks that end an alarm or an outbreak in iteration 2.
QUIET_WEEKS = iteration_2.QUIET_WEEKS
# Set how many weeks are predicted: half a year, the longest prediction iteration 2 prints.
PREDICTION_WEEKS = max(iteration_2.PRINTED_WEEKS_AHEAD)
# Set how many days after its last day a wastewater week is published (RKI: the next Wednesday).
WASTEWATER_PUBLICATION_DAYS = 7
# Set how many days after the Wednesday of a week its cases are published (RKI: Thursday of the next week).
CASES_PUBLICATION_DAYS = 8


# -----------------------------------------------------------------------------
# 2. Finding alarms and outbreaks
# -----------------------------------------------------------------------------

# Define a function that finds the Wednesday of a calendar week, the day at which the chart draws a week.
def wednesday(week_label):
    """Take a week label such as "2024-W51"; return the Wednesday of this week."""
    # Read the year and the week number from the label; day 3 is the Wednesday.
    return date.fromisocalendar(int(week_label[:4]), int(week_label[6:]), 3)


# Define a function that finds the border between a normal week and an outbreak week.
def outbreak_border():
    """Return the lowest threshold iteration 2 tries for the fixed threshold, which is half of the outbreak size on the log10 scale."""
    # Look it up in iteration 2.
    return iteration_2.make_candidates()["Fixed threshold"][0]


# Define a function that finds the last week of an alarm or an outbreak.
def end_of_period(is_high, start):
    """Take a list that says for every week whether it is high, and the first week; return the last high week before QUIET_WEEKS quiet weeks."""
    # Start with the first week.
    last = start
    # Go through the following weeks.
    for week in range(start + 1, len(is_high)):
        # Check whether this week is still high.
        if is_high[week]:
            # Move the end to this week.
            last = week
        # Check whether enough quiet weeks have passed.
        if week - last >= QUIET_WEEKS:
            # Stop looking.
            break
    # Return the last high week.
    return last


# Define a function that finds all alarms of a detector, which starts again after every alarm.
def find_alarms(rises, detector, threshold):
    """Take weekly rises, a detector of iteration 2 and its threshold; return a list of [first week, last week]."""
    # Find the border between a normal week and an outbreak week.
    border = outbreak_border()
    # Start an empty list for the weeks above it.
    is_high = []
    # Go through the weeks.
    for rise in rises:
        # Compare the rise with the border.
        is_high.append(rise >= border)
    # Start an empty list for the alarms.
    alarms = []
    # Start the detector in the first week.
    start = 0
    # Go on until the end of the data.
    while start < len(rises):
        # Find the first alarm since the start.
        alarm_week = detector(rises[start:], threshold)
        # Check whether there was none.
        if alarm_week is None:
            # Stop looking.
            break
        # Count the alarm week from the beginning of the data.
        first = start + alarm_week
        # Find the week in which the alarm ends.
        last = end_of_period(is_high, first)
        # Store the alarm.
        alarms.append([first, last])
        # Start the detector again after the quiet weeks.
        start = last + QUIET_WEEKS + 1
    # Return all alarms.
    return alarms


# Define a function that finds the actual outbreaks in the reported cases.
def find_outbreaks(cases, baseline_mean):
    """Take the weekly cases; return the number of cases that counts as an outbreak and a list of [first week, last week]."""
    # Compute the number of cases that counts as an outbreak with the function of iteration 2.
    limit = iteration_2.OUTBREAK_FACTOR * 10 ** baseline_mean
    # Mark the weeks that reach this limit.
    is_high = []
    # Go through the weeks.
    for count in cases:
        # Compare the cases with the limit.
        is_high.append(count >= limit)
    # Start an empty list for the outbreaks.
    outbreaks = []
    # Start with the first week.
    week = 0
    # Go through the weeks.
    while week < len(cases):
        # Check whether an outbreak starts in this week.
        if is_high[week]:
            # Find its last week.
            last = end_of_period(is_high, week)
            # Store the outbreak.
            outbreaks.append([week, last])
            # Go on after the outbreak.
            week = last
        # Go to the next week.
        week = week + 1
    # Return the limit and all outbreaks.
    return limit, outbreaks


# -----------------------------------------------------------------------------
# 3. Comparing alarms with outbreaks
# -----------------------------------------------------------------------------

# Define a function that turns week numbers into week labels.
def add_labels(periods, week_labels):
    """Take a list of [first week, last week] and the week labels; return a list of [first label, last label]."""
    # Start an empty list.
    result = []
    # Go through the periods.
    for first, last in periods:
        # Look up both labels.
        result.append([week_labels[first], week_labels[last]])
    # Return the list.
    return result


# Define a function that finds the first period that shares a week with another one.
def find_overlap(period, others):
    """Take a period [first label, last label] and a list of periods; return the first one that shares a week with it, or None."""
    # Go through the other periods.
    for other in others:
        # Check whether each one starts before the other one ends.
        if other[0] <= period[1] and other[1] >= period[0]:
            # Return the matching period.
            return other
    # Return None when nothing overlaps.
    return None


# Define a function that measures how many weeks after each outbreak start the alarm came.
def measure_delays(alarms, outbreaks):
    """Take the alarms and outbreaks with week labels; return a list of [day of the outbreak start, week label, delay in weeks or None]."""
    # Start an empty list for the delays.
    delays = []
    # Remember the last alarm that was used, because one alarm can find only one outbreak.
    used_alarm = None
    # Go through the outbreaks.
    for outbreak in outbreaks:
        # Find the alarm that belongs to it.
        alarm = find_overlap(outbreak, alarms)
        # Start without a delay, which means the outbreak was missed.
        delay = None
        # Check whether there is a new alarm.
        if alarm is not None and alarm != used_alarm:
            # Count the weeks from the outbreak start to the alarm (negative = alarm came first).
            delay = (wednesday(alarm[0]) - wednesday(outbreak[0])).days // 7
            # Remember this alarm.
            used_alarm = alarm
        # Store the delay.
        delays.append([str(wednesday(outbreak[0])), outbreak[0], delay])
    # Return all delays.
    return delays


# Define a function that lists the false alarms.
def find_false_alarms(alarms, outbreaks, is_open):
    """Take the alarms and outbreaks with week labels and whether the last alarm is still going on; return the days of the alarms without an outbreak."""
    # Start an empty list.
    false_alarms = []
    # Go through the alarms.
    for alarm in alarms:
        # Check whether an outbreak belongs to it.
        if find_overlap(alarm, outbreaks) is None:
            # Keep its day.
            false_alarms.append(str(wednesday(alarm[0])))
    # An alarm that is still going on and has no outbreak yet cannot be called false.
    if is_open and find_overlap(alarms[-1], outbreaks) is None:
        # Take it out again.
        false_alarms.pop()
    # Return the days.
    return false_alarms


# Define a function that describes the situation now.
def current_status(alarms, outbreaks, is_open, newest_case_week):
    """Take the alarms and outbreaks with week labels, whether the last alarm is going on and the newest week with cases; return "current", "upcoming" or "normal"."""
    # Check whether the newest cases belong to an outbreak.
    if len(outbreaks) > 0 and outbreaks[-1][1] == newest_case_week:
        # The outbreak is there.
        return "current"
    # Check whether an alarm is going on that no outbreak has followed yet.
    if is_open and (len(outbreaks) == 0 or outbreaks[-1][1] < alarms[-1][0]):
        # The outbreak is expected.
        return "upcoming"
    # Otherwise the situation is normal.
    return "normal"


# -----------------------------------------------------------------------------
# 4. Results of one signal
# -----------------------------------------------------------------------------

# Define a function that turns expected cases back into the measured wastewater, which the chart shows.
def measured_log(log_value, line_back):
    """Take a log10 value the detector works with and the line back as [slope, shift]; return the log10 value of the measured signal."""
    # Put the value on the line.
    return line_back[0] * log_value + line_back[1]


# Define a function that finds how many cases per 100,000 people one case is.
def unit_of_cases(cases, baseline_first_week):
    """Take the weekly table of the cases and the first baseline week; return the cases per 100,000 people of one case."""
    # Keep the weeks from the baseline on, because RKI used other population numbers in earlier years.
    recent = cases[cases["week_label"] >= baseline_first_week]
    # Find the week with most cases, where rounding matters least.
    largest = recent.loc[recent["value"].idxmax()]
    # Divide both numbers of this week.
    return largest["per_100k"] / largest["value"]


# Define a function that turns a log10 value back into the unit of the chart.
def chart_value(log_value, per_100k_per_case):
    """Take a log10 value and the cases per 100,000 people of one case (None for wastewater); return the value the chart shows."""
    # Check whether the signal is the wastewater.
    if per_100k_per_case is None:
        # Go back from log10.
        return round(float(10 ** log_value), 1)
    # Go back from log10 of the cases plus one, then change the unit.
    return round(float((10 ** log_value - 1) * per_100k_per_case), 4)


# Define a function that lists the alarm threshold as log10 values.
def threshold_line(method, threshold, baseline_mean, log_values):
    """Take a detector name, its threshold, the normal level and the log10 values; return one threshold for all weeks, or one per week for the jump rule."""
    # Check whether the detector compares with the week before.
    if method == "Jump rule":
        # Start an empty list.
        line = []
        # Go through the weeks except the last one.
        for log_value in log_values[:-1]:
            # The next week raises an alarm when it is higher than this one by more than the threshold.
            line.append(log_value + threshold)
        # Return one threshold for every week except the first.
        return line
    # Check whether the detector is the CUSUM.
    if method == "CUSUM":
        # One week raises an alarm at once when it lies above the border by more than the threshold.
        return [baseline_mean + outbreak_border() + threshold]
    # The fixed threshold lies above the normal level.
    return [baseline_mean + threshold]


# Define a function that calibrates all detectors in the same way as step 9 of iteration 2.
def calibrate_detectors(noise_sd):
    """Take the noise of a signal; return a dict with the threshold of every detector."""
    # Start the random numbers of iteration 2 again, so the thresholds are the same as there.
    iteration_2.rng = np.random.default_rng(42)
    # Start an empty list for the outbreak-free series.
    normal_series_list = []
    # Repeat for the chosen number of calibration series.
    for run in range(iteration_2.N_CALIBRATION_SERIES):
        # Add one new outbreak-free series.
        normal_series_list.append(iteration_2.make_normal_series(iteration_2.CALIBRATION_SERIES_WEEKS, noise_sd))
    # List the thresholds to try.
    candidates = iteration_2.make_candidates()
    # Start an empty dict for the thresholds.
    thresholds = {}
    # Go through the detectors.
    for name in iteration_2.detectors:
        # Find the threshold that meets the false-alarm budget.
        thresholds[name] = iteration_2.calibrate_threshold(iteration_2.detectors[name], normal_series_list, candidates[name])[0]
    # Return the thresholds.
    return thresholds


# Define a function that runs one detector on one signal.
def method_result(method, threshold, baseline_mean, monitored, outbreaks, newest_case_week, per_100k_per_case, line_back):
    """Take a detector name, its threshold, the prepared signal of iteration 2, the outbreaks, the newest week with cases, the unit of the cases and the line back to the measured signal; return what the page shows."""
    # List the calendar weeks.
    week_labels = monitored["week_label"].tolist()
    # List the log10 values.
    log_values = monitored["log_value"].tolist()
    # Find the alarms with the detector of iteration 2.
    periods = find_alarms(monitored["rise"].tolist(), iteration_2.detectors[method], threshold)
    # Check whether the last alarm is still going on.
    is_open = len(periods) > 0 and len(week_labels) - 1 - periods[-1][1] < QUIET_WEEKS
    # Write the alarms with week labels.
    alarms = add_labels(periods, week_labels)
    # List the alarm threshold.
    line = threshold_line(method, threshold, baseline_mean, log_values)
    # Start the result.
    result = {}
    # Store the normal level.
    result["baseline_level"] = chart_value(measured_log(baseline_mean, line_back), per_100k_per_case)
    # Start an empty list for the alarm threshold.
    result["thresholds"] = []
    # Go through the thresholds.
    for index in range(len(line)):
        # Find the week; the first threshold of the jump rule belongs to the second week.
        week_label = week_labels[len(week_labels) - len(line) + index]
        # Store the day and the threshold in the unit of the chart.
        result["thresholds"].append([str(wednesday(week_label)), chart_value(measured_log(line[index], line_back), per_100k_per_case)])
    # Start an empty list for the alarms.
    result["alarms"] = []
    # Go through the alarms.
    for first, last in periods:
        # Store the day, the value and the week number.
        result["alarms"].append([str(wednesday(week_labels[first])), chart_value(measured_log(log_values[first], line_back), per_100k_per_case), int(week_labels[first][6:])])
    # Store the delays.
    result["delays"] = measure_delays(alarms, outbreaks)
    # Store the false alarms.
    result["false_alarms"] = find_false_alarms(alarms, outbreaks, is_open)
    # Store the situation now.
    result["status"] = current_status(alarms, outbreaks, is_open, newest_case_week)
    # Store how many times the alarm threshold the newest value reaches.
    result["level_now"] = round(float(10 ** (measured_log(log_values[-1], line_back) - measured_log(line[-1], line_back))), 3)
    # Return the result.
    return result


# -----------------------------------------------------------------------------
# 5. Collecting the data of one virus
# -----------------------------------------------------------------------------

# Define a function that turns a weekly table into rows for the page.
def weekly_rows(table, column):
    """Take a weekly table and the name of a column; return a list of [Wednesday of the week, value]."""
    # Start an empty list.
    rows = []
    # Go through the weeks.
    for week_label, value in zip(table["week_label"], table[column]):
        # Store the day as text and the value.
        rows.append([str(wednesday(week_label)), float(value)])
    # Return the rows.
    return rows


# Define a function that predicts the coming weeks of one signal with the functions of iteration 2.
def predict_signal(table, per_100k_per_case):
    """Take a weekly table and the cases per 100,000 people of one case (None for wastewater); return the newest week and the predicted weeks as rows of [day, low value, high value]."""
    # List the known log10 values.
    log_values = table["log_value"].tolist()
    # Read the Wednesday of the newest week.
    newest_day = wednesday(table["week_label"].iloc[-1])
    # Read the newest value in the unit of the chart.
    newest_value = chart_value(log_values[-1], per_100k_per_case)
    # Start with the newest week, where nothing is uncertain.
    rows = [[str(newest_day), newest_value, newest_value]]
    # Go through the predicted weeks.
    for weeks_ahead in range(1, PREDICTION_WEEKS + 1):
        # Find the Wednesday of this week.
        day = newest_day + timedelta(days=7 * weeks_ahead)
        # Predict the low and the high value with the function of iteration 2.
        low, high = iteration_2.predict_range(log_values, weeks_ahead)
        # Show at least 0.001, because zero cannot be drawn on a log axis.
        low_value = max(chart_value(low, per_100k_per_case), 0.001)
        # Do the same for the high value.
        high_value = max(chart_value(high, per_100k_per_case), 0.001)
        # Store the day and both values.
        rows.append([str(day), low_value, high_value])
    # Return the rows.
    return rows


# Define a function that computes the results of every setting for one virus.
def all_results(wastewater, cases, baseline_first_week):
    """Take the weekly tables of one virus and its first baseline week; return the results by setting and the outbreaks by severity."""
    # Prepare both signals with the function of iteration 2.
    prepared = {}
    # Translate the wastewater into expected cases with the function of iteration 2.
    translated, correlation = iteration_2.translate_wastewater(wastewater, cases, baseline_first_week)
    # Prepare the translated wastewater.
    prepared["Wastewater"] = iteration_2.prepare_signal(translated, baseline_first_week)
    # Prepare the reported cases.
    prepared["Reported cases"] = iteration_2.prepare_signal(cases, baseline_first_week)
    # Take the monitored weeks of the cases, in which the actual outbreaks are found.
    monitored_cases = prepared["Reported cases"][2]
    # List their calendar weeks.
    case_labels = monitored_cases["week_label"].tolist()
    # Compute how many cases per 100,000 people one case is.
    per_100k_per_case = unit_of_cases(cases, baseline_first_week)
    # Set the unit of each signal in the chart.
    units = {"Wastewater": None, "Reported cases": per_100k_per_case}
    # Remember the severity and the budget of iteration 2, because the loops below change them.
    own_severity, own_arl0_weeks = iteration_2.OUTBREAK_FACTOR, iteration_2.ARL0_TARGET_WEEKS
    # Set the line back to the measured signal; the cases are not translated.
    lines_back = {"Reported cases": [1, 0]}
    # Find the line from expected cases back to the measured wastewater.
    lines_back["Wastewater"] = np.polyfit(translated["log_value"], wastewater["log_value"], 1)
    # Start an empty dict for the results.
    results = {}
    # Start an empty dict for the outbreaks.
    outbreaks_by_severity = {}
    # Go through the severities.
    for severity in SEVERITIES:
        # Set the severity in iteration 2, so all its functions use it.
        iteration_2.OUTBREAK_FACTOR = severity
        # Find the actual outbreaks.
        limit, periods = find_outbreaks(monitored_cases["value"].tolist(), prepared["Reported cases"][0])
        # Write them with week labels.
        outbreaks = add_labels(periods, case_labels)
        # Start an empty list for their days.
        days = []
        # Go through the outbreaks.
        for first, last in outbreaks:
            # Store the first and the last day.
            days.append([str(wednesday(first)), str(wednesday(last))])
        # Store the limit in the unit of the chart and the days.
        outbreaks_by_severity[f"{severity:g}"] = {"limit": round(float(limit * per_100k_per_case), 4), "periods": days}
        # Go through the signals and the false-alarm budgets.
        for signal in SIGNALS:
            # Take the prepared signal.
            baseline_mean, noise_sd, monitored = prepared[signal]
            # Go through the false-alarm budgets.
            for arl0_weeks in ARL0_CHOICES:
                # Set the budget in iteration 2.
                iteration_2.ARL0_TARGET_WEEKS = arl0_weeks
                # Calibrate all detectors.
                thresholds = calibrate_detectors(noise_sd)
                # Go through the detectors of iteration 2.
                for method in iteration_2.detectors:
                    # Name the setting, in the same way as monitor.js.
                    key = f"{signal}|{method}|{severity:g}|{arl0_weeks}"
                    # Store the result.
                    results[key] = method_result(method, thresholds[method], baseline_mean, monitored, outbreaks, case_labels[-1], units[signal], lines_back[signal])
    # Restore both values.
    iteration_2.OUTBREAK_FACTOR, iteration_2.ARL0_TARGET_WEEKS = own_severity, own_arl0_weeks
    # Return the results and the outbreaks.
    return results, outbreaks_by_severity


# Define a function that collects everything the page needs about one virus.
def virus_data(virus):
    """Take a virus name; return a dict with the weekly data, the predictions and all results."""
    # Load both signals with the function of iteration 2.
    signals = iteration_2.load_signals(virus)
    # Take the wastewater.
    wastewater = signals["Wastewater"]
    # Take the reported cases.
    cases = signals["Reported cases"]
    # Search the baseline with the function of iteration 2.
    baseline_first_week = iteration_2.find_baseline(wastewater)
    # Start the dict.
    data = {"short_name": SHORT_NAMES[virus]}
    # Store the day on which the newest wastewater value was published.
    data["published_wastewater"] = str(wednesday(wastewater["week_label"].iloc[-1]) + timedelta(days=WASTEWATER_PUBLICATION_DAYS))
    # Store the day on which the newest cases were published.
    data["published_cases"] = str(wednesday(cases["week_label"].iloc[-1]) + timedelta(days=CASES_PUBLICATION_DAYS))
    # Find the Monday of the first baseline week.
    baseline_start = wednesday(baseline_first_week) - timedelta(days=2)
    # Store the first and the last day of the baseline.
    data["baseline"] = [str(baseline_start), str(baseline_start + timedelta(days=7 * iteration_2.BASELINE_WEEKS - 1))]
    # Store the weekly wastewater values.
    data["wastewater"] = weekly_rows(wastewater, "value")
    # Store the weekly cases per 100,000 people.
    data["cases"] = weekly_rows(cases, "per_100k")
    # Predict the wastewater.
    data["wastewater_prediction"] = predict_signal(wastewater, None)
    # Predict the reported cases.
    data["cases_prediction"] = predict_signal(cases, unit_of_cases(cases, baseline_first_week))
    # Compute the results of every setting.
    data["results"], data["outbreaks"] = all_results(wastewater, cases, baseline_first_week)
    # Return the dict.
    return data


# -----------------------------------------------------------------------------
# 6. Collecting the data of the page
# -----------------------------------------------------------------------------

# Define a function that collects everything the page needs.
def website_data():
    """Return a dict with the settings the page opens with, the lists of signals and methods, and the data of every virus."""
    # Start the dict with the lists of the comparison table.
    data = {"signals": SIGNALS, "methods": list(iteration_2.detectors), "viruses": {}}
    # Go through the viruses.
    for virus in iteration_2.VIRUSES:
        # Collect the data of this virus.
        data["viruses"][virus] = virus_data(virus)
    # Open the page with the settings of iteration 2.
    defaults = {"virus": DEFAULT_VIRUS, "signal": SIGNALS[0], "method": DEFAULT_METHOD}
    # Add the outbreak severity as text, as in the drop-down list.
    defaults["severity"] = f"{iteration_2.OUTBREAK_FACTOR:g}"
    # Add the false-alarm budget as text.
    defaults["arl0_weeks"] = str(iteration_2.ARL0_TARGET_WEEKS)
    # Store the defaults.
    data["defaults"] = defaults
    # Return everything.
    return data
