// =============================================================================
// Website: running the outbreak detector in the browser
// -----------------------------------------------------------------------------
// What this file does:
//   Runs the method of iteration 2 on the weekly wastewater data inside the page,
//   with the viruses, the date range, the method and the settings the visitor picks in the
//   settings sentence, and writes the key figures, the chart (virus in wastewater on the
//   left axis, reported cases on the right axis, the alarm threshold, the alarm, the
//   outbreaks and the predictions with their uncertainty), the matrix of all methods and
//   signals, and the table of the prediction. The baseline is the
//   quietest stretch of the date range; noise, threshold and detectors mirror
//   shared/signal_monitor.py, shared/calibration.py and shared/detectors.py (named in the
//   comments), and tests/test_website_monitor.py checks that both give the same alarms. The
//   predictions are computed in shared/prediction.py.
//
// Agenda:
//   1. Colours and settings
//   2. Random numbers for the calibration
//   3. The method (mirrors the Python code)
//   4. Dates and texts
//   5. Drawing the chart
//   6. Writing the page
//   7. Starting the page
//   8. Command-line check used by the tests
//
// How to use:
//   Loaded by website/public/index.html. For the tests: node website/monitor.js <data.json> [virus,virus,...] [severity] [first day] [last day]
// =============================================================================


// -----------------------------------------------------------------------------
// 1. Colours and settings
// -----------------------------------------------------------------------------

// Set the colour of the wastewater line and its axis (blue; the legend in style.css uses the same colours).
const WASTEWATER_COLOUR = "#1f6fcc";
// Set the colour of the reported cases line and its axis (orange).
const CASES_COLOUR = "#c2560c";
// Set the colour of the alarm (red, as in the alarm box).
const ALARM_COLOUR = "#dc3c3d";
// Set the colour of the area of an outbreak (light grey).
const OUTBREAK_COLOUR = "#ececec";
// Set the colour of the baseline stripes where outbreak and baseline overlap.
const HATCH_BASELINE_COLOUR = "#cfe1f8";
// Set the colour of the outbreak stripes there.
const HATCH_OUTBREAK_COLOUR = "#dcdcdc";
// Set the colour of the area of the baseline weeks (light blue).
const BASELINE_COLOUR = "#eaf2fc";
// Set the colour of the line at the level of the baseline.
const BASELINE_LEVEL_COLOUR = "#16365f";
// Set the colour of secondary text, axes and the dashed alarm threshold.
const SECONDARY_TEXT = "#666666";
// Set the short month names for the x axis.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];


// -----------------------------------------------------------------------------
// 2. Random numbers for the calibration
// -----------------------------------------------------------------------------

// Define a function that returns a random number generator with a fixed seed (mulberry32), so every visit gives the same thresholds.
function makeRandomGenerator(seed) {
  // Keep the internal state as a 32-bit whole number.
  let state = seed >>> 0;
  // Return a function that gives the next number between 0 and 1.
  return function () {
    // Move the state forward by a fixed odd step.
    state = (state + 0x6d2b79f5) >>> 0;
    // Mix the bits of the state.
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    // Mix them a second time.
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    // Scale the result to a number between 0 and 1.
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

// Define a function that simulates outbreak-free standardised weekly values (mirrors make_calibration_series).
function makeCalibrationSeries(fixed) {
  // Create the generator from the project's seed.
  const random = makeRandomGenerator(fixed.random_seed);
  // Start an empty list for the series.
  const seriesList = [];
  // Go through the series.
  for (let run = 0; run < fixed.n_calibration_series; run++) {
    // Create an empty series of the fixed length.
    const series = new Float64Array(fixed.calibration_series_weeks);
    // Go through the weeks.
    for (let week = 0; week < series.length; week++) {
      // Draw one standard normal value with the Box-Muller formula (1 - random avoids log(0)).
      series[week] = Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
    }
    // Keep the series.
    seriesList.push(series);
  }
  // Return the series.
  return seriesList;
}


// -----------------------------------------------------------------------------
// 3. The method (mirrors the Python code)
// -----------------------------------------------------------------------------

// Define a function that returns the ISO week label of a date such as "2026-12-23" (mirrors iso_week_label).
function isoWeekLabel(isoDate) {
  // Read the date as a day in UTC.
  const day = new Date(isoDate + "T00:00:00Z");
  // Move to the Thursday of the same ISO week (Monday = 0), which decides the ISO year.
  day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7) + 3);
  // Find 4 January of that year, which always lies in ISO week 1.
  const fourthJanuary = new Date(Date.UTC(day.getUTCFullYear(), 0, 4));
  // Count the weeks between the Thursday of week 1 and this Thursday.
  const week = 1 + Math.round((day - fourthJanuary) / 86400000 / 7 - 3 / 7 + ((fourthJanuary.getUTCDay() + 6) % 7) / 7);
  // Join the year and the week with two digits.
  return `${day.getUTCFullYear()}-W${String(week).padStart(2, "0")}`;
}

// Define a function that finds the baseline of a date range: the weeks in a row with the lowest mean, with their level and noise (mirrors fit_baseline).
function findBaseline(weeks, nBaselineWeeks) {
  // Take fewer weeks when the range has fewer.
  const length = Math.min(nBaselineWeeks, weeks.length);
  // Start without a result.
  let baselineWeeks = null, lowestMean = Infinity;
  // Go through every possible first week.
  for (let start = 0; start + length <= weeks.length; start++) {
    // Take the weeks in a row.
    const candidate = weeks.slice(start, start + length);
    // Compute their mean log10 value.
    const mean = candidate.reduce((total, row) => total + row.log, 0) / length;
    // Keep them when they are quieter than all before; the tiny number ignores rounding errors, so the earlier one of two equal stretches wins.
    if (mean < lowestMean - 1e-9) [baselineWeeks, lowestMean] = [candidate, mean];
  }
  // Start an empty list for the week-to-week changes.
  const changes = [];
  // Go through the baseline weeks from the second one.
  for (let index = 1; index < baselineWeeks.length; index++) {
    // Keep the change from the week before.
    changes.push(baselineWeeks[index].log - baselineWeeks[index - 1].log);
  }
  // Compute the mean change.
  const meanChange = changes.reduce((total, change) => total + change, 0) / changes.length;
  // Compute the sample standard deviation of the changes (ddof = 1, as numpy in the Python code).
  const changeSd = Math.sqrt(changes.reduce((total, change) => total + (change - meanChange) ** 2, 0) / (changes.length - 1));
  // A change is the difference of two noisy weeks, so the noise of one week is its standard deviation divided by sqrt(2).
  return { baselineMean: lowestMean, noiseSd: changeSd / Math.SQRT2, first: baselineWeeks[0], last: baselineWeeks[length - 1] };
}

// Define the fixed threshold: return the first week above the threshold, or null (mirrors fixed_threshold_first_alarm).
function fixedThresholdFirstAlarm(zValues, threshold, shiftSd) {
  // Go through the weeks.
  for (let week = 0; week < zValues.length; week++) {
    // Return the week when its value is above the threshold.
    if (zValues[week] > threshold) return week;
  }
  // Return no alarm.
  return null;
}

// Define the jump rule: return the first week that rose by more than the threshold, or null (mirrors jump_rule_first_alarm).
function jumpRuleFirstAlarm(zValues, threshold, shiftSd) {
  // Start at week 1, because week 0 has no previous week to compare with.
  for (let week = 1; week < zValues.length; week++) {
    // Return the week when its rise since the week before is above the threshold.
    if (zValues[week] - zValues[week - 1] > threshold) return week;
  }
  // Return no alarm.
  return null;
}

// Define the normal CUSUM: return the first week whose statistic exceeds the threshold, or null (mirrors normal_cusum_first_alarm).
function normalCusumFirstAlarm(zValues, threshold, shiftSd) {
  // Start the statistic at zero.
  let statistic = 0;
  // Go through the weeks.
  for (let week = 0; week < zValues.length; week++) {
    // Add the evidence of this week and never go below zero.
    statistic = Math.max(0, statistic + zValues[week] - shiftSd / 2);
    // Raise the alarm when the statistic crosses the threshold.
    if (statistic > threshold) {
      // Return the alarm week.
      return week;
    }
  }
  // Return no alarm.
  return null;
}

