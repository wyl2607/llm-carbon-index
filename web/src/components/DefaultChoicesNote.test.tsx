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
      id: 'energy_unknown_size',
      source_id: 'E-CLASS-T-LARGE',
      unit: 'Wh/output token',
      default_value: 0.000571,
      models: 5,
      co2_mid_share: 0.5798,
      alternatives: [
        { label: 'E-CLASS-T-SMALL', value: 0.0000571, total_co2_kg_mid: 13101063.0, swing_pct: -52.2 },
        { label: 'E-CLASS-T-MID', value: 0.000184, total_co2_kg_mid: 16631421.0, swing_pct: -39.3 },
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
    expect(text).toMatch(/≈ 27,000 t/);

    // energy_unknown_size
    expect(text).toContain('undisclosed total parameters');
    expect(text).toContain('0.000571 Wh/output token');
    expect(text).toContain('5 models');
    expect(text).toContain('58% of headline CO₂');
    expect(text).toContain('if estimated as small models');
    expect(text).toContain('0.0000571 Wh/output token');
    expect(text).toContain('−52.2%');
    expect(text).toContain('headline −52.2%');
    expect(text).toContain('if estimated as middle-class models');
    expect(text).toContain('0.000184 Wh/output token');
    expect(text).toContain('−39.3%');
    expect(text).toContain('headline −39.3%');
    expect(text).toContain('E-CLASS-T-LARGE');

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

  it('rounds the headline to 2 significant digits with ≈', () => {
    render(
      <DefaultChoicesNote
        sensData={{ ...sample, headline_co2_kg_mid: 5_562_893 }}
        lang="en"
      />,
    );
    const text = screen.getByRole('note').textContent ?? '';
    expect(text).toContain('≈ 5,600 t');
    expect(text).not.toContain('5,562');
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
    expect(note.textContent).not.toContain('E-CLASS-T-LARGE');
  });

  it('renders in zh', () => {
    render(<DefaultChoicesNote sensData={sample} lang="zh" />);
    const text = screen.getByRole('note').textContent ?? '';
    expect(text).toContain('主指标背后的默认值');
    expect(text).toContain('5 个模型');
    expect(text).toContain('占主指标 CO₂ 的 58%');
    expect(text).toContain('若按小型模型估算');
    expect(text).toContain('若按中型类别估算');
    expect(text).toContain('主指标 −52.2%');
    expect(text).toContain('主指标 −39.3%');
    expect(text).toContain('电网表中碳强度最低的地区');
    expect(text).toContain('电网表中碳强度最高的地区');
    expect(text).toContain('E-CLASS-T-LARGE');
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
    expect(text).toContain('bei Schätzung als mittlere Klasse');
    expect(text).toContain('Hauptkennzahl −52.2%');
    expect(text).toContain('Hauptkennzahl −39.3%');
    expect(text).toContain('niedrigsten Kohlenstoffintensität in unserer Netztabelle');
    expect(text).toContain('höchsten Kohlenstoffintensität in unserer Netztabelle');
    expect(text).toContain('E-CLASS-T-LARGE');
    expect(text).toContain('C-GRID-UNMAPPED-ANNUAL');
    expect(text).not.toContain('±');
  });
});
