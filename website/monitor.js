// =============================================================================
// Website: displaying the outbreak detector
// -----------------------------------------------------------------------------
// What this file does:
//   Shows the results that site_data.py computed with the functions of iteration 2.
//   It looks up the result of the chosen settings and writes the key figures, the
//   chart, the comparison and the prediction table. It holds no detector, no
//   calibration and no threshold of its own.
//
// Agenda:
//   1. Colours
//   2. Dates and texts
//   3. Looking up the data
//   4. Drawing the chart
//   5. Writing the page
//   6. Starting the page
//
// How to use:
//   build_site.py writes this file into website/public/index.html.
// =============================================================================


// -----------------------------------------------------------------------------
// 1. Colours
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
// 2. Dates and texts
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


// Define a function that writes a delay with its sign.
function readableDelay(delay) {
  // Round to one decimal, which only an average needs.
  const rounded = Math.round(delay * 10) / 10;
  // Write a plus or a minus in front, except for zero.
  return (rounded > 0 ? "+" : rounded < 0 ? "−" : "") + Math.abs(rounded);
}


// -----------------------------------------------------------------------------
// 3. Looking up the data
// -----------------------------------------------------------------------------

// Define a function that finds the result of one setting.
function findResult(data, settings, signal, method) {
  // Build the name of the setting in the same way as site_data.py and look it up.
  return data.viruses[settings.virus].results[`${signal}|${method}|${settings.severity}|${settings.arl0_weeks}`];
}


// Define a function that turns rows of [day, value] into named values.
function namedWeeks(rows) {
  // Leave out zero, which cannot be drawn on a log axis, and name both values.
  return rows.filter(([day, value]) => value > 0).map(([day, value]) => ({ weekEnd: day, value: value }));
}


// Define a function that turns the predicted rows of [day, low, high] into named values.
function predictedWeeks(rows) {
  // Name the three values of every week.
  return rows.map(([day, low, high]) => ({ weekEnd: day, low: low, high: high }));
}


// Define a function that lists the alarm threshold of every shown week.
function thresholdWeeks(result, days) {
  // Use the weekly thresholds of the jump rule as they are.
  if (result.thresholds.length > 1) return namedWeeks(result.thresholds);
  // Start an empty list for a detector with one threshold.
  const weeks = [];
  // Give every day the same threshold.
  for (const day of days) weeks.push({ weekEnd: day, value: result.thresholds[0][1] });
  // Return the weeks.
  return weeks;
}


// Define a function that collects everything the chart shows.
function makeView(data, settings) {
  // Take the data of the chosen virus.
  const virus = data.viruses[settings.virus];
  // Take the result of the chosen settings.
  const result = findResult(data, settings, settings.signal, settings.method);
  // Take the actual outbreaks.
  const outbreaks = virus.outbreaks[settings.severity];
  // Find the first week of data and the last predicted week.
  const first = virus.wastewater[0][0], last = virus.wastewater_prediction[virus.wastewater_prediction.length - 1][0];
  // Start the view with both days and the width of the page.
  const view = { from: first, to: last, pageWidth: document.getElementById("chart").clientWidth };
  // Add the weekly wastewater values.
  view.wastewater = namedWeeks(virus.wastewater);
  // Add the weekly cases.
  view.cases = namedWeeks(virus.cases);
  // Add the prediction of the wastewater.
  view.wastewaterPrediction = predictedWeeks(virus.wastewater_prediction);
  // Add the prediction of the cases.
  view.casesPrediction = predictedWeeks(virus.cases_prediction);
  // Start an empty set for the days that are shown.
  const days = new Set();
  // Go through all weekly values.
  for (const weeks of [view.wastewater, view.cases, view.wastewaterPrediction, view.casesPrediction]) {
    // Add every day once.
    for (const week of weeks) days.add(week.weekEnd);
  }
  // Add the days in order.
  view.days = [...days].sort();
  // Add the alarm threshold.
  view.threshold = thresholdWeeks(result, view.days);
  // Remember whether the alarm uses the cases, which have their own axis.
  view.alarmUsesCases = settings.signal === "Reported cases";
  // Add the baseline weeks and the normal level.
  view.baseline = { first: virus.baseline[0], last: virus.baseline[1], level: result.baseline_level };
  // Start an empty list for the alarms.
  view.alarms = [];
  // Go through the alarms.
  for (const [day, value, weekNumber] of result.alarms) {
    // Name the day, the value and the week number.
    view.alarms.push({ weekEnd: day, value: value, weekNumber: weekNumber });
  }
  // Start an empty list for the outbreaks.
  view.outbreaks = [];
  // Go through the outbreaks.
  for (const [first, last] of outbreaks.periods) view.outbreaks.push({ first: first, last: last });
  // Add the number of cases that counts as an outbreak.
  view.outbreakLimit = outbreaks.limit;
  // Describe the chart for screen readers.
  view.ariaLabel = `Line chart of ${virus.short_name} from ${readableDate(first)} to ${readableDate(last)}: virus in wastewater on the left axis, reported cases per 100,000 people on the right axis, with the alarm threshold, the alarms, the outbreaks and the prediction.`;
  // Return the view.
  return view;
}