// Store each detector under the name used in Python (mirrors SIGNAL_DETECTORS).
const SIGNAL_DETECTORS = {
  // The fixed threshold.
  "Fixed threshold": fixedThresholdFirstAlarm,
  // The jump rule.
  "Jump rule": jumpRuleFirstAlarm,
  // The normal CUSUM.
  "CUSUM": normalCusumFirstAlarm,
};

// Define a function that estimates the mean number of weeks until a false alarm (mirrors estimate_arl0).
function estimateArl0(detector, threshold, shiftSd, seriesList) {
  // Start the sum of quiet weeks at zero.
  let quietWeeks = 0;
  // Go through the outbreak-free series.
  for (const series of seriesList) {
    // Find the first (false) alarm.
    const alarmWeek = detector(series, threshold, shiftSd);
    // Count a series without alarm as its full length, plus the alarm week itself.
    quietWeeks += (alarmWeek === null ? series.length : alarmWeek) + 1;
  }
  // Return the mean.
  return quietWeeks / seriesList.length;
}

// Define a function that finds the smallest threshold reaching the false-alarm budget by bisection (mirrors calibrate_threshold with decimals).
function calibrateThreshold(detector, shiftSd, arl0Target, seriesList, lowestThreshold, fixed) {
  // Start the search at the lowest threshold the severity allows.
  let low = lowestThreshold;
  // Set the upper end.
  let high = fixed.max_cusum_threshold;
  // Estimate the ARL0 at the lower end.
  const arl0Low = estimateArl0(detector, low, shiftSd, seriesList);
  // Return the lowest threshold when it already meets the budget.
  if (arl0Low >= arl0Target) {
    // Return the threshold and its ARL0.
    return { threshold: low, arl0: arl0Low };
  }
  // Estimate the ARL0 at the upper end.
  let arl0High = estimateArl0(detector, high, shiftSd, seriesList);
  // Return no threshold when even the largest one fails.
  if (arl0High < arl0Target) {
    // Return nothing.
    return { threshold: null, arl0: null };
  }
  // Halve the range a fixed number of times.
  for (let step = 0; step < fixed.n_bisection_steps; step++) {
    // Take the middle.
    const middle = (low + high) / 2;
    // Estimate its ARL0.
    const arl0Middle = estimateArl0(detector, middle, shiftSd, seriesList);
    // Move the lower end up when the middle has too many false alarms.
    if (arl0Middle < arl0Target) {
      // Keep searching above the middle.
      low = middle;
    } else {
      // Keep searching below the middle.
      high = middle;
      // Remember the ARL0 of the new upper end.
      arl0High = arl0Middle;
    }
  }
  // Return the smallest threshold found that meets the budget.
  return { threshold: high, arl0: arl0High };
}

// Define a function that finds the last week of an alarm or an outbreak: it is over when enough weeks in a row are back to normal.
function endOfPeriod(isHigh, start, quietWeeks) {
  // Start with the first week.
  let last = start;
  // Go on until enough quiet weeks have passed, and remember the newest high week.
  for (let index = start + 1; index < isHigh.length && index - last <= quietWeeks; index++) if (isHigh[index]) last = index;
  // Return its position.
  return last;
}

// Define a function that calibrates the chosen detector on the baseline of the date range and runs it through the range (the threshold mirrors calibrate_detector).
function runRange(weeks, settings, seriesList, fixed) {
  // Find the baseline.
  const baseline = findBaseline(weeks, fixed.baseline_weeks);
  // Take the detector of the chosen method.
  const detector = SIGNAL_DETECTORS[settings.method];
  // Express the outbreak severity in noise units.
  const shiftSd = Math.log10(settings.severity) / baseline.noiseSd;
  // Require a rise of at least half the severity (on the log scale); the CUSUM already subtracts it from every week, so its threshold starts at zero.
  const lowestThreshold = settings.method === "CUSUM" ? 0 : shiftSd / 2;
  // Calibrate the threshold to the false-alarm budget.
  const threshold = calibrateThreshold(detector, shiftSd, settings.arl0_weeks, seriesList, lowestThreshold, fixed).threshold;
  // Standardise the log values with the baseline level and noise.
  const zValues = weeks.map((row) => (row.log - baseline.baselineMean) / baseline.noiseSd);
  // Mark the weeks above half the severity, the lowest border of every method; below it the signal is back to normal.
  const isHigh = zValues.map((z) => z >= shiftSd / 2);
  // Start an empty list for the alarms.
  const alarms = [];
  // Start the detector in the first normal week, because it cannot detect the start of a rise that began before the date range.
  let start = isHigh.indexOf(false);
  // Go on while the detector runs.
  while (threshold !== null && start !== -1 && start < weeks.length) {
    // Find its next alarm.
    const alarm = detector(zValues.slice(start), threshold, shiftSd);
    // Stop when there is none.
    if (alarm === null) break;
    // Find the last week before the signal is back to normal.
    const last = endOfPeriod(isHigh, start + alarm, fixed.quiet_weeks);
    // Keep the alarm; it is still going on when the date range ends before enough quiet weeks have passed.
    alarms.push({ first: weeks[start + alarm], last: weeks[last], isOpen: weeks.length - 1 - last < fixed.quiet_weeks });
    // Start the detector again after the quiet weeks.
    start = last + fixed.quiet_weeks + 1;
  }
  // Return everything.
  return { baseline: baseline, shiftSd: shiftSd, threshold: threshold, weeks: weeks, alarms: alarms };
}

// Define a function that finds the actual outbreaks of a date range: the weeks in which the reported cases reach the chosen severity, a multiple of their normal level.
function findOutbreaks(cases, settings, fixed) {
  // Compute the mean number of cases per week.
  const mean = cases.reduce((total, row) => total + row.count, 0) / cases.length;
  // Take the quiet weeks: those with at most the mean (over one year this is the 2 % rule of the US health authority CDC, because an average week holds 1/52 of all cases).
  const quietWeeks = cases.filter((row) => row.count <= mean);
  // Their mean is the normal level; multiply it by the severity.
  const limit = (settings.severity * quietWeeks.reduce((total, row) => total + row.count, 0)) / quietWeeks.length;
  // Mark the weeks that reach this number of cases.
  const isHigh = cases.map((row) => row.count >= limit);
  // Start an empty list for the outbreaks.
  const outbreaks = [];
  // Go to the first week of every outbreak.
  for (let start = isHigh.indexOf(true); start !== -1; ) {
    // Find its last week.
    const last = endOfPeriod(isHigh, start, fixed.quiet_weeks);
    // Keep it, and note whether it starts inside the date range or was already going on.
    outbreaks.push({ first: cases[start], last: cases[last], startsInside: start > 0 });
    // Find the next one.
    start = isHigh.indexOf(true, last + 1);
  }
  // Return the number of cases and the outbreaks.
  return { limit: limit, outbreaks: outbreaks };
}

// Define a function that turns the weekly rows of the data into objects with the log10 value.
function prepareWeeks(rows) {
  // Map every row [label, week end, published, value] to an object.
  return rows.map((row) => ({ label: row[0], weekEnd: row[1], published: row[2], value: row[3], log: Math.log10(row[3]) }));
}

// Define a function that combines the weekly curves of several viruses into one (mirrors combine_viruses).
function combineViruses(weekLists) {
  // Return a single virus unchanged.
  if (weekLists.length === 1) return weekLists[0];
  // Look up the log10 values of every other virus by week label.
  const others = weekLists.slice(1).map((weeks) => new Map(weeks.map((row) => [row.label, row.log])));
  // Start an empty list for the combined weeks.
  const combined = [];
  // Go through the weeks of the first virus.
  for (const row of weekLists[0]) {
    // Skip weeks that another virus has no value for.
    if (!others.every((logs) => logs.has(row.label))) continue;
    // Average the log10 values, so every virus counts the same whatever its amount.
    const meanLog = others.reduce((total, logs) => total + logs.get(row.label), row.log) / weekLists.length;
    // Go back from log10 to the value (the geometric mean).
    const value = 10 ** meanLog;
    // Keep the week with the dates of the first virus.
    combined.push({ label: row.label, weekEnd: row.weekEnd, published: row.published, value: value, log: Math.log10(value) });
  }
  // Return the combined weeks, oldest first.
  return combined;
}


