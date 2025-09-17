// service_worker.js (MV3)
// Keeps the badge's week number up-to-date using chrome.alarms.

// placeholder to indicate module; not loading external scripts

// Default settings
const DEFAULT_SETTINGS = {
  mode: "ISO" // "ISO" or "US"
};

async function getSettings() {
  return new Promise((resolve) => {
    chrome.storage.sync.get(DEFAULT_SETTINGS, (items) => resolve(items));
  });
}

// Compute week number based on settings
function getWeekInfo(date, mode = "ISO") {
  if (mode === "ISO") {
    return getISOWeekInfo(date);
  } else {
    return getUSWeekInfo(date);
  }
}

// ISO week number + year + start/end dates (Mon-Sun)
function getISOWeekInfo(date) {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  // Thursday in current week decides the year.
  d.setUTCDate(d.getUTCDate() + 4 - (d.getUTCDay() || 7));
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  const weekNo = Math.ceil((((d - yearStart) / 86400000) + 1) / 7);
  // Find Monday of this week
  const monday = new Date(d);
  monday.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7)); // go back to Monday
  const sunday = new Date(monday);
  sunday.setUTCDate(monday.getUTCDate() + 6);
  return {
    week: weekNo,
    year: d.getUTCFullYear(),
    start: monday,
    end: sunday,
    mode: "ISO"
  };
}

// US week number (weeks start Sunday; week 1 contains Jan 1).
// Start/end dates (Sun-Sat)
function getUSWeekInfo(date) {
  const year = date.getFullYear();
  const jan1 = new Date(year, 0, 1);
  const dayOfYear = Math.floor((date - new Date(year, 0, 1)) / 86400000) + 1;
  const jan1Weekday = jan1.getDay(); // 0=Sun..6=Sat

  // Week number calculation: week 1 contains Jan 1, and weeks start on Sunday.
  // Week index starting at 1:
  const week = Math.floor((dayOfYear + jan1Weekday) / 7) + 1;

  // Find start of this week (Sunday)
  const start = new Date(date);
  start.setDate(date.getDate() - start.getDay()); // back to Sunday
  const end = new Date(start);
  end.setDate(start.getDate() + 6); // Saturday

  return {
    week,
    year,
    start,
    end,
    mode: "US"
  };
}

async function updateBadge() {
  const settings = await getSettings();
  const now = new Date();
  const info = getWeekInfo(now, settings.mode);
  const text = String(info.week);
  chrome.action.setBadgeText({ text });
  chrome.action.setBadgeBackgroundColor({ color: "#4b6bfb" }); // calm blue
  chrome.action.setTitle({
    title: `${settings.mode} Week ${info.week} (${fmtDate(info.start)} - ${fmtDate(info.end)})`
  });
}

function pad(n) { return String(n).padStart(2, "0"); }
function fmtDate(d) {
  return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;
}

// Create an alarm to refresh at the top of each minute (lightweight).
chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create("tick", { periodInMinutes: 1 });
  updateBadge();
});
chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create("tick", { periodInMinutes: 1 });
  updateBadge();
});
chrome.alarms.onAlarm.addListener((a) => {
  if (a.name === "tick") updateBadge();
});
// Also update when storage changes (user flips ISO/US)
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "sync" && (changes.mode)) {
    updateBadge();
  }
});