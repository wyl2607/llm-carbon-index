import { describe, it, expect } from 'vitest';
import { computeClientTiers } from '../lib/tiers';
import type { Model } from '../types';

function makeModel(slug: string, low: number, mid: number, high: number): Model {
  return { slug, co2_kg: { low, mid, high } } as Model;
}

describe('computeClientTiers', () => {
  it('matches the server pairwise-overlap rule when a wide range bridges two disjoint ranges', () => {
    const models = [
      makeModel('a', 500, 1000, 1200),
      makeModel('b', 1, 500, 2000),
      makeModel('c', 10, 100, 120),
    ];
    // Server rule: A and B overlap, C is disjoint from A; B bridges but must not merge all three.
    expect(computeClientTiers(models)).toEqual([['a', 'b'], ['c']]);
  });

  it('produces the same grouping as pipeline/fairness.indistinguishable_tiers on fixed data', () => {
    const models = [
      makeModel('m1', 100, 300, 900),
      makeModel('m2', 50, 200, 250),
      makeModel('m3', 240, 260, 280),
      makeModel('m4', 1000, 1200, 1500),
      makeModel('m5', 1100, 1300, 2000),
    ];
    const serverRule = (ms: Model[]) => {
      const sorted = [...ms].sort((x, y) => y.co2_kg.mid - x.co2_kg.mid);
      const tiers: string[][] = [];
      let cur = [sorted[0].slug];
      let maxLow = sorted[0].co2_kg.low;
      let minHigh = sorted[0].co2_kg.high;
      for (const m of sorted.slice(1)) {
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
    };
    expect(computeClientTiers(models)).toEqual(serverRule(models));
    expect(computeClientTiers(models)).toHaveLength(2);
  });
});
