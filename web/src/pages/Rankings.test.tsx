import { describe, it, expect, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import Rankings from './Rankings';
import type { LatestData, Model } from '../types';

const mocks = vi.hoisted(() => ({
  pageData: {} as Record<string, unknown>,
}));

vi.mock('../lib/outletContext', () => ({
  usePageData: () => mocks.pageData,
}));

function makeModel(overrides: Partial<Model>): Model {
  return {
    slug: 'm',
    display_name: 'Model',
    origin: 'US',
    open_or_closed: 'open',
    total_tokens: 5_000_000,
    est_output_tokens: 1_000_000,
    wh_per_output_token: { low: 0, mid: 0, high: 0 },
    energy_kwh: { low: 10, mid: 20, high: 30 },
    energy_source: 'ecologits',
    region: 'us-east',
    carbon_intensity_gco2_kwh: 400,
    grid_source: 'annual_factor',
    pue: 1.2,
    co2_kg: { low: 100, mid: 200, high: 300 },
    flags: [],
    ...overrides,
  };
}

describe('Rankings under market accounting', () => {
  it('renders table and leaderboards from the converted market models', () => {
    const baselineA = makeModel({
      slug: 'a',
      display_name: 'Model A',
      co2_kg: { low: 700, mid: 800, high: 900 },
      co2_kg_market: { low: 20, mid: 30, high: 40 },
    });
    const baselineB = makeModel({
      slug: 'b',
      display_name: 'Model B',
      co2_kg: { low: 80, mid: 100, high: 120 },
      co2_kg_market: { low: 50, mid: 60, high: 70 },
    });
    const marketModels = [
      { ...baselineA, co2_kg: baselineA.co2_kg_market! },
      { ...baselineB, co2_kg: baselineB.co2_kg_market! },
    ];
    const data = {
      models: [baselineA, baselineB],
      totals: { tiers: [] },
    } as unknown as LatestData;

    mocks.pageData = {
      data,
      models: marketModels,
      lang: 'en',
      setInspectModel: () => {},
      accountingMethod: 'market',
      isScenario: false,
    };

    render(<Rankings />);

    const table = screen.getByRole('table');
    const rowA = within(table).getByText('Model A').closest('tr')!;
    const rowB = within(table).getByText('Model B').closest('tr')!;
    expect(rowA.textContent).toContain('30 kg');
    expect(rowA.textContent).toContain('20–40');
    expect(rowA.textContent).not.toContain('800');
    expect(rowB.textContent).toContain('60 kg');
    expect(rowB.textContent).toContain('50–70');

    const lists = screen.getAllByRole('list');
    expect(within(lists[0]).getAllByRole('button')[0].textContent).toBe('Model A');
    expect(within(lists[1]).getAllByRole('button')[0].textContent).toBe('Model B');
  });
});
