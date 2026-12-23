import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { DefaultChoicesNote } from './DefaultChoicesNote';
import type { SensitivityData } from '../types';

const sample: SensitivityData = {
  data_date: '2026-12-21',
  drivers: [],
  dominant: '',
  headline_co2_kg_mid: 27397763.78,
  default_choices: [
    {
      id: 'energy_band_gap',
      source_id: 'E-CLASS-GAP',
      unit: 'Wh/output token',
      default_value: 0.00245,
      models: 5,
      co2_mid_share: 0.5798,
      alternatives: [
        { label: 'E-CLASS-SMALL', value: 0.0012, total_co2_kg_mid: 19292489.0, swing_pct: -29.6 },
        { label: 'E-CLASS-LARGE', value: 0.005, total_co2_kg_mid: 43932525.0, swing_pct: 60.4 },
      ],
    },
    {
      id: 'unmapped_grid',
      source_id: 'C-GRID-UNMAPPED-ANNUAL',
      unit: 'gCO2/kWh',
      default_value: 400.0,
      models: 23,
      co2_mid_share: 0.2013,
      alternatives: [
        { label: 'lowest_region', value: 227.0, total_co2_kg_mid: 25012044.0, swing_pct: -8.7 },
        { label: 'highest_region', value: 678.0, total_co2_kg_mid: 31231464.0, swing_pct: 14.0 },
      ],
    },
  ],
};

describe('DefaultChoicesNote', () => {
  it('renders both entries with the contract example numbers (en)', () => {
    render(<DefaultChoicesNote sensData={sample} lang="en" />);
    const note = screen.getByRole('note');
    const text = note.textContent ?? '';

    expect(text).toContain('Defaults behind the headline');
    expect(text).toMatch(/27[,.]398 t/);

    // energy_band_gap
    expect(text).toContain('15–30B active parameters');
    expect(text).toContain('0.00245 Wh/output token');
    expect(text).toContain('5 models');
    expect(text).toContain('58% of headline CO₂');
    expect(text).toContain('if estimated as small models');
    expect(text).toContain('0.0012 Wh/output token');
    expect(text).toContain('−29.6%');
    expect(text).toContain('headline −29.6%');
    expect(text).toContain('if estimated as large models');
    expect(text).toContain('0.005 Wh/output token');
    expect(text).toContain('+60.4%');
    expect(text).toContain('headline +60.4%');
    expect(text).toContain('E-CLASS-GAP');

    // unmapped_grid
    expect(text).toContain('annual composite grid factor');
    expect(text).toContain('400 gCO2/kWh');
    expect(text).toContain('23 models');
    expect(text).toContain('20% of headline CO₂');
    expect(text).toContain('if all ran in the lowest-carbon region in our grid table');
    expect(text).toContain('−8.7%');
    expect(text).toContain('headline −8.7%');
    expect(text).toContain('if all ran in the highest-carbon region in our grid table');
    expect(text).toContain('+14.0%');
    expect(text).toContain('headline +14.0%');
    expect(text).toContain('C-GRID-UNMAPPED-ANNUAL');

    expect(text).not.toContain('±');
  });

  it('renders nothing for null / missing / empty default_choices', () => {
    const { container, rerender } = render(<DefaultChoicesNote sensData={null} lang="en" />);
    expect(container.firstChild).toBeNull();

    rerender(
      <DefaultChoicesNote
        sensData={{ data_date: '2026-12-21', drivers: [], dominant: '' }}
        lang="en"
      />,
    );
    expect(container.firstChild).toBeNull();

    rerender(
      <DefaultChoicesNote
        sensData={{ ...sample, default_choices: [] }}
        lang="en"
      />,
    );
    expect(container.firstChild).toBeNull();
  });

  it('skips unknown entry ids', () => {
    render(
      <DefaultChoicesNote
        sensData={{
          ...sample,
          default_choices: [
            { ...sample.default_choices![0], id: 'not_a_known_id' },
            sample.default_choices![1],
          ],
        }}
        lang="en"
      />,
    );
    const note = screen.getByRole('note');
    expect(note.textContent).toContain('C-GRID-UNMAPPED-ANNUAL');
    expect(note.textContent).not.toContain('E-CLASS-GAP');
  });

  it('renders in zh', () => {
    render(<DefaultChoicesNote sensData={sample} lang="zh" />);
    const text = screen.getByRole('note').textContent ?? '';
    expect(text).toContain('主指标背后的默认值');
    expect(text).toContain('5 个模型');
    expect(text).toContain('占主指标 CO₂ 的 58%');
    expect(text).toContain('若按小型模型估算');
    expect(text).toContain('若按大型模型估算');
    expect(text).toContain('主指标 −29.6%');
    expect(text).toContain('主指标 +60.4%');
    expect(text).toContain('电网表中碳强度最低的地区');
    expect(text).toContain('电网表中碳强度最高的地区');
    expect(text).toContain('E-CLASS-GAP');
    expect(text).toContain('C-GRID-UNMAPPED-ANNUAL');
    expect(text).not.toContain('±');
  });

  it('renders in de', () => {
    render(<DefaultChoicesNote sensData={sample} lang="de" />);
    const text = screen.getByRole('note').textContent ?? '';
    expect(text).toContain('Standardannahmen hinter der Hauptkennzahl');
    expect(text).toContain('5 Modelle');
    expect(text).toContain('58% der CO₂-Hauptkennzahl');
    expect(text).toContain('bei Schätzung als kleine Modelle');
    expect(text).toContain('bei Schätzung als große Modelle');
    expect(text).toContain('Hauptkennzahl −29.6%');
    expect(text).toContain('Hauptkennzahl +60.4%');
    expect(text).toContain('niedrigsten Kohlenstoffintensität in unserer Netztabelle');
    expect(text).toContain('höchsten Kohlenstoffintensität in unserer Netztabelle');
    expect(text).toContain('E-CLASS-GAP');
    expect(text).toContain('C-GRID-UNMAPPED-ANNUAL');
    expect(text).not.toContain('±');
  });
});
