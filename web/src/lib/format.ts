import type { Range } from '../types';

/**
 * Format helpers enforcing the honesty rules from ENGINEERING_STANDARDS §2 and
 * phase-4-frontend.md + user spec:
 * - NEVER render a bare point number for energy/CO2 — always mid + range.
 * - Format big numbers: T tokens; kg or t CO2.
 * - Surface modeled_traffic_fraction.
 */

// Display locale follows the selected UI language so separators read naturally for
// each audience (en/zh: 1,234.5 ; de: 1.234,5 for the German/EU ESG audience).
// Pinned per-language (not browser-derived) so every number on the page — KPIs,
// ranges, the table, equivalents — uses one consistent thousands/decimal style.
const LOCALE_BY_LANG: Record<string, string> = {
  en: 'en-US',
  zh: 'zh-CN',
  de: 'de-DE',
};

let displayLocale = LOCALE_BY_LANG.en;

/** Set the active display locale from the UI language. App calls this once per render. */
export function setDisplayLocale(lang: string): void {
  displayLocale = LOCALE_BY_LANG[lang] ?? LOCALE_BY_LANG.en;
}

/** Format a number in the active display locale. */
export function nf(value: number, opts?: Intl.NumberFormatOptions): string {
  return value.toLocaleString(displayLocale, opts);
}

export function formatSignificant(value: number, digits = 2): string {
  return nf(value, { maximumSignificantDigits: digits });
}

/**
 * Format a token-weighted measured share for badges/banners. Small non-zero
 * shares must not round down to a misleading "0%".
 */
export function formatMeasuredShare(fraction: number): string {
  const pct = fraction * 100;
  if (pct > 0 && pct < 1) return '<1%';
  return `${nf(pct, { maximumFractionDigits: 0 })}%`;
}

export interface SignificantRangeParts {
  low: string;
  high: string;
  range: string;
  mid: string;
  unit: string;
}

function significantRangeParts(
  r: Range,
  unitThreshold: number,
  largeUnit: string,
  smallUnit: string,
  endpointDigits: number,
  midDigits: number,
): SignificantRangeParts {
  const useLarge = r.mid >= unitThreshold;
  const scale = useLarge ? unitThreshold : 1;
  const unit = useLarge ? largeUnit : smallUnit;
  const low = formatSignificant(r.low / scale, endpointDigits);
  const high = formatSignificant(r.high / scale, endpointDigits);
  const mid = formatSignificant(r.mid / scale, midDigits);
  return { low, high, range: `${low} – ${high}`, mid, unit };
}

/** CO₂ range endpoints at most 3 sig. digits, middle at most 2. */
export function formatCO2RangeSignificant(
  r: Range,
  endpointDigits = 3,
  midDigits = 2,
): SignificantRangeParts {
  return significantRangeParts(r, 1000, 't', 'kg', endpointDigits, midDigits);
}

/** Water range endpoints at most 3 sig. digits, middle at most 2. */
export function formatWaterRangeSignificant(
  r: Range,
  endpointDigits = 3,
  midDigits = 2,
): SignificantRangeParts {
  return significantRangeParts(r, 1000, 'kL', 'L', endpointDigits, midDigits);
}

export function formatTokens(n: number): string {
  if (n >= 1e12) return nf(n / 1e12, { maximumFractionDigits: 1 }) + ' T';
  if (n >= 1e9) return nf(n / 1e9, { maximumFractionDigits: 1 }) + ' B';
  return nf(n);
}

/** Structured CO₂ range parts (single source of the kg↔t unit threshold). */
export function formatCO2Parts(r: Range): { mid: string; range: string; unit: string } {
  // Use tonnes when mid >= 1000 kg, else kg. mid and range always share one unit.
  const useTonnes = r.mid >= 1000;
  const scale = useTonnes ? 1000 : 1;
  const unit = useTonnes ? 't' : 'kg';
  const fmt = (v: number) =>
    nf(v / scale, { minimumFractionDigits: 0, maximumFractionDigits: 0 });
  return { mid: fmt(r.mid), range: `${fmt(r.low)}–${fmt(r.high)}`, unit };
}

