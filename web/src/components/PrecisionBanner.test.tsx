/**
 * Phase 6F component test:
 * - PrecisionBanner renders and reflects 0%/0% from the real fixture JSON.
 * - It is always visible (role=note) and surfaces the estimate/live tier copy.
 *
 * Loads the schema-valid latest.json copied into public/data (offline, no network).
 */
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';
import { PrecisionBanner } from './PrecisionBanner';
import type { LatestData } from '../types';

function loadSample(): LatestData {
  const __filename = fileURLToPath(import.meta.url);
  const __dirname = path.dirname(__filename);
  const fixturePath = path.resolve(__dirname, '../../public/data/latest.json');
  return JSON.parse(fs.readFileSync(fixturePath, 'utf8')) as LatestData;
}

describe('Phase 6F estimation-tier honesty (PrecisionBanner)', () => {
  let sample: LatestData;

  beforeEach(() => {
    sample = loadSample();
  });

  it('exposes a totals.precision block in the fixture', () => {
    expect(sample.totals.precision).toBeTruthy();
    const p = sample.totals.precision!;
    // each axis sums to 1.0
    expect(p.energy_measured_fraction + p.energy_class_fallback_fraction).toBeCloseTo(1.0, 6);
    expect(p.grid_live_fraction + p.grid_annual_fallback_fraction).toBeCloseTo(1.0, 6);
  });

  it('renders an always-visible note reflecting the estimate / live fractions from today\'s data', () => {
    render(<PrecisionBanner precision={sample.totals.precision} lang="en" />);
    const banner = screen.getByRole('note');
    // Derive the expected percentages from the fixture itself: latest.json is
    // rewritten on every CI data refresh, so hardcoding values here is brittle.
    const p = sample.totals.precision!;
    const energyPct = (p.energy_measured_fraction * 100).toFixed(0);
    const gridPct = (p.grid_live_fraction * 100).toFixed(0);
    expect(banner.textContent).toMatch(new RegExp(`${energyPct}% of tokens use benchmark-measured energy`));
    expect(banner.textContent).toMatch(new RegExp(`${gridPct}% live grid`));
  });

  it('reflects a mixed precision block when one is supplied', () => {
    render(
      <PrecisionBanner
        precision={{
          energy_measured_fraction: 0.7,
          energy_class_fallback_fraction: 0.3,
          grid_live_fraction: 0.6,
          grid_annual_fallback_fraction: 0.4,
          models_measured: 2,
          models_total: 3,
          grid_live_models: 1,
        }}
        lang="en"
      />,
    );
    const banner = screen.getByRole('note');
    expect(banner.textContent).toMatch(/70% of tokens use benchmark-measured energy/);
    expect(banner.textContent).toMatch(/60% live grid/);
  });

  it('shows <1% instead of 0% for a small measured energy share', () => {
    render(
      <PrecisionBanner
        precision={{
          energy_measured_fraction: 0.003764,
          energy_class_fallback_fraction: 0.996236,
          grid_live_fraction: 0.6,
          grid_annual_fallback_fraction: 0.4,
          models_measured: 1,
          models_total: 50,
          grid_live_models: 1,
        }}
        lang="en"
      />,
    );
    const banner = screen.getByRole('note');
    expect(banner.textContent).toMatch(/<1% of tokens use benchmark-measured energy/);
    expect(banner.textContent).not.toMatch(/0% of tokens/);
  });

  it('renders nothing when precision is absent (backward compatible)', () => {
    const { container } = render(<PrecisionBanner precision={undefined} lang="en" />);
    expect(container.firstChild).toBeNull();
  });
});
