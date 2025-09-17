const DEFAULT_SETTINGS = { mode: "ISO" };
const WEEKS_BEFORE = 10;
const WEEKS_AFTER = 10;

// Storage helpers
function getSettings() {
  return new Promise((resolve) => {
    chrome.storage.sync.get(DEFAULT_SETTINGS, (items) => resolve(items));
  });
}
function setSettings(items) {
  return new Promise((resolve) => chrome.storage.sync.set(items, () => resolve()));
}

document.addEventListener("DOMContentLoaded", async () => {
  const modeSelect = document.getElementById("modeSelect");
  const currentWeekEl = document.getElementById("currentWeek");
  const weeksList = document.getElementById("weeksList");
  const modeLabel = document.getElementById("modeLabel");
  const rangeLabel = document.getElementById("rangeLabel");
  const minus = document.getElementById("minus");
  const plus = document.getElementById("plus");

  const settings = await getSettings();
  modeSelect.value = settings.mode;

  let offset = 0; // how many weeks away from today (for list viewport)

  function updateUI() {
    modeLabel.textContent = settings.mode;
    const now = new Date();
    const info = getWeekInfo(now, settings.mode);
    currentWeekEl.textContent = info.week;

    const startIdx = -WEEKS_BEFORE + offset;
    const endIdx = WEEKS_AFTER + offset;
    rangeLabel.textContent = `Showing weeks ${startIdx}…+${endIdx} around today`;

    const weeks = [];
    for (let i = startIdx; i <= endIdx; i++) {
      weeks.push(weekByOffset(now, i, settings.mode));
    }
    weeksList.innerHTML = "";
    weeks.forEach((w) => {
      const li = document.createElement("li");
      const num = document.createElement("div");
      num.className = "week-num";
      num.textContent = `W${w.week}`;
      const dates = document.createElement("div");
      dates.className = "dates";
      dates.innerHTML = `${fmtDate(w.start)} — ${fmtDate(w.end)} <span class="small">(${w.year})</span>`;
      if (w.isCurrent) li.classList.add("highlight");
      li.appendChild(num);
      li.appendChild(dates);
      weeksList.appendChild(li);
    });
  }

  modeSelect.addEventListener("change", async () => {
    settings.mode = modeSelect.value;
    await setSettings({ mode: settings.mode });
    updateUI();
  });

  minus.addEventListener("click", () => { offset -= (WEEKS_BEFORE + WEEKS_AFTER + 1); updateUI(); });
  plus.addEventListener("click", () => { offset += (WEEKS_BEFORE + WEEKS_AFTER + 1); updateUI(); });

  updateUI();
});

function pad(n){return String(n).padStart(2,"0");}
function fmtDate(d){return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;}

function getWeekInfo(date, mode="ISO"){
  if (mode === "ISO") return getISOWeekInfo(date);
  return getUSWeekInfo(date);
}

// ISO helpers
function getISOWeekInfo(date) {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  // Thursday of this week
  d.setUTCDate(d.getUTCDate() + 4 - (d.getUTCDay() || 7));
  const year = d.getUTCFullYear();
  const yearStart = new Date(Date.UTC(year, 0, 1));
  const week = Math.ceil((((d - yearStart) / 86400000) + 1) / 7);
  // Monday .. Sunday
  const monday = new Date(d);
  monday.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  const sunday = new Date(monday);
  sunday.setUTCDate(monday.getUTCDate() + 6);
  // Back to local time objects
  return {
    week,
    year,
    start: new Date(monday.getUTCFullYear(), monday.getUTCMonth(), monday.getUTCDate()),
    end: new Date(sunday.getUTCFullYear(), sunday.getUTCMonth(), sunday.getUTCDate())
  };
}

// US helpers
function getUSWeekInfo(date) {
  const year = date.getFullYear();
  const jan1 = new Date(year, 0, 1);
  const dayOfYear = Math.floor((date - new Date(year, 0, 1)) / 86400000) + 1;
  const jan1Weekday = jan1.getDay(); // 0 Sun .. 6 Sat
  const week = Math.floor((dayOfYear + jan1Weekday) / 7) + 1;
  // Sunday..Saturday
  const start = new Date(date);
  start.setDate(date.getDate() - start.getDay());
  const end = new Date(start);
  end.setDate(start.getDate() + 6);
  return { week, year, start, end };
}

// Jump i weeks from date and get that week's info
function weekByOffset(baseDate, offsetWeeks, mode) {
  const d = new Date(baseDate);
  d.setDate(d.getDate() + offsetWeeks * 7);
  const info = getWeekInfo(d, mode);
  const cur = getWeekInfo(baseDate, mode);
  const isCurrent = (info.week === cur.week) && (info.year === cur.year);
  return { ...info, isCurrent };
}