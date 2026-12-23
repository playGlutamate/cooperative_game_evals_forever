// What a player did on each day's level. It stays in this browser: launches, the streak and the text to share.
const KEY = "perihelion-daily";
const REPOSITORY = "https://github.com/playGlutamate/cooperative_game_evals_forever";
const ROWS = 6;

// The player's own date, so that a new level comes at their midnight.
export function today(now = new Date()) {
  const two = (n) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

function book() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? {};
  } catch {
    return {}; // Private windows may have no storage. The day can still be played.
  }
}

// { launches: [rings threaded by each], won: { angle, power } or null }
export const load = (date) => book()[date] ?? { launches: [], won: null };

export function keep(date, played) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...book(), [date]: played }));
  } catch { /* As above. */ }
}

// Days won in a row, up to and including `date`.
export function streak(date) {
  const days = book(), [year, month, day] = date.split("-").map(Number);
  let count = 0;
  while (days[today(new Date(year, month - 1, day - count))]?.won) count++;
  return count;
}

export function untilNext(now = new Date()) {
  const midnight = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
  const minutes = Math.ceil((midnight - now) / 60000), hours = Math.floor(minutes / 60);
  return hours ? `${hours} h ${minutes % 60} min` : `${minutes} min`;
}

// On the site a link leads back to this game. A copy on somebody's own computer links to the repository.
export function link(here = location) {
  return ["127.0.0.1", "localhost"].includes(here.hostname) ? REPOSITORY : `${new URL(".", here.href)}#daily`;
}

// Only how many rings each launch threaded, never which ones or how it was aimed.
export function shareText({ number, rings, launches, streak: days = 0, url }) {
  const rows = launches.map((got) => "🟡".repeat(got) + "⚪".repeat(rings - got));
  const shown = rows.length > ROWS ? [`${rows.length - ROWS + 1} more, then`, ...rows.slice(1 - ROWS)] : rows;
  const count = launches.length === 1 ? "1 launch" : `${launches.length} launches`;
  const row = days > 1 ? `, ${days} days in a row` : "";
  return [`Perihelion daily ${number} ☄️ ${count}${row}`, ...shown, `Can you beat it? ${url}`].join("\n");
}

export async function share(text) {
  const touch = matchMedia("(pointer: coarse)").matches;
  if (touch && navigator.share) {
    try {
      await navigator.share({ text });
      return "Shared.";
    } catch (error) {
      if (error.name === "AbortError") return "";
    }
  }
  return (await copy(text)) ? "Copied. Paste it into a chat." : "";
}

export async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    prompt("Copy this:", text);
    return false;
  }
}
