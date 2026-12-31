import { describe, it, expect } from 'vitest';
import { shiftedCo2Range, shiftedMarketCo2Range, maxMitigationPotentialPct } from './scenario';
import type { Model } from '../types';

function model(overrides: Partial<Model> = {}): Model {
  return {
    slug: 'm',
    energy_kwh: { low: 100, mid: 1000, high: 2000 },
    pue: 1.25,
    carbon_intensity_gco2_kwh: 400,
    co2_kg: { low: 50, mid: 500, high: 1000 },
    co2_kg_market: { low: 5, mid: 50, high: 100 },
    renewable_match_pct: 100,
    ...overrides,
  } as Model;
}

describe('shiftedMarketCo2Range', () => {
  it('scales co2_kg_market by the same model location scenario / baseline ratio', () => {
    const m = model();
    const r = shiftedMarketCo2Range(m, 50);
    // location ratio at 50% = ((400+50)/2)/400 = 0.5625
    expect(r.low).toBeCloseTo(5 * 0.5625);
    expect(r.mid).toBeCloseTo(50 * 0.5625);
    expect(r.high).toBeCloseTo(100 * 0.5625);
  });

  it('never returns 0 for a 100%-renewable-match provider and never rises with shift', () => {
    const m = model();
    let prev = 0;
    for (const shift of [0, 10, 30, 50, 70, 100]) {
      const r = shiftedMarketCo2Range(m, shift);
      expect(r.low).toBeGreaterThan(0);
      expect(r.mid).toBeGreaterThan(0);
      expect(r.high).toBeGreaterThan(0);
      expect(r.mid).toBeLessThanOrEqual(prev || Infinity);
      prev = r.mid;
    }
  });

  it('does not increase when the grid is already below the green target', () => {
    const m = model({
      carbon_intensity_gco2_kwh: 20,
      co2_kg: { low: 2.5, mid: 25, high: 50 },
    });
    let prev = Infinity;
    for (const shift of [0, 25, 50, 75, 100]) {
      const r = shiftedMarketCo2Range(m, shift);
      expect(r.mid).toBeLessThanOrEqual(prev);
      expect(r.mid).toBeGreaterThan(0);
      prev = r.mid;
    }
  });

  it('falls back to the location range when co2_kg_market is absent', () => {
    const m = model({ co2_kg_market: undefined });
    expect(shiftedMarketCo2Range(m, 40)).toEqual(
      shiftedCo2Range(m.energy_kwh, m.pue, m.carbon_intensity_gco2_kwh, 40),
    );
  });
});

describe('maxMitigationPotentialPct', () => {
  it('uses the 100% shiftedCo2Kg scenario over baseline instead of a constant', () => {
    // baseline 500 kg, 100% green = 1000*1.25*50/1000 = 62.5 kg => 87.5% avoided
    expect(maxMitigationPotentialPct([model()], 'location')).toBeCloseTo(87.5);
  });

  it('uses market baseline and market scenario under market accounting', () => {
    // market baseline 50, 100% ratio 50/400 => shifted 6.25 => 87.5%
    expect(maxMitigationPotentialPct([model()], 'market')).toBeCloseTo(87.5);
  });
});