// -----------------------------------------------------------------------------
// 4. Drawing the chart
// -----------------------------------------------------------------------------

// Define a function that writes the months and the years below a chart.
function monthAxis(x, height, bottom, left, right, from, to) {
  // Start the list of SVG parts.
  const parts = [];
  // Measure the width of a month.
  const monthWidth = 30.4 * (x(addDays(from, 1)) - x(from));
  // Start with the month of the first day.
  let month = `${from.slice(0, 7)}-01`;
  // Go through the shown months.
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
  // Go through the shown years.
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
  // Define an area over the full height between two dates, cut off at the edges of the chart.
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
  // Draw the level of the baseline as a line through the whole chart.
  parts.push(`<line x1="${left}" x2="${width - right}" y1="${alarmAxis.position(view.baseline.level)}" y2="${alarmAxis.position(view.baseline.level)}" stroke="${BASELINE_LEVEL_COLOUR}" stroke-width="1.5"/>`);
  // Check whether two alarms are too close for the word "week".
  const isCrowded = view.alarms.some((alarm, index) => index > 0 && x(alarm.weekEnd) - x(view.alarms[index - 1].weekEnd) < 84);
  // Remember where the last label was written.
  let lastLabel = -Infinity;
  // Go through the alarms.
  for (const alarm of view.alarms) {
    // Draw a red vertical line in the week of the alarm.
    parts.push(`<line x1="${x(alarm.weekEnd)}" x2="${x(alarm.weekEnd)}" y1="${top - 8}" y2="${height - bottom}" stroke="${ALARM_COLOUR}" stroke-width="1.5"/>`);
    // Mark the value that raised the alarm.
    parts.push(`<circle cx="${x(alarm.weekEnd)}" cy="${alarmAxis.position(alarm.value)}" r="5" fill="${ALARM_COLOUR}" stroke="#ffffff" stroke-width="2"/>`);
    // Leave out the label when it would cover the one before; the week still appears under the pointer.
    if (x(alarm.weekEnd) - lastLabel < 40) continue;
    // Remember its place.
    lastLabel = x(alarm.weekEnd);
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
  // Take the days that are shown.
  const days = view.days;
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
// 5. Writing the page
// -----------------------------------------------------------------------------

// Define a function that fills every element marked with data-field="name" with its text.
function fillFields(fields) {
  // Go through the fields.
  for (const [name, text] of Object.entries(fields)) {
    // Go through every element with this field name.
    for (const element of document.querySelectorAll(`[data-field="${name}"]`)) element.innerHTML = text;
  }
}


// Define a function that writes the four key figures; they always show the newest data.
function fillFigures(data, settings) {
  // Take the data of the chosen virus.
  const virus = data.viruses[settings.virus];
  // Take the result of the chosen settings.
  const result = findResult(data, settings, settings.signal, settings.method);
  // Take the newest number of reported cases.
  const cases = virus.cases[virus.cases.length - 1][1];
  // Take the publication day of the signal the alarm uses.
  const published = settings.signal === "Reported cases" ? virus.published_cases : virus.published_wastewater;
  // List the text, the symbol and the style of every situation.
  const situations = {
    // Nothing is going on.
    normal: ["Normal situation", "&#9679;", "figure-quiet"],
    // There is an alarm, but not many cases yet.
    upcoming: ["Upcoming outbreak", "&#9670;", "figure-upcoming"],
    // The cases have reached the outbreak level.
    current: ["Current outbreak", "&#9650;", "figure-alarm"],
  };
  // Take the texts of the situation now.
  const [name, icon, style] = situations[result.status];
  // Colour the box.
  document.getElementById("status-figure").className = `figure ${style}`;
  // Write all four boxes.
  fillFields({
    // Name the first box.
    cases_label: `${virus.short_name} cases now`,
    // Write the cases, with one decimal when there are few.
    cases_value: `${cases < 10 ? cases.toFixed(1) : Math.round(cases)} <span class="figure-unit">per 100,000</span>`,
    // Write the age of the data.
    updated_value: daysAgoText(published),
    // Name the third box.
    status_label: `${virus.short_name} status now`,
    // Write the situation.
    status_value: `<span class="figure-icon" aria-hidden="true">${icon}</span> ${name}`,
    // Name the last box.
    level_label: `${virus.short_name} level now`,
    // Write the newest value as a multiple of the alarm threshold.
    level_now: `${readableLevel(result.level_now)} <span class="figure-unit">threshold</span>`,
  });
}


// Define a function that computes the three indicators of one method and signal.
function indicators(result) {
  // Start with no missed outbreak and empty lists for the delays and the alarm days.
  let nMissed = 0;
  // Collect the delays and the days of the right alarms.
  const delays = [], days = [];
  // Go through the outbreaks.
  for (const [day, label, delay] of result.delays) {
    // Count a missed outbreak and go on.
    if (delay === null) { nMissed += 1; continue; }
    // Keep the delay.
    delays.push(delay);
    // Count the weeks of the delay from the outbreak start to get the day of the alarm.
    days.push(new Date(Date.parse(day) + delay * 7 * 86400000).toISOString().slice(0, 10));
  }
  // Count the false alarms.
  const nFalse = result.false_alarms.length;
  // Define the average of a list; an empty list counts as infinitely late.
  const average = (list) => list.length > 0 ? list.reduce((sum, value) => sum + value, 0) / list.length : Infinity;
  // Compute the share of right alarms among right alarms, missed outbreaks and false alarms.
  const accuracy = delays.length > 0 ? delays.length / (delays.length + nMissed + nFalse) : 0;
  // Return the indicators and the numbers for the table.
  return { accuracy, distance: average(delays.map(Math.abs)), delay: average(delays), days, nMissed, nFalse };
}


// Define a function that compares two combinations like the summary of iteration 2; a negative result means that the first one is better.
function compareIndicators(a, b) {
  // More right alarms are better.
  if (a.accuracy !== b.accuracy) return b.accuracy - a.accuracy;
  // Then the alarm closer to the outbreak start is better.
  if (a.distance !== b.distance) return a.distance - b.distance;
  // Then the earlier alarm is better.
  return a.delay === b.delay ? 0 : a.delay - b.delay;
}


// Define a function that writes the three cells of one method and signal.
function comparisonCells(values, isChosen) {
  // Mark the chosen method and signal.
  const mark = isChosen ? ' class="chosen"' : "";
  // Write the days of the alarms, or a dash when there is none.
  const days = values.days.length > 0 ? values.days.map(readableDate).join("<br>") : "–";
  // Write the average delay, or a dash when no outbreak was found.
  const delay = values.days.length > 0 ? readableDelay(values.delay) : "–";
  // Add the number of missed outbreaks.
  const missed = values.nMissed > 0 ? ` <span class="note">(${values.nMissed} missed)</span>` : "";
  // Return the cells.
  return `<td${mark}>${days}</td><td${mark}>${delay}${missed}</td><td${mark}>${values.nFalse}</td>`;
}


// Define a function that writes the comparison of all methods and signals.
function fillComparison(data, settings) {
  // Start the two header lines.
  let signals = "", columns = "";
  // Go through the signals.
  for (const signal of data.signals) {
    // Name the signal above its three columns.
    signals += `<th colspan="3">${signal}</th>`;
    // Name the three columns.
    columns += "<th>Alarm</th><th>Delay (weeks)</th><th>False alarms</th>";
  }
  // Start the lines of the table and the list of all combinations.
  let lines = "";
  // Collect the indicators of every combination.
  const combinations = [];
  // Go through the methods.
  for (const method of data.methods) {
    // Start the line with the name of the method.
    lines += `<tr><td>${method}</td>`;
    // Go through the signals.
    for (const signal of data.signals) {
      // Compute the indicators.
      const values = indicators(findResult(data, settings, signal, method));
      // Keep them with their name.
      combinations.push({ name: `${method} on ${signal.toLowerCase()}`, values });
      // Add the cells and mark the chosen setting.
      lines += comparisonCells(values, method === settings.method && signal === settings.signal);
    }
    // End the line.
    lines += "</tr>";
  }
  // Put the best combination first.
  combinations.sort((a, b) => compareIndicators(a.values, b.values));
  // Keep every combination that is as good as the first one and has found an outbreak.
  const best = combinations.filter((one) => one.values.accuracy > 0 && compareIndicators(one.values, combinations[0].values) === 0);
  // Write the best combinations, or nothing when no outbreak was found.
  const text = best.length > 0 ? `Best for ${data.viruses[settings.virus].short_name}: ${best.map((one) => one.name).join(", ")}` : "";
  // Write the table and the best combinations.
  fillFields({ comparison_head: `<tr><th rowspan="2">Method</th>${signals}</tr><tr>${columns}</tr>`, comparison_rows: lines, comparison_best: text });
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


// Define a function that shows the page for the chosen settings.
function render(data, settings) {
  // Write the key figures.
  fillFigures(data, settings);
  // Write the publication day of the wastewater.
  fillFields({ published_wastewater: readableDate(data.viruses[settings.virus].published_wastewater) });
  // Write the publication day of the cases of every virus.
  for (const virus of Object.values(data.viruses)) fillFields({ [`published_${virus.short_name}`]: readableDate(virus.published_cases) });
  // Show the note when a setting differs from the ones evaluated in iteration 2.
  document.getElementById("custom-note").hidden = ["severity", "arl0_weeks"].every((name) => settings[name] === data.defaults[name]);
  // Write the comparison.
  fillComparison(data, settings);
  // Collect everything the chart shows.
  const view = makeView(data, settings);
  // Draw the chart.
  showChart(view);
  // Write the prediction table.
  fillPrediction(view, settings);
}


// -----------------------------------------------------------------------------
// 6. Starting the page
// -----------------------------------------------------------------------------

// Define a function that reads the settings from the sentence.
function readSettings(form, data) {
  // Start an empty set of settings.
  const settings = {};
  // Read every list by its name.
  for (const name of Object.keys(data.defaults)) settings[name] = form.elements[name].value;
  // Return the settings.
  return settings;
}


// Define a function that takes over the settings in the address of the page, so a view can be shared as a link.
function readAddress(form) {
  // Go through the settings in the address.
  for (const [name, value] of new URLSearchParams(window.location.search)) {
    // Find the field with this name.
    const field = form.elements[name];
    // Skip names that are not a setting.
    if (!field || !field.matches("select")) continue;
    // Skip values that a list does not offer.
    if (field.options && ![...field.options].some((option) => option.value === value)) continue;
    // Set the field.
    field.value = value;
  }
}


// Define a function that keeps the changed settings in the address of the page.
function writeAddress(settings, defaults) {
  // Start with an empty address.
  const query = new URLSearchParams();
  // Go through the settings.
  for (const name of Object.keys(settings)) {
    // Keep only the ones that were changed.
    if (settings[name] !== defaults[name]) query.set(name, settings[name]);
  }
  // Write the address without loading the page again.
  window.history.replaceState(null, "", query.toString() ? `?${query}` : window.location.pathname);
}


// Define a function that starts the page.
function start() {
  // Read the data written by build_site.py.
  const data = JSON.parse(document.getElementById("data").textContent);
  // Find the settings sentence.
  const form = document.getElementById("settings");
  // Define what happens after every change.
  const update = () => {
    // Read the settings.
    const settings = readSettings(form, data);
    // Keep them in the address.
    writeAddress(settings, data.defaults);
    // Show the page.
    render(data, settings);
  };
  // Take over the settings of a shared link.
  readAddress(form);
  // Update the page when a list changes.
  form.addEventListener("change", update);
  // Update the page after a reset, once the browser has restored the fields.
  form.addEventListener("reset", () => setTimeout(update, 0));
  // Draw the chart again when the page changes between phone and desktop width.
  window.matchMedia("(max-width: 720px)").addEventListener("change", update);
  // Show the page for the first time.
  update();
}

// Start when the page is ready.
document.addEventListener("DOMContentLoaded", start);
