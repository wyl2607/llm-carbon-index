import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import Frontier from './Frontier';
import { translations } from '../lib/i18n';
import type { FleetRightsizing, LatestData, Model, Totals } from '../types';

const mocks = vi.hoisted(() => ({
  pageData: {
    data: null as unknown as LatestData,
    lang: 'en' as 'en' | 'zh' | 'de',
  },
}));

vi.mock('../lib/outletContext', () => ({
  usePageData: () => mocks.pageData,
}));

const fleet: FleetRightsizing = {
  basis: '',
  avoidable_co2_kg: { low: 0, mid: 0, high: 0 },
  avoidable_pct_of_total: { low: 0, mid: 0, high: 0 },
  models_included: 0,
  models_excluded_low_confidence: 0,
  capability_index_version: 'v4.1',
  capability_index_accessed: '2026-06-19',
};

const range = { low: 1, mid: 2, high: 3 };

function model(overrides: Partial<Model> = {}): Model {
  return {
    slug: 'model',
    display_name: 'Model',
    origin: 'US',
    open_or_closed: 'closed',
    total_tokens: 1e9,
    est_output_tokens: 1e8,
    wh_per_output_token: range,
    energy_kwh: range,
    energy_source: 'parameter_class_fallback',
    region: 'us-east',
    carbon_intensity_gco2_kwh: 400,
    grid_source: 'annual_factor',
    pue: 1.2,
    co2_kg: range,
    flags: [],
    ...overrides,
  };
}

const totals: Totals = {
  total_tokens: 1e9,
  uncovered_tokens: 0,
  modeled_traffic_fraction: 1,
  mapped_traffic_fraction: 1,
  unmapped_tokens: 0,
  unmapped_traffic_fraction: 0,
  unmapped_slugs: [],
  co2_kg: range,
  by_origin: {},
  by_open_closed: {},
};

function dataWith(models: Model[]): LatestData {
  return {
    methodology_version: '0.11.0',
    generated_at: '2026-12-24T00:00:00Z',
    data_date: '2026-12-24',
    source_citation: '',
    scope_note: '',
    assumptions: { input_output_ratio: '80:20' },
    models,
    totals,
    fleet_rightsizing: fleet,
  };
}

beforeEach(() => {
  mocks.pageData.lang = 'en';
});

describe('Frontier empty states', () => {
  it('shows the existing no-measured text when no model is benchmark-measured', () => {
    mocks.pageData.data = dataWith([
      model({
        capability_index: 50,
        energy_wh_per_mtok: { low: 1000, mid: 2000, high: 3000 },
      }),
    ]);

    render(<Frontier />);
    expect(screen.getByText(translations.en.frNoMeasured)).toBeTruthy();
    expect(screen.queryByText(translations.en.frNoCapability)).toBeNull();
  });

  it('says measured models exist but lack capability scores', () => {
    mocks.pageData.data = dataWith([
      model({
        energy_source: 'ml_energy',
        capability_index: null,
        energy_wh_per_mtok: { low: 1000, mid: 2000, high: 3000 },
      }),
    ]);

    render(<Frontier />);
    expect(screen.getByText(translations.en.frNoCapability)).toBeTruthy();
    expect(screen.queryByText(translations.en.frNoMeasured)).toBeNull();
  });

  it('treats fewer than two capability-scored measured models as insufficient for a frontier', () => {
    mocks.pageData.data = dataWith([
      model({
        slug: 'measured-one',
        energy_source: 'ml_energy',
        capability_index: 40,
        energy_wh_per_mtok: { low: 1000, mid: 2000, high: 3000 },
      }),
      model({
        slug: 'measured-two',
        energy_source: 'ml_energy',
        capability_index: null,
        energy_wh_per_mtok: { low: 1000, mid: 2000, high: 3000 },
      }),
    ]);

    render(<Frontier />);
    expect(screen.getByText(translations.en.frNoCapability)).toBeTruthy();
  });
});
