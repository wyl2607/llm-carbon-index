import type { Model } from '../types';

// Mirrors pipeline/fairness.indistinguishable_tiers: sorted by mid desc, a new
// tier starts as soon as pairwise overlap (max(low) <= min(high)) would break.
export function computeClientTiers(ms: Model[]): string[][] {
  if (!ms.length) return [];
  const sortedByMidDesc = [...ms].sort((x, y) => y.co2_kg.mid - x.co2_kg.mid);
  const tiers: string[][] = [];
  let cur = [sortedByMidDesc[0].slug];
  let maxLow = sortedByMidDesc[0].co2_kg.low;
  let minHigh = sortedByMidDesc[0].co2_kg.high;
  for (const m of sortedByMidDesc.slice(1)) {
    const { low, high } = m.co2_kg;
    if (Math.max(maxLow, low) <= Math.min(minHigh, high)) {
      cur.push(m.slug);
      maxLow = Math.max(maxLow, low);
      minHigh = Math.min(minHigh, high);
    } else {
      tiers.push(cur);
      cur = [m.slug];
      maxLow = low;
      minHigh = high;
    }
  }
  tiers.push(cur);
  return tiers;
}
