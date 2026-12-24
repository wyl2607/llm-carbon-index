import { describe, it, expect } from 'vitest';
import { render, within } from '@testing-library/react';
import { EnergyBasisNote } from './EnergyBasisNote';

const EXPECT = {
  en: {
    own: 'class estimate derived from benchmark-measured models of similar size',
    notMeasurement: 'Undisclosed model sizes are assumed to be in the largest class',
    link: 'Energy assumptions',
  },
  zh: {
    own: '相近规模、经过基准实测的模型推导出的类别估算',
    notMeasurement: '未披露规模的模型按最大类别假设',
    link: '能耗假设清单',
  },
  de: {
    own: 'Klassenschätzung, abgeleitet aus benchmark-gemessenen Modellen ähnlicher Größe',
    notMeasurement: 'Nicht offengelegte Modellgrößen werden der größten Klasse zugeordnet',
    link: 'Energieannahmen',
  },
} as const;

describe('EnergyBasisNote', () => {
  it.each(['en', 'zh', 'de'] as const)('shows the localized note in %s', (lang) => {
    const expected = EXPECT[lang];
    const { getByRole } = render(<EnergyBasisNote lang={lang} totals={{ energy_kwh: { low: 1, mid: 10, high: 10000 }, co2_kg: { low: 716700, mid: 1, high: 279021000 }, total_tokens: 1, uncovered_tokens: 0, modeled_traffic_fraction: 1, mapped_traffic_fraction: 1, unmapped_tokens: 0, unmapped_traffic_fraction: 0, unmapped_slugs: [], by_origin: {}, by_open_closed: {} }} />);
    const note = getByRole('note');
    const text = note.textContent ?? '';
    expect(text).toContain(expected.own);
    expect(text).toContain(expected.notMeasurement);
    expect(text).toContain(lang === 'en' ? '400×' : lang === 'zh' ? '400 倍' : '400×');
    const link = within(note).getByRole('link');
    expect(link.textContent).toBe(expected.link);
    expect(link.getAttribute('href')).toBe(
      'https://github.com/wyl2607/llm-carbon-index/blob/main/docs/ASSUMPTIONS.md',
    );
  });

  it.each([
    ['en', '(3 of 50 models in this dataset)'],
    ['zh', '（本数据集 50 个模型中有 3 个经基准实测）'],
    ['de', '(3 von 50 Modellen in diesem Datensatz)'],
  ] as const)('includes the measured-model count bracket in %s when precision is present', (lang, bracket) => {
    const { getByRole } = render(
      <EnergyBasisNote
        lang={lang}
        totals={{
          energy_kwh: { low: 1, mid: 10, high: 10000 },
          co2_kg: { low: 716700, mid: 1, high: 279021000 },
          total_tokens: 1,
          uncovered_tokens: 0,
          modeled_traffic_fraction: 1,
          mapped_traffic_fraction: 1,
          unmapped_tokens: 0,
          unmapped_traffic_fraction: 0,
          unmapped_slugs: [],
          by_origin: {},
          by_open_closed: {},
          precision: {
            energy_measured_fraction: 0.5,
            energy_class_fallback_fraction: 0.5,
            grid_live_fraction: 0,
            grid_annual_fallback_fraction: 1,
            models_measured: 3,
            models_total: 50,
            grid_live_models: 0,
          },
        }}
      />,
    );
    expect(getByRole('note').textContent).toContain(bracket);
  });
});
