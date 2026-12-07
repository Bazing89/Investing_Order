export type CsvCell = string | number | boolean | null | undefined;
export type CsvRow = readonly CsvCell[];

// Text starting with these is run as a formula by Excel, Sheets and LibreOffice, even after
// leading spaces, and the fullwidth forms (＝＋－＠) too. A leading tab or carriage return is also guarded.
const FORMULA_START = /^(?:[\t\r]|\s*[=+\-@\uFF1D\uFF0B\uFF0D\uFF20])/;

function cell(value: CsvCell): string {
  if (value === null || value === undefined) return "";
  // Numbers and booleans are written as is so "-5" stays a number; only text can carry a formula.
  let text = typeof value === "string" ? value : String(value);
  if (typeof value === "string" && FORMULA_START.test(text)) text = "'" + text;
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** Builds RFC 4180 CSV: CRLF between records, fields with commas, quotes or line breaks quoted. */
export function toCsv(rows: readonly CsvRow[]): string {
  return rows.map(row => row.map(cell).join(",")).join("\r\n");
}

/** Saves rows as a .csv file through a temporary download link. */
export function downloadCsv(filename: string, rows: readonly CsvRow[]): void {
  // The byte order mark makes Excel read the file as UTF-8.
  const blob = new Blob(["﻿" + toCsv(rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename.toLowerCase().endsWith(".csv") ? filename : `${filename}.csv`;
  link.style.display = "none";
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Revoke after the click has been handled so the download is not cancelled.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
