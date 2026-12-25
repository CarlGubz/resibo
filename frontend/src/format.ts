// Months are text like "2026-12", the same as in the API.

export function monthOf(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

function parseMonth(month: string): [year: number, month: number] {
  const [year = 0, number = 1] = month.split("-").map(Number);
  return [year, number];
}

export function shiftMonth(month: string, by: number): string {
  const [year, number] = parseMonth(month);
  return monthOf(new Date(year, number - 1 + by, 1));
}

export function monthName(month: string): string {
  const [year, number] = parseMonth(month);
  return new Date(year, number - 1, 1).toLocaleDateString("en", { month: "long", year: "numeric" });
}

export function shortDate(isoDate: string): string {
  // Adding a time makes the browser read this as a local day, not midnight in London.
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString("en", { month: "short", day: "numeric" });
}

export function money(amount: string, currency: string): string {
  return new Intl.NumberFormat("en", { style: "currency", currency, currencyDisplay: "narrowSymbol" })
    .format(Number(amount));
}

export function capitalize(word: string): string {
  return word.charAt(0).toUpperCase() + word.slice(1);
}

/** The time between two moments: "0.4 s", "12 s", "3 min" or "5 h". */
export function elapsed(from: string, to: string): string {
  const seconds = Math.max(0, (Date.parse(to) - Date.parse(from)) / 1000);
  if (seconds < 10) return `${seconds.toFixed(1)} s`;
  if (seconds < 90) return `${Math.round(seconds)} s`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} min`;
  return `${Math.round(seconds / 3600)} h`;
}