// -----------------------------------------------------------------------------
// 4. Dates and texts
// -----------------------------------------------------------------------------

// Define a function that adds days to a date such as "2026-12-23".
function addDays(isoDate, days) {
  // Read the date as a day in UTC.
  const day = new Date(isoDate + "T00:00:00Z");
  // Move it by the number of days.
  day.setUTCDate(day.getUTCDate() + days);
  // Return the date in the same format.
  return day.toISOString().slice(0, 10);
}

// Define a function that turns a date into a number of days, so dates can be subtracted.
function dayNumber(isoDate) {
  // Count the days since 1 January 1970.
  return Date.parse(isoDate) / 86400000;
}

// Define a function that writes a date such as "2026-12-23" as "23 Dec 2026".
function readableDate(isoDate) {
  // Read the date as a day in UTC and write it.
  return new Date(isoDate + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

// Define a function that writes how many days ago a date was, seen from today in Germany.
function daysAgoText(isoDate) {
  // Read today's date in Germany; the Swedish format writes it as 2026-12-26.
  const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Berlin" });
  // Count the days since the date, at least zero.
  const days = Math.max(0, Math.round((new Date(today) - new Date(isoDate)) / 86400000));
  // Write the number of days, with the words in smaller letters.
  return `${days} <span class="figure-unit">${days === 1 ? "day" : "days"} ago</span>`;
}

// Define a function that writes a measured value with a sensible number of digits.
function readableNumber(value) {
  // Use whole numbers from 100 on and two digits below.
  return (value >= 100 ? Math.round(value) : Number(value.toPrecision(2))).toLocaleString("en-GB");
}

// Define a function that writes the low and the high value of a prediction, both with two digits.
function readableRange(week) {
  // Round both values and join them.
  return `${readableNumber(Number(week.low.toPrecision(2)))}–${readableNumber(Number(week.high.toPrecision(2)))}`;
}

// Define a function that writes a multiple of the baseline with a sensible number of digits.
function readableLevel(level) {
  // Use one decimal below 10 and none from 10 on.
  return level < 10 ? `${level.toFixed(1)}×` : `${Math.round(level)}×`;
}


// -----------------------------------------------------------------------------
// 5. Drawing the chart
// -----------------------------------------------------------------------------

// Define a function that writes the months and the years below a chart.
function monthAxis(x, height, bottom, left, right, from, to) {
  // Start the list of SVG parts.
  const parts = [];
  // Measure the width of a month.
  const monthWidth = 30.4 * (x(addDays(from, 1)) - x(from));
  // Start with the month of the first day.
  let month = `${from.slice(0, 7)}-01`;
  // Go through the months of the date range.
  while (month <= to) {
    // Find the first day of the next month: 32 days later it is always the next month.
    const nextMonth = `${addDays(month, 32).slice(0, 7)}-01`;
    // Read the name of the month.
    const name = MONTHS[Number(month.slice(5, 7)) - 1];
    // Find the visible start and end of the month.
    const start = Math.max(x(month), left), end = Math.min(x(nextMonth), right);
    // Check whether the year begins.
    const isJanuary = name === "Jan";
    // Draw a tick at the start of the month, a longer one at the start of a year; leave out the months when they are very narrow.
    if (month >= from && (isJanuary || monthWidth >= 6)) parts.push(`<line x1="${start}" x2="${start}" y1="${height - bottom}" y2="${height - bottom + (isJanuary ? 34 : 5)}" stroke="${SECONDARY_TEXT}"/>`);
    // Write the short name when there is room, only the first letter when there is less, and nothing when there is none or most of the month is cut off.
    if (monthWidth >= 10 && end - start > monthWidth * 0.6) parts.push(`<text x="${(start + end) / 2}" y="${height - bottom + 18}" text-anchor="middle" fill="${SECONDARY_TEXT}">${monthWidth >= 30 ? name : name[0]}</text>`);
    // Go on with the next month.
    month = nextMonth;
  }
  // Go through the years of the date range.
  for (let year = Number(from.slice(0, 4)); year <= Number(to.slice(0, 4)); year++) {
    // Find the visible start and end of the year.
    const start = Math.max(x(`${year}-01-01`), left), end = Math.min(x(`${year + 1}-01-01`), right);
    // Write the year in the middle when there is room.
    if (end - start > 34) parts.push(`<text x="${(start + end) / 2}" y="${height - bottom + 35}" text-anchor="middle" font-weight="600" fill="${SECONDARY_TEXT}">${year}</text>`);
  }
  // Draw the x axis.
  parts.push(`<line x1="${left}" x2="${right}" y1="${height - bottom}" y2="${height - bottom}" stroke="${SECONDARY_TEXT}"/>`);
  // Return the parts as one text.
  return parts.join("");
}

// Define a function that keeps the weeks inside the chosen date range.
function rowsInRange(rows, settings) {
  // Compare the dates as text, which works because they start with the year.
  return rows.filter((row) => row.weekEnd >= settings.from && row.weekEnd <= settings.to);
}

// Define a function that reads the prediction of the ticked viruses for one signal (computed by shared/prediction.py).
function predictedWeeks(data, settings, signal) {
  // Turn every row [day, low value, high value] into an object.
  const weeks = data.predictions[settings.virus][signal].map((row) => ({ weekEnd: row[0], low: row[1], high: row[2] }));
  // Go on until the end of the date range.
  for (let day = addDays(weeks[weeks.length - 1].weekEnd, 7); day <= settings.to; day = addDays(day, 7)) {
    // Repeat the week one year before, because only the usual level of the calendar week is left by then.
    weeks.push({ ...weeks[weeks.length - data.fixed.weeks_per_year], weekEnd: day });
  }
  // Keep the weeks inside the date range.
  return rowsInRange(weeks, settings);
}

// Define a function that writes the alarm threshold in the unit of the signal: above it, a week raises the alarm.
function thresholdRows(result, settings) {
  // Start an empty list for the weeks.
  const rows = [];
  // Go through the measured weeks.
  for (let index = 0; index < result.weeks.length; index++) {
    // The fixed threshold lies a fixed number of noise units above the baseline.
    let logLimit = result.baseline.baselineMean + result.threshold * result.baseline.noiseSd;
    // The CUSUM first subtracts half of the rise it is tuned for, so a single week must lie that much higher.
    if (settings.method === "CUSUM") logLimit += (result.shiftSd / 2) * result.baseline.noiseSd;
    // The jump rule compares with the week before.
    if (settings.method === "Jump rule") {
      // Skip the first week, which has no week before.
      if (index === 0) continue;
      // Measure from the week before instead of the baseline.
      logLimit = result.weeks[index - 1].log + result.threshold * result.baseline.noiseSd;
    }
    // Keep the date and the threshold.
    rows.push({ weekEnd: result.weeks[index].weekEnd, value: 10 ** logLimit });
  }
  // Continue the line to the end of the date range; the jump rule cannot, because it needs the week before.
  if (settings.method !== "Jump rule") for (let day = addDays(rows[rows.length - 1].weekEnd, 7); day <= settings.to; day = addDays(day, 7)) rows.push({ weekEnd: day, value: rows[0].value });
  // Return the weeks.
  return rows;
}

// Define a function that turns points into SVG polylines, starting a new piece where weeks are missing.
function polylines(points, x, y, attributes, longestGapDays = 8) {
  // Start the list of pieces with one empty piece.
  const pieces = [[]];
  // Go through the points.
  for (let index = 0; index < points.length; index++) {
    // Start a new piece when too many days lie between two points (normally more than a week).
    if (index > 0 && dayNumber(points[index].weekEnd) - dayNumber(points[index - 1].weekEnd) > longestGapDays) pieces.push([]);
    // Add the point to the current piece.
    pieces[pieces.length - 1].push(`${x(points[index].weekEnd).toFixed(1)},${y(points[index].value).toFixed(1)}`);
  }
  // Write one polyline per piece.
  return pieces.filter((piece) => piece.length > 0).map((piece) => `<polyline points="${piece.join(" ")}" fill="none" ${attributes}/>`).join("");
}

// Define a function that draws a prediction as an area that gets wider with its uncertainty.
function funnel(weeks, x, y, colour) {
  // Go along the high values from left to right.
  const upper = weeks.map((week) => `${x(week.weekEnd).toFixed(1)},${y(week.high).toFixed(1)}`);
  // Go back along the low values from right to left.
  const lower = weeks.map((week) => `${x(week.weekEnd).toFixed(1)},${y(week.low).toFixed(1)}`).reverse();
  // Write one light area with a thin outline, so it differs from the baseline area.
  return `<polygon points="${[...upper, ...lower].join(" ")}" fill="${colour}" fill-opacity="0.22" stroke="${colour}" stroke-opacity="0.6"/>`;
}

// Define a function that collects the reported cases of the ticked viruses, added up week by week.
function combinedCases(data, virusNames) {
  // Start with the weeks of the first virus: label, Sunday, cases per 100,000 people and number of cases.
  const sums = new Map(data.viruses[virusNames[0]].cases.map((row) => [row[0], { sunday: row[1], value: row[2], count: row[3] }]));
  // Go through the other ticked viruses.
  for (const name of virusNames.slice(1)) {
    // Look up this virus's weeks by week label.
    const values = new Map(data.viruses[name].cases.map((row) => [row[0], row]));
    // Go through the weeks kept so far.
    for (const label of [...sums.keys()]) {
      // Drop the week when this virus has no value for it.
      if (!values.has(label)) { sums.delete(label); continue; }
      // Add this virus's cases per 100,000 people.
      sums.get(label).value += values.get(label)[2];
      // Add this virus's number of cases.
      sums.get(label).count += values.get(label)[3];
    }
  }
  // Start an empty list for the weeks.
  const weeks = [];
  // Go through the kept weeks, oldest first; each is drawn at its Wednesday, like the wastewater weeks; the detectors use log10 of the number of cases plus one, as in iteration 2.
  for (const [label, week] of sums) weeks.push({ label: label, weekEnd: addDays(week.sunday, -4), value: week.value, count: week.count, log: Math.log10(week.count + 1) });
  // Return the weeks.
  return weeks;
}

// Define a function that returns the weeks of the signal the alarm uses.
function signalWeeks(data, settings) {
  // List the ticked viruses.
  const virusNames = settings.virus.split(",");
  // Take the reported cases when they are chosen.
  if (settings.signal === "Reported cases") return combinedCases(data, virusNames);
  // Take the combined wastewater curve otherwise.
  return combineViruses(virusNames.map((name) => prepareWeeks(data.viruses[name].weeks)));
}

// Define a function that builds a log axis: the position of a value and the round values to label.
function logAxis(values, top, bottom, headroom) {
  // Start the axis a little below the smallest value.
  const low = Math.log10(Math.min(...values) * 0.85);
  // Leave the wanted room above the largest value.
  const high = Math.log10(Math.max(...values) * headroom);
  // Define the position of a value between the bottom and the top of the drawing.
  const position = (value) => bottom - ((Math.log10(value) - low) / (high - low)) * (bottom - top);
  // Start an empty list for the round values.
  const ticks = [];
  // Go through the powers of ten from 0.001 to 10 million.
  for (let power = -3; power <= 7; power++) {
    // Go through 1, 2 and 5 times this power.
    for (const step of [1, 2, 5]) {
      // Compute the value; toPrecision removes tiny rounding errors.
      const tick = Number((step * 10 ** power).toPrecision(1));
      // Keep it when it lies on the axis.
      if (Math.log10(tick) >= low && Math.log10(tick) <= high) ticks.push(tick);
    }
  }
  // Return the position function and the round values.
  return { position: position, ticks: ticks };
}

// Define a function that draws the chart as SVG text: wastewater (left axis), reported cases (right axis), predictions, threshold, alarms, outbreaks and baselines; it also returns the position of a date, which the hover box needs.
function drawChart(view) {
  // Draw the chart as wide as its place on the page, between 320 and 800, so its texts stay readable on a phone.
  const width = Math.max(320, Math.min(800, view.pageWidth));
  // Set the height and the margins; the top margin holds the labels of the alarms.
  const height = width < 600 ? 370 : 450, left = 84, right = 66, top = 28, bottom = 50;
  // Define the position of a date on the x axis.
  const x = (date) => left + ((dayNumber(date) - dayNumber(view.from)) / (dayNumber(view.to) - dayNumber(view.from))) * (width - left - right);
  // Collect the values of the threshold and the baseline, which lie on the axis of the signal the alarm uses.
  const alarmValues = [...view.threshold.map((week) => week.value), view.baseline.level];
  // Collect the values of the left axis: the wastewater and its prediction.
  const leftValues = [...view.wastewater.map((week) => week.value), ...view.wastewaterPrediction.flatMap((week) => [week.low, week.high])];
  // Collect the values of the right axis: the reported cases and their prediction.
  const rightValues = [...view.cases.map((week) => week.value), ...view.casesPrediction.flatMap((week) => [week.low, week.high])];
  // Build the left axis.
  const leftAxis = logAxis([...leftValues, ...(view.alarmUsesCases ? [] : alarmValues)], top, height - bottom, 1.15);
  // Build the right axis with more room above, so the two lines do not hide each other.
  const rightAxis = logAxis([...rightValues, ...(view.alarmUsesCases ? alarmValues : [])], top, height - bottom, 5);
  // Draw the threshold and the alarm on the axis of the signal the alarm uses.
  const alarmAxis = view.alarmUsesCases ? rightAxis : leftAxis;
  // Start the list of SVG parts.
  const parts = [];
  // Define diagonal stripes in the colours of the baseline and the outbreak, a little darker than the areas so they can be told apart.
  parts.push(`<defs><pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="14" height="14" fill="${HATCH_BASELINE_COLOUR}"/><rect width="7" height="14" fill="${HATCH_OUTBREAK_COLOUR}"/></pattern></defs>`);
  // Define an area over the full height between two dates, cut off at the edges of the date range.
  const area = (first, last, fill) => {
    // Find the visible start and end.
    const start = Math.max(x(first), left), end = Math.min(x(last), width - right);
    // Return a rectangle, or nothing when no day is visible.
    return start < end ? `<rect x="${start}" y="${top}" width="${end - start}" height="${height - top - bottom}" fill="${fill}"/>` : "";
  };
  // Draw the baseline weeks as a light blue area.
  parts.push(area(view.baseline.first, view.baseline.last, BASELINE_COLOUR));
  // Go through the outbreaks.
  for (const outbreak of view.outbreaks) {
    // Draw the outbreak as a grey area.
    parts.push(area(outbreak.first, outbreak.last, OUTBREAK_COLOUR));
    // Draw the days that belong to both hatched in both colours.
    parts.push(area(outbreak.first > view.baseline.first ? outbreak.first : view.baseline.first, outbreak.last < view.baseline.last ? outbreak.last : view.baseline.last, "url(#hatch)"));
  }
  // Go through the round values of the left axis.
  for (const tick of leftAxis.ticks) {
    // Draw a light grid line.
    parts.push(`<line x1="${left}" x2="${width - right}" y1="${leftAxis.position(tick)}" y2="${leftAxis.position(tick)}" stroke="#e0e0e0"/>`);
    // Write the value in the colour of the wastewater line.
    parts.push(`<text x="${left - 8}" y="${leftAxis.position(tick) + 4}" text-anchor="end" fill="${WASTEWATER_COLOUR}">${tick.toLocaleString("en-GB")}</text>`);
  }
  // Go through the round values of the right axis and write them in the colour of the cases line.
  for (const tick of rightAxis.ticks) parts.push(`<text x="${width - right + 8}" y="${rightAxis.position(tick) + 4}" fill="${CASES_COLOUR}">${tick.toLocaleString("en-GB")}</text>`);
  // Add the months, the years and the x axis.
  parts.push(monthAxis(x, height, bottom, left, width - right, view.from, view.to));
  // Name the left axis.
  parts.push(`<text transform="translate(16 ${(top + height - bottom) / 2}) rotate(-90)" text-anchor="middle" font-weight="600" fill="${WASTEWATER_COLOUR}">Virus in wastewater (gene copies per litre)</text>`);
  // Name the right axis.
  parts.push(`<text transform="translate(${width - 8} ${(top + height - bottom) / 2}) rotate(-90)" text-anchor="middle" font-weight="600" fill="${CASES_COLOUR}">Reported cases per 100,000 people</text>`);
  // Draw the two predictions as areas that get wider with their uncertainty.
  parts.push(funnel(view.wastewaterPrediction, x, leftAxis.position, WASTEWATER_COLOUR), funnel(view.casesPrediction, x, rightAxis.position, CASES_COLOUR));
  // Draw the alarm threshold as one dashed grey line.
  parts.push(polylines(view.threshold, x, alarmAxis.position, `stroke="${SECONDARY_TEXT}" stroke-width="1.5" stroke-dasharray="6 3"`, 366));
  // Draw the reported cases.
  parts.push(polylines(view.cases, x, rightAxis.position, `stroke="${CASES_COLOUR}" stroke-width="2.5" stroke-linejoin="round"`));
  // Draw the wastewater.
  parts.push(polylines(view.wastewater, x, leftAxis.position, `stroke="${WASTEWATER_COLOUR}" stroke-width="2.5" stroke-linejoin="round"`));
  // Draw the level of the baseline as a line through the whole date range.
  parts.push(`<line x1="${left}" x2="${width - right}" y1="${alarmAxis.position(view.baseline.level)}" y2="${alarmAxis.position(view.baseline.level)}" stroke="${BASELINE_LEVEL_COLOUR}" stroke-width="1.5"/>`);
  // Check whether two alarms are too close for the word "week".
  const isCrowded = view.alarms.some((alarm, index) => index > 0 && x(alarm.weekEnd) - x(view.alarms[index - 1].weekEnd) < 84);
  // Go through the alarms.
  for (const alarm of view.alarms) {
    // Draw a red vertical line in the week of the alarm.
    parts.push(`<line x1="${x(alarm.weekEnd)}" x2="${x(alarm.weekEnd)}" y1="${top - 8}" y2="${height - bottom}" stroke="${ALARM_COLOUR}" stroke-width="1.5"/>`);
    // Mark the value that raised the alarm.
    parts.push(`<circle cx="${x(alarm.weekEnd)}" cy="${alarmAxis.position(alarm.value)}" r="5" fill="${ALARM_COLOUR}" stroke="#ffffff" stroke-width="2"/>`);
    // Write the week above the line, centred on it.
    parts.push(`<text x="${x(alarm.weekEnd)}" y="16" text-anchor="middle" font-weight="600" fill="${ALARM_COLOUR}">&#9650; ${isCrowded ? "" : "week "}${alarm.weekNumber}</text>`);
  }
  // Add the vertical line that follows the pointer, hidden at first.
  parts.push(`<line id="pointer-line" y1="${top}" y2="${height - bottom}" stroke="${SECONDARY_TEXT}" visibility="hidden"/>`);
  // Return one SVG element that scales with the page, its width and the position of a date.
  return { svg: `<svg viewBox="0 0 ${width} ${height}" font-size="13" font-family="inherit" role="img" aria-label="${view.ariaLabel}">${parts.join("")}</svg>`, width: width, x: x };
}

// Define a function that writes the numbers of one week for the box next to the pointer.
function hoverText(view, weekEnd) {
  // Define how to find a week in a list.
  const find = (rows) => rows.find((row) => row.weekEnd === weekEnd);
  // Define a line of the box: a coloured mark, a name and a number.
  const line = (colour, name, number) => `<div><i style="background:${colour}"></i>${name}<b>${number}</b></div>`;
  // Start with the week and its date.
  const lines = [`<strong>Week ${Number(isoWeekLabel(weekEnd).slice(6))} · ${readableDate(weekEnd)}</strong>`];
  // Find the measured and the predicted wastewater.
  const wastewater = find(view.wastewater), wastewaterPrediction = find(view.wastewaterPrediction);
  // Write the measured value, or the predicted range when nothing is measured yet.
  if (wastewater) lines.push(line(WASTEWATER_COLOUR, "Wastewater", readableNumber(wastewater.value)));
  else if (wastewaterPrediction) lines.push(line(WASTEWATER_COLOUR, "Wastewater prediction", readableRange(wastewaterPrediction)));
  // Find the reported and the predicted cases.
  const cases = find(view.cases), casesPrediction = find(view.casesPrediction);
  // Write them in the same way.
  if (cases) lines.push(line(CASES_COLOUR, "Cases per 100,000", readableNumber(cases.value)));
  else if (casesPrediction) lines.push(line(CASES_COLOUR, "Cases prediction", readableRange(casesPrediction)));
  // Find the threshold of the week.
  const threshold = find(view.threshold);
  // Write it.
  if (threshold) lines.push(line(SECONDARY_TEXT, "Threshold", readableNumber(threshold.value)));
  // Write the level of the baseline.
  lines.push(line(BASELINE_LEVEL_COLOUR, "Baseline", readableNumber(view.baseline.level)));
  // Write the value that raised the alarm in the week of an alarm.
  for (const alarm of view.alarms) if (alarm.weekEnd === weekEnd) lines.push(line(ALARM_COLOUR, "Alarm at", readableNumber(alarm.value)));
  // Write from how many cases on a week counts as an outbreak.
  for (const outbreak of view.outbreaks) if (weekEnd >= outbreak.first && weekEnd <= outbreak.last) lines.push(line("#b5b5b5", "Outbreak from", readableNumber(view.outbreakLimit)));
  // Return the lines.
  return lines.join("");
}

// Define a function that writes the chart into the page and shows the numbers of the week under the pointer.
function showChart(view) {
  // Find the place of the chart.
  const place = document.getElementById("chart");
  // Draw the chart.
  const chart = drawChart(view);
  // Write it together with the empty box for the numbers.
  place.innerHTML = `${chart.svg}<div class="hover-box" hidden></div>`;
  // Find the box and the vertical line.
  const box = place.querySelector(".hover-box"), pointerLine = document.getElementById("pointer-line");
  // List the days of all weeks in the chart, without repetitions.
  const days = [...new Set([...view.wastewater, ...view.cases, ...view.wastewaterPrediction, ...view.casesPrediction].map((row) => row.weekEnd))];
  // Define what happens when the pointer moves over the chart, or a finger touches it.
  const showWeek = (event) => {
    // Measure where the chart is on the screen.
    const frame = place.getBoundingClientRect();
    // Turn the position of the pointer into the units of the drawing.
    const position = ((event.clientX - frame.left) / frame.width) * chart.width;
    // Find the nearest week.
    const weekEnd = days.reduce((nearest, day) => (Math.abs(chart.x(day) - position) < Math.abs(chart.x(nearest) - position) ? day : nearest));
    // Move the vertical line to this week.
    pointerLine.setAttribute("x1", chart.x(weekEnd));
    // Keep it vertical.
    pointerLine.setAttribute("x2", chart.x(weekEnd));
    // Show it.
    pointerLine.setAttribute("visibility", "visible");
    // Write the numbers into the box.
    box.innerHTML = hoverText(view, weekEnd);
    // Show the box.
    box.hidden = false;
    // Find the week on the screen, measured from the left edge of the chart.
    const weekPosition = (chart.x(weekEnd) / chart.width) * frame.width;
    // Put the box to the right of the week in the left half of the chart, and to the left of it in the right half.
    const boxPosition = weekPosition < frame.width / 2 ? weekPosition + 12 : weekPosition - box.offsetWidth - 12;
    // Keep the box inside the chart.
    box.style.left = `${Math.max(0, Math.min(boxPosition, frame.width - box.offsetWidth))}px`;
  };
  // Follow the pointer.
  place.onpointermove = showWeek;
  // Show the week a finger touches.
  place.onpointerdown = showWeek;
  // Define what happens when the pointer leaves the chart.
  place.onpointerleave = () => {
    // Hide the box.
    box.hidden = true;
    // Hide the vertical line.
    pointerLine.setAttribute("visibility", "hidden");
  };
}


// -----------------------------------------------------------------------------
// 6. Writing the page
// -----------------------------------------------------------------------------

// Define a function that fills every element marked with data-field="name" with its text.
function fillFields(fields) {
  // Go through the fields.
  for (const [name, text] of Object.entries(fields)) {
    // Go through every element with this field name.
    for (const element of document.querySelectorAll(`[data-field="${name}"]`)) element.innerHTML = text;
  }
}

// Define a function that compares the alarms of a date range with the actual outbreaks.
function evaluateAlarms(alarms, outbreaks) {
  // Define when an alarm belongs to an outbreak: both share at least one week.
  const belongs = (alarm, outbreak) => alarm.first.weekEnd <= outbreak.last.weekEnd && alarm.last.weekEnd >= outbreak.first.weekEnd;
  // Count the alarms that are over and belong to no outbreak.
  const falseAlarms = alarms.filter((alarm) => !alarm.isOpen && !outbreaks.some((outbreak) => belongs(alarm, outbreak))).length;
  // Start an empty list for the delays.
  const delays = [];
  // Start with every alarm unused, so a long alarm counts only for its first outbreak.
  let unused = alarms;
  // Go through the outbreaks.
  for (const outbreak of outbreaks) {
    // Find the first unused alarm that belongs to it.
    const alarm = unused.find((candidate) => belongs(candidate, outbreak));
    // Remove all alarms of this outbreak from the unused ones.
    unused = unused.filter((candidate) => !belongs(candidate, outbreak));
    // Keep the weeks from the outbreak to the alarm (negative = the alarm came first); an outbreak that began before the date range cannot be measured.
    if (outbreak.startsInside) delays.push({ label: outbreak.first.label, delay: alarm ? Math.round((dayNumber(alarm.first.weekEnd) - dayNumber(outbreak.first.weekEnd)) / 7) : null });
  }
  // Return both.
  return { delays: delays, falseAlarms: falseAlarms };
}

// Define a function that runs every method on every signal for the chosen date range (the matrix of iteration 2).
function compareMethods(data, settings, seriesList) {
  // Find the actual outbreaks in the reported cases, which are the same for every method and signal.
  const outbreaks = findOutbreaks(rowsInRange(combinedCases(data, settings.virus.split(",")), settings), settings, data.fixed).outbreaks;
  // Start an empty list for the cells: one entry per method and signal.
  const entries = [];
  // Go through the methods.
  for (const method of Object.keys(SIGNAL_DETECTORS)) {
    // Go through the signals.
    for (const signal of data.fixed.signals) {
      // Replace the method and the signal, and keep every other setting.
      const chosen = { ...settings, method: method, signal: signal };
      // Run the method on the signal.
      const result = runRange(rowsInRange(signalWeeks(data, chosen), chosen), chosen, seriesList, data.fixed);
      // Keep the entry with its delays and false alarms.
      entries.push({ method: method, signal: signal, result: result, ...evaluateAlarms(result.alarms, outbreaks) });
    }
  }
  // Return the entries.
  return entries;
}

// Define a function that writes a delay with its sign.
function readableDelay(delay) {
  // Round to one decimal, which only an average needs.
  const rounded = Math.round(delay * 10) / 10;
  // Write a plus or a minus in front, except for zero.
  return (rounded > 0 ? "+" : rounded < 0 ? "−" : "") + Math.abs(rounded);
}

// Define a function that writes the results of the chosen date range as a table with one line per method.
function fillComparison(data, settings, seriesList) {
  // Compute the results of every method and signal.
  const entries = compareMethods(data, settings, seriesList);
  // Write the signals above their two columns.
  const signals = data.fixed.signals.map((signal) => `<th colspan="2">${signal}</th>`).join("");
  // Write the names of the two columns under every signal; several outbreaks are averaged.
  const columns = data.fixed.signals.map(() => `<th>${entries[0].delays.length > 1 ? "Average delay" : "Delay"} (weeks)</th><th>False alarms</th>`).join("");
  // Start an empty list for the lines.
  const lines = [];
  // Go through the methods.
  for (const method of Object.keys(SIGNAL_DETECTORS)) {
    // Start the line with the name of the method.
    let line = `<td>${method}</td>`;
    // Go through the two entries of this method, one per signal.
    for (const entry of entries.filter((candidate) => candidate.method === method)) {
      // Mark the cells of the chosen method and signal.
      const mark = method === settings.method && entry.signal === settings.signal ? ' class="chosen"' : "";
      // Take the outbreaks with an alarm.
      const found = entry.delays.filter((row) => row.delay !== null);
      // Count the outbreaks without one.
      const nMissed = entry.delays.length - found.length;
      // Write every single delay for the pointer, such as "2025-W47: −1".
      const details = entry.delays.map((row) => `${row.label}: ${row.delay === null ? "no alarm" : readableDelay(row.delay)}`).join(", ");
      // Write the average, or a dash without an alarm or an outbreak.
      const average = found.length === 0 ? "–" : readableDelay(found.reduce((total, row) => total + row.delay, 0) / found.length);
      // Add the number of missed outbreaks and the number of false alarms.
      line += `<td${mark} title="${details}">${average}${nMissed > 0 ? ` <span class="note">(${nMissed} missed)</span>` : ""}</td><td${mark}>${entry.falseAlarms}</td>`;
    }
    // Keep the line.
    lines.push(`<tr>${line}</tr>`);
  }
  // Write the table into the page.
  fillFields({ comparison_head: `<tr><th rowspan="2">Method</th>${signals}</tr><tr>${columns}</tr>`, comparison_rows: lines.join("") });
}

// Define a function that says whether a predicted range reaches a limit.
function reachesLimit(week, limit) {
  // Say yes when even the low value reaches it, no when not even the high value does, and possible in between.
  return week.low >= limit ? "Yes" : week.high < limit ? "No" : "Possible";
}

// Define a function that writes the prediction as a table with one line per week.
function fillPrediction(view, settings) {
  // Leave out the first week, which is measured.
  const weeks = view.wastewaterPrediction.slice(1);
  // Hide the section when the date range ends before the prediction.
  document.getElementById("prediction-section").hidden = weeks.length === 0;
  // Start an empty list for the lines.
  const lines = [];
  // Go through the predicted weeks.
  for (const week of weeks) {
    // Find the predicted cases of the same week.
    const cases = view.casesPrediction.find((row) => row.weekEnd === week.weekEnd);
    // Find the alarm threshold of the week; the jump rule has none, because it needs the measured week before.
    const threshold = view.threshold.find((row) => row.weekEnd === week.weekEnd);
    // Take the prediction of the signal the alarm uses.
    const signal = view.alarmUsesCases ? cases : week;
    // Write the week, both ranges and whether they reach the alarm threshold and the outbreak.
    lines.push(`<tr><td>${Number(isoWeekLabel(week.weekEnd).slice(6))} <span class="note">${readableDate(week.weekEnd)}</span></td><td>${readableRange(week)}</td><td>${cases ? readableRange(cases) : "–"}</td><td>${threshold && signal ? reachesLimit(signal, threshold.value) : "–"}</td><td>${cases ? reachesLimit(cases, view.outbreakLimit) : "–"}</td></tr>`);
  }
  // Write the table into the page.
  fillFields({ prediction_head: `<tr><th>Week</th><th>Wastewater</th><th>Cases per 100,000</th><th>Above alarm threshold</th><th>Outbreak (${settings.severity}× normal)</th></tr>`, prediction_rows: lines.join("") });
}

// Define a function that fills the four boxes with the situation now; they follow every setting except the date range, because they always look at the last 12 months.
function fillFigures(data, sentence, shortName, seriesList) {
  // List the ticked viruses.
  const virusNames = sentence.virus.split(",");
  // Take all weeks of the chosen signal.
  const allWeeks = signalWeeks(data, sentence);
  // Replace the chosen date range by the last 12 months.
  const settings = { ...sentence, from: addDays(allWeeks[allWeeks.length - 1].weekEnd, -7 * data.fixed.weeks_per_year), to: data.defaults.to };
  // Take the weeks of the signal and the reported cases of this time.
  const weeks = rowsInRange(allWeeks, settings), cases = rowsInRange(combinedCases(data, virusNames), settings);
  // Check whether the reported cases are the chosen signal.
  const usesCases = settings.signal === "Reported cases";
  // Take the last reported cases per 100,000 people, or the ones estimated from the newest wastewater (computed by build_site.py).
  const casesPer100k = usesCases ? cases[cases.length - 1].value : virusNames.reduce((total, name) => total + data.viruses[name].cases_per_100k, 0);
  // Read the day on which the newest data of the chosen signal were published.
  const published = usesCases ? data.viruses[virusNames[0]].cases_published : weeks[weeks.length - 1].published;
  // Run the method.
  const result = runRange(weeks, settings, seriesList, data.fixed);
  // Find the actual outbreaks.
  const outbreaks = findOutbreaks(cases, settings, data.fixed).outbreaks;
  // Take the newest alarm and the newest outbreak.
  const alarm = result.alarms[result.alarms.length - 1], outbreak = outbreaks[outbreaks.length - 1];
  // Take the newest week of the signal.
  const newest = weeks[weeks.length - 1];
  // Find the alarm threshold of this week, the same line as in the chart; it depends on the virus, the signal, the severity, the method and the false-alarm budget.
  const limit = thresholdRows(result, settings).find((row) => row.weekEnd === newest.weekEnd).value;
  // Start with the normal situation: no alarm, or it is over.
  let status = { name: "Normal situation", icon: "&#9679;", style: "figure-quiet" };
  // An outbreak is coming when an alarm is going on, but the reported cases have not reached the outbreak severity since.
  if (alarm && alarm.isOpen && !(outbreak && outbreak.last.weekEnd >= alarm.first.weekEnd)) status = { name: "Upcoming outbreak", icon: "&#9670;", style: "figure-upcoming" };
  // There is an outbreak when the newest week of reported cases reaches the outbreak severity.
  if (outbreak && outbreak.last.label === cases[cases.length - 1].label) status = { name: "Current outbreak", icon: "&#9650;", style: "figure-alarm" };
  // Colour the box of the status, always together with an icon.
  document.getElementById("status-figure").className = `figure ${status.style}`;
  // Write the four boxes.
  fillFields({
    cases_label: `${shortName} cases now`,
    cases_value: `${casesPer100k < 10 ? casesPer100k.toFixed(1) : Math.round(casesPer100k)} <span class="figure-unit">per 100,000</span>`,
    updated_value: daysAgoText(published),
    status_label: `${shortName} status now`,
    status_value: `<span class="figure-icon" aria-hidden="true">${status.icon}</span> ${status.name}`,
    level_label: `${shortName} level now`,
    level_now: `${readableLevel(10 ** newest.log / limit)} <span class="figure-unit">threshold</span>`,
  });
}

// Define a function that computes everything for the chosen settings and writes the page.
function render(data, settings, seriesList) {
  // List the ticked viruses.
  const virusNames = settings.virus.split(",");
  // Join their short names, such as "Flu + RSV".
  const shortName = virusNames.map((name) => data.viruses[name].short_name).join(" + ");
  // Prepare the weeks of every ticked virus and combine them into one curve.
  const weeks = combineViruses(virusNames.map((name) => prepareWeeks(data.viruses[name].weeks)));
  // Name the ticked viruses in the settings sentence.
  document.getElementById("virus-summary").textContent = shortName;
  // Collect the reported cases of the ticked viruses.
  const cases = combinedCases(data, virusNames);
  // Fill the four boxes, which show the situation now.
  fillFigures(data, settings, shortName, seriesList);
  // Write the day of the newest wastewater data into its source box.
  fillFields({ published_wastewater: readableDate(weeks[weeks.length - 1].published) });
  // Write the day of the newest case numbers of every virus into its source box.
  for (const virus of Object.values(data.viruses)) fillFields({ [`published_${virus.short_name}`]: readableDate(virus.cases_published) });
  // Check whether the alarm uses the reported cases.
  const alarmUsesCases = settings.signal === "Reported cases";
  // Run the chosen method on the chosen signal inside the date range.
  const result = runRange(rowsInRange(signalWeeks(data, settings), settings), settings, seriesList, data.fixed);
  // Find the actual outbreaks in the reported cases, whichever signal the alarm uses.
  const actual = findOutbreaks(rowsInRange(cases, settings), settings, data.fixed);
  // List the settings with one evaluated value in iteration 2, which compared all methods.
  const evaluatedSettings = ["virus", "arl0_weeks", "severity"];
  // Show a note when one of them differs from the evaluated value.
  document.getElementById("custom-note").hidden = evaluatedSettings.every((name) => String(settings[name]) === String(data.defaults[name]));
  // Fill the comparison of all methods and signals.
  fillComparison(data, settings, seriesList);
  // Read the predictions inside the date range; the first week of each is the newest measured one.
  const wastewaterPrediction = predictedWeeks(data, settings, "wastewater"), casesPrediction = predictedWeeks(data, settings, "cases");
  // Show the prediction in the legend only when the date range reaches it.
  for (const entry of document.querySelectorAll(".prediction-legend")) entry.hidden = wastewaterPrediction.length < 2;
  // Find the week with the most cases, to measure how many cases per 100,000 people one case stands for.
  const largestWeek = cases.reduce((largest, row) => (row.count > largest.count ? row : largest));
  // Compute this factor.
  const per100kPerCase = largestWeek.value / largestWeek.count;
  // Define how to write a level in the unit of the chart: for reported cases, take away the one that was added before the logarithm and turn the number of cases into cases per 100,000 people.
  const inChartUnit = (value) => (alarmUsesCases ? (value - 1) * per100kPerCase : value);
  // Collect everything the chart shows.
  const view = {
    from: settings.from,
    to: settings.to,
    pageWidth: document.getElementById("chart").clientWidth,
    wastewater: rowsInRange(weeks, settings),
    wastewaterPrediction: wastewaterPrediction,
    // Leave out weeks without cases, because a log axis has no zero.
    cases: rowsInRange(cases, settings).filter((row) => row.value > 0),
    casesPrediction: casesPrediction,
    threshold: thresholdRows(result, settings).map((row) => ({ weekEnd: row.weekEnd, value: inChartUnit(row.value) })),
    alarmUsesCases: alarmUsesCases,
    // Draw the baseline from the Monday of its first to the Sunday of its last week.
    baseline: { first: addDays(result.baseline.first.weekEnd, -2), last: addDays(result.baseline.last.weekEnd, 4), level: inChartUnit(10 ** result.baseline.baselineMean) },
    alarms: result.alarms.map((alarm) => ({ weekEnd: alarm.first.weekEnd, value: alarm.first.value, weekNumber: Number(alarm.first.label.slice(6)) })),
    outbreaks: actual.outbreaks.map((outbreak) => ({ first: outbreak.first.weekEnd, last: outbreak.last.weekEnd })),
    // Compute from how many cases per 100,000 people on a week counts as an outbreak.
    outbreakLimit: actual.limit * per100kPerCase,
    ariaLabel: `Line chart of ${shortName} from ${readableDate(settings.from)} to ${readableDate(settings.to)}: virus in wastewater on the left axis, reported cases per 100,000 people on the right axis, the alarm threshold, the alarm, the outbreaks and the prediction.`,
  };
  // Draw the chart.
  showChart(view);
  // Write the table of the prediction.
  fillPrediction(view, settings);
}


// -----------------------------------------------------------------------------
// 7. Starting the page
// -----------------------------------------------------------------------------

// Define a function that corrects a typed number: empty becomes the default, and the value stays within its limits.
function correctNumber(input) {
  // Read the typed number, or the default when nothing valid was typed.
  const typed = input.value === "" ? Number(input.defaultValue) : Number(input.value);
  // Keep it between the smallest and the largest value.
  const limited = Math.min(Math.max(typed, Number(input.min)), Number(input.max));
  // Write it back as a whole number, or with at most two decimals when the field allows decimals.
  input.value = input.step === "1" ? Math.round(limited) : Math.round(limited * 100) / 100;
}

// Define a function that keeps a date between two others.
function limitDate(date, first, last) {
  // Compare the dates as text, which works because they start with the year.
  return date < first ? first : date > last ? last : date;
}

// Define a function that keeps the date range within the data of the ticked viruses and their prediction.
function correctDates(fromField, toField, data, settings) {
  // Take the wastewater weeks of the ticked viruses.
  const weeks = combineViruses(settings.virus.split(",").map((name) => prepareWeeks(data.viruses[name].weeks)));
  // Read the shortest date range, which holds the baseline weeks.
  const shortest = data.fixed.shortest_range_days;
  // Allow the first day from the first week with data on.
  fromField.min = weeks[0].weekEnd;
  // Leave room for the shortest range before the newest week.
  fromField.max = addDays(weeks[weeks.length - 1].weekEnd, -shortest);
  // Allow the last day from the end of the first possible range on.
  toField.min = addDays(fromField.min, shortest);
  // Allow it many years ahead; the limit only stops typing errors.
  toField.max = addDays(weeks[weeks.length - 1].weekEnd, 7 * data.fixed.weeks_per_year * data.fixed.longest_prediction_years);
  // Correct the first day; an empty field becomes the default.
  const from = limitDate(fromField.value || fromField.defaultValue, fromField.min, fromField.max);
  // Correct the last day, which must leave the shortest range.
  const to = limitDate(toField.value || toField.defaultValue, addDays(from, shortest), toField.max);
  // Write the first day back when it changed.
  if (fromField.value !== from) fromField.value = from;
  // Write the last day back when it changed.
  if (toField.value !== to) toField.value = to;
  // Return both.
  return [from, to];
}

// Define a function that reads the settings sentence.
function readSettings(form, data) {
  // Read the fixed values of the method.
  const fixed = data.fixed;
  // Start with the defaults, which hold the baseline weeks, because the sentence does not change them.
  const settings = { ...data.defaults };
  // Find the unit of the false-alarm budget.
  const unit = form.elements.false_alarm_unit;
  // Allow the same longest budget in both units.
  form.elements.false_alarm_number.max = unit.value === "year" ? fixed.max_false_alarm_years : 12 * fixed.max_false_alarm_years;
  // Go through the number fields.
  for (const input of form.querySelectorAll('input[type="number"]')) {
    // Correct the typed value.
    correctNumber(input);
    // Store it.
    settings[input.name] = Number(input.value);
  }
  // Write "year" or "years" to match the number.
  for (const option of unit.options) option.textContent = settings.false_alarm_number === 1 ? option.value : `${option.value}s`;
  // Turn the budget into weeks, the unit of the ARL0.
  settings.arl0_weeks = Math.round(settings.false_alarm_number * (unit.value === "year" ? fixed.weeks_per_year : fixed.weeks_per_year / 12));
  // Go through the drop-down lists and store each value.
  for (const select of form.querySelectorAll("select")) settings[select.name] = select.value;
  // Join the ticked viruses, in the order of the list, with commas.
  settings.virus = [...form.querySelectorAll('input[name="virus"]:checked')].map((box) => box.value).join(",");
  // Correct the date range and store it.
  [settings.from, settings.to] = correctDates(form.elements.from, form.elements.to, data, settings);
  // Return the settings.
  return settings;
}

// Define a function that starts the page.
function start() {
  // Read the data written into the page by build_site.py.
  const data = JSON.parse(document.getElementById("data").textContent);
  // Find the settings sentence.
  const form = document.getElementById("settings");
  // Read settings from the address, so a chosen view can be shared as a link.
  const address = new URLSearchParams(window.location.search);
  // Go through the drop-down lists.
  for (const select of form.querySelectorAll("select")) {
    // Use the value from the address when it is one of the choices.
    if (address.has(select.name) && [...select.options].some((option) => option.value === address.get(select.name))) select.value = address.get(select.name);
  }
  // Go through the number and date fields and use the values from the address; readSettings corrects them when needed.
  for (const input of form.querySelectorAll('input[type="number"], input[type="date"]')) if (address.has(input.name)) input.value = address.get(input.name);
  // Find the virus tick boxes.
  const virusBoxes = [...form.querySelectorAll('input[name="virus"]')];
  // Tick the viruses named in the address, when at least one of them exists.
  if (address.has("virus") && virusBoxes.some((box) => address.get("virus").split(",").includes(box.value))) {
    // Tick exactly the named viruses.
    for (const box of virusBoxes) box.checked = address.get("virus").split(",").includes(box.value);
  }
  // Find the drop-down of the viruses.
  const picker = document.getElementById("virus-picker");
  // Close it when the visitor clicks anywhere else on the page.
  document.addEventListener("click", (event) => { if (!picker.contains(event.target)) picker.open = false; });
  // Simulate the outbreak-free series once.
  const seriesList = makeCalibrationSeries(data.fixed);
  // Define what happens when a setting changes.
  const update = () => {
    // Read the settings.
    const settings = readSettings(form, data);
    // Start an empty address query.
    const query = new URLSearchParams();
    // Put only settings that differ from the default into the address; the weeks of the ARL0 follow from the number and the unit.
    for (const [name, value] of Object.entries(settings)) if (name !== "arl0_weeks" && String(value) !== String(data.defaults[name])) query.set(name, value);
    // Update the address without reloading the page.
    window.history.replaceState(null, "", query.toString() ? `?${query}` : window.location.pathname);
    // Compute and write the page.
    render(data, settings, seriesList);
  };
  // Update when a setting changes.
  form.addEventListener("change", (event) => {
    // Keep at least one virus ticked: tick the last one again when it is unticked.
    if (event.target.name === "virus" && !virusBoxes.some((box) => box.checked)) event.target.checked = true;
    // Take the two date fields.
    const from = form.elements.from, to = form.elements.to;
    // Check whether a date was changed.
    if (event.target === from || event.target === to) {
      // Wait while a date is half typed, such as the year 0002; it is corrected when the visitor leaves the field.
      if (!event.target.validity.valid) return;
      // When the two dates are too close or swapped, keep the changed one and move the other one 12 months away.
      if (to.value < addDays(from.value || from.min, data.fixed.shortest_range_days)) (event.target === from ? to : from).value = addDays(event.target.value, (event.target === from ? 7 : -7) * data.fixed.weeks_per_year);
    }
    // Compute and write the page.
    update();
  });
  // Correct a half typed date when the visitor leaves its field.
  form.addEventListener("focusout", (event) => { if (event.target.type === "date" && !event.target.validity.valid) update(); });
  // Update when the page becomes narrow or wide, for example when a phone is turned, so the chart fits again.
  window.matchMedia("(max-width: 720px)").addEventListener("change", update);
  // Update after the reset button has restored the defaults.
  form.addEventListener("reset", () => setTimeout(update, 0));
  // Write the page for the first time.
  update();
}

// Start the page once it is loaded, when running in a browser.
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", start);


// -----------------------------------------------------------------------------
// 8. Command-line check used by the tests
// -----------------------------------------------------------------------------

// Run the check only when this file is started with node.
if (typeof module !== "undefined" && require.main === module) {
  // Read the data file named on the command line.
  const data = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
  // Use the default settings, optionally with other viruses (names joined with commas), another severity and another date range.
  const settings = { ...data.defaults, virus: process.argv[3] || data.defaults.virus, severity: Number(process.argv[4] || data.defaults.severity), from: process.argv[5] || data.defaults.from, to: process.argv[6] || data.defaults.to };
  // Run every method on every signal.
  const entries = compareMethods(data, settings, makeCalibrationSeries(data.fixed));
  // Keep what the tests compare: baseline weeks, level, noise, threshold, alarm weeks, delays and false alarms.
  const results = entries.map((entry) => ({ method: entry.method, signal: entry.signal, baseline_first: entry.result.baseline.first.label, baseline_mean: entry.result.baseline.baselineMean, noise_sd: entry.result.baseline.noiseSd, threshold: entry.result.threshold, alarm_weeks: entry.result.alarms.map((alarm) => alarm.first.label), delays: entry.delays, false_alarms: entry.falseAlarms }));
  // Print them as JSON.
  console.log(JSON.stringify(results));
}
