import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';
import { WhatIfSimulator } from './WhatIfSimulator';
import { maxMitigationPotentialPct, shiftedCo2Kg } from '../lib/scenario';
import type { LatestData } from '../types';

function loadLatest(): LatestData {
  const __filename = fileURLToPath(import.meta.url);
  const fixturePath = path.resolve(path.dirname(__filename), '../../public/data/latest.json');
  return JSON.parse(fs.readFileSync(fixturePath, 'utf8')) as LatestData;
}

describe('WhatIfSimulator max mitigation consistency', () => {
  it('matches the 100% slider reduction percentage and the computed real-data potential', () => {
    const data = loadLatest();
    const shifted = data.models.reduce((acc, m) => {
      acc.low += shiftedCo2Kg(m.energy_kwh.low, m.pue, m.carbon_intensity_gco2_kwh, 100);
      acc.mid += shiftedCo2Kg(m.energy_kwh.mid, m.pue, m.carbon_intensity_gco2_kwh, 100);
      acc.high += shiftedCo2Kg(m.energy_kwh.high, m.pue, m.carbon_intensity_gco2_kwh, 100);
      return acc;
    }, { low: 0, mid: 0, high: 0 });

    const potential = maxMitigationPotentialPct(data.models, 'location');
    // The published slice changes every daily refresh, so do not pin ~90.6%.
    expect(potential).toBeGreaterThan(0);
    expect(potential).toBeLessThanOrEqual(100);

    render(
      <WhatIfSimulator
        greenShiftPercent={100}
        setGreenShiftPercent={() => {}}
        originalCo2={data.totals.co2_kg}
        simulatedCo2={shifted}
        accountingMethod="location"
        models={data.models}
        lang="en"
      />,
    );

    const whatIfPct = (((data.totals.co2_kg.mid - shifted.mid) / data.totals.co2_kg.mid) * 100).toFixed(1);
    expect(whatIfPct).toBe(potential.toFixed(1));
    expect(screen.getByText(`−${whatIfPct}%`)).toBeInTheDocument();
    expect(screen.getByText(`Max modeled mitigation potential on current slice: ~${potential.toFixed(1)}%`)).toBeInTheDocument();
  });
});