/** Structured water range parts (single source of the L↔kL unit threshold). */
export function formatWaterParts(r: Range): { mid: string; range: string; unit: string } {
  // Use kL when mid >= 1000 L, else L. mid and range always share one unit.
  const useKL = r.mid >= 1000;
  const scale = useKL ? 1000 : 1;
  const unit = useKL ? 'kL' : 'L';
  const fmt = (v: number) =>
    nf(v / scale, { minimumFractionDigits: 0, maximumFractionDigits: 0 });
  return { mid: fmt(r.mid), range: `${fmt(r.low)}–${fmt(r.high)}`, unit };
}

/**
 * Column-consistent units. In a table every row must share ONE unit, otherwise
 * a column shows a mix of "t" and "kg" (or "kL" and "L") and the header label
 * contradicts most cells. These helpers pick a single unit for the whole column
 * from its largest value, then format each row in that unit. Decimals adapt to
 * the row magnitude so small values stay legible (no false-precision "0 t").
 */
export function pickCO2Unit(ranges: Range[]): 't' | 'kg' {
  const max = ranges.reduce((m, r) => Math.max(m, r.high, r.mid), 0);
  return max >= 1000 ? 't' : 'kg';
}

export function formatCO2InUnit(r: Range, unit: 't' | 'kg'): { mid: string; range: string } {
  const scale = unit === 't' ? 1000 : 1;
  const scaledMid = r.mid / scale;
  const dec = unit === 'kg' ? 0 : scaledMid < 1 ? 2 : scaledMid < 10 ? 1 : 0;
  const fmt = (v: number) => nf(v / scale, { minimumFractionDigits: dec, maximumFractionDigits: dec });
  return { mid: fmt(r.mid), range: `${fmt(r.low)}–${fmt(r.high)}` };
}

export function pickWaterUnit(ranges: Range[]): 'kL' | 'L' {
  const max = ranges.reduce((m, r) => Math.max(m, r.high, r.mid), 0);
  return max >= 1000 ? 'kL' : 'L';
}

export function formatWaterInUnit(r: Range, unit: 'kL' | 'L'): { mid: string; range: string } {
  const scale = unit === 'kL' ? 1000 : 1;
  const scaledMid = r.mid / scale;
  const dec = unit === 'L' ? 0 : scaledMid < 1 ? 2 : scaledMid < 10 ? 1 : 0;
  const fmt = (v: number) => nf(v / scale, { minimumFractionDigits: dec, maximumFractionDigits: dec });
  return { mid: fmt(r.mid), range: `${fmt(r.low)}–${fmt(r.high)}` };
}

export function formatCO2Range(r: Range): string {
  const { mid, range, unit } = formatCO2Parts(r);
  return `${mid} ${unit} (${range} ${unit})`;
}

export function formatWaterRange(r: Range | undefined): string {
  if (!r) return "N/A";
  const { mid, range, unit } = formatWaterParts(r);
  return `${mid} ${unit} (${range} ${unit})`;
}

/**
 * CO₂ per 1 000 output tokens (kg CO2 mid / est_output_tokens * 1000)
 * Returned in grams for human scale (typical values << 1 kg).
 */
export function co2Per1kOutputTokens(model: { co2_kg: Range; est_output_tokens: number }): number {
  if (!model.est_output_tokens || model.est_output_tokens <= 0) return 0;
  const kgPer1k = (model.co2_kg.mid / model.est_output_tokens) * 1000;
  return kgPer1k * 1000; // grams
}

export function formatCO2Per1kG(g: number): string {
  // Show 2 decimals for g/1k ; very small values possible.
  return nf(g, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' g CO₂ / 1k output tokens';
}

/** Short form for table cells (unit context comes from the column header). */
export function formatCO2Per1kGShort(g: number): string {
  return nf(g, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' g';
}

export function formatModeledFraction(f: number, unmappedFraction: number = 0): string {
  const pct = nf(f * 100, { maximumFractionDigits: 1 });
  let s = `We model ${pct}% of the day's tokens (modeled_traffic_fraction).`;
  if (unmappedFraction > 0) {
    const upct = nf(unmappedFraction * 100, { maximumFractionDigits: 1 });
    s += ` ${upct}% of tracked traffic runs on models without crosswalk entries (unmapped_traffic_fraction) — shown as estimates only.`;
  }
  return s;
}

export function formatDate(d: string): string {
  // data_date like 2026-06-14
  return d;
}
