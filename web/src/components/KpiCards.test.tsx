import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';
import { KpiCards } from './KpiCards';
import { maxMitigationPotentialPct } from '../lib/scenario';
import type { LatestData, Model, Totals } from '../types';

const totals = {
  total_tokens: 10_000_000,
  uncovered_tokens: 2_000_000,
  co2_kg: { low: 4, mid: 8, high: 12 },
} as Totals;

describe('KpiCards', () => {
  it('shows weighted carbon intensity per 10k modeled tokens', () => {
    render(<KpiCards totals={totals} lang="en" />);
    // 8 kg * 1000 g / 8,000,000 modeled tokens * 10,000 = 10.0
    expect(screen.getByText('10.0')).toBeInTheDocument();
  });

  it('shows substitution potential from the 100% scenario, not a 42% constant', () => {
    const m = {
      slug: 'm',
      energy_kwh: { low: 500, mid: 1000, high: 2000 },
      pue: 1.25,
      carbon_intensity_gco2_kwh: 400,
      co2_kg: { low: 250, mid: 500, high: 1000 },
    } as Model;
    render(<KpiCards totals={totals} lang="en" models={[m]} />);
    expect(screen.getByText('87.5')).toBeInTheDocument();
  });

  it('shows the computed maximum mitigation potential on the real data slice', () => {
    const __filename = fileURLToPath(import.meta.url);
    const fixturePath = path.resolve(path.dirname(__filename), '../../public/data/latest.json');
    const data = JSON.parse(fs.readFileSync(fixturePath, 'utf8')) as LatestData;
    render(<KpiCards totals={data.totals} lang="en" models={data.models} />);
    // latest.json is refreshed daily, so assert the displayed figure matches the
    // shared calculation rather than a percentage pinned to one data day.
    const expected = maxMitigationPotentialPct(data.models, 'location').toFixed(1);
    expect(screen.getByText(expected)).toBeInTheDocument();
  });
});
