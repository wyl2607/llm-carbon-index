import { describe, it, expect } from 'vitest';
import { render, within } from '@testing-library/react';
import { EnergyBasisNote } from './EnergyBasisNote';

const EXPECT = {
  en: {
    own: 'this project’s own per-token energy estimates',
    notMeasurement: 'not benchmark measurements',
    source: 'AI Energy Score',
    link: 'Energy assumptions',
  },
  zh: {
    own: '本项目自己的每 token 能耗估算',
    notMeasurement: '而不是基准测量',
    source: 'AI Energy Score',
    link: '能耗假设清单',
  },
  de: {
    own: 'eigenen Energie-Schätzungen pro Token',
    notMeasurement: 'nicht auf Benchmark-Messungen',
    source: 'AI-Energy-Score-Daten',
    link: 'Energieannahmen',
  },
} as const;

describe('EnergyBasisNote', () => {
  it.each(['en', 'zh', 'de'] as const)('shows the localized note in %s', (lang) => {
    const expected = EXPECT[lang];
    const { getByRole } = render(<EnergyBasisNote lang={lang} />);
    const note = getByRole('note');
    const text = note.textContent ?? '';
    expect(text).toContain(expected.own);
    expect(text).toContain(expected.notMeasurement);
    expect(text).toContain(expected.source);
    const link = within(note).getByRole('link');
    expect(link.textContent).toBe(expected.link);
    expect(link.getAttribute('href')).toBe(
      'https://github.com/wyl2607/llm-carbon-index/blob/main/docs/ASSUMPTIONS.md',
    );
  });
});
