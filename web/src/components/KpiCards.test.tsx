import { describe, it, expect } from 'vitest';
import { render } from '@testing-library/react';
import { KpiCards } from './KpiCards';
import type { Totals } from '../types';
import { setDisplayLocale } from '../lib/format';

const totals = (fraction: number): Totals => ({
  total_tokens: 1e9,
  uncovered_tokens: 0,
  modeled_traffic_fraction: 1,
  mapped_traffic_fraction: 1,
  unmapped_tokens: 0,
  unmapped_traffic_fraction: 0,
  unmapped_slugs: [],
  energy_kwh: { low: 1, mid: 10, high: 401 },
  co2_kg: { low: 717000, mid: 6500000, high: 279021000 },
  precision: {
    energy_measured_fraction: fraction,
    energy_class_fallback_fraction: 1 - fraction,
    grid_live_fraction: 0,
    grid_annual_fallback_fraction: 1,
    models_measured: 0,
    models_total: 50,
    grid_live_models: 0,
  },
  by_origin: {},
  by_open_closed: {},
});

describe('KpiCards', () => {
  it.each(['en', 'zh', 'de'] as const)('keeps the CO₂ range primary in %s', (lang) => {
    setDisplayLocale(lang);
    const { container } = render(<KpiCards totals={totals(0)} lang={lang} />);
    const text = container.textContent ?? '';
    const expectedRange = lang === 'de' ? '717 – 279.000 t' : '717 – 279,000 t';
    const expectedBadge = lang === 'en' ? 'Class estimate, not a measurement' : lang === 'zh' ? '类别估算，不是测量值' : 'Klassenschätzung, keine Messung';
    const expectedMid = lang === 'de' ? 'mittlere Schätzung ≈ 6.500 t' : lang === 'zh' ? '中间估计 ≈ 6,500 t' : 'middle estimate ≈ 6,500 t';
    expect(text).toContain(expectedRange);
    expect(text).toContain(expectedBadge);
    expect(text).toContain(expectedMid);
    // Badge sits directly under the range, before the middle-estimate line.
    expect(text.indexOf(expectedRange)).toBeLessThan(text.indexOf(expectedBadge));
    expect(text.indexOf(expectedBadge)).toBeLessThan(text.indexOf(expectedMid));
  });

  it('keeps the observed tokens card at one decimal with no approximation sign', () => {
    setDisplayLocale('en');
    const { container } = render(<KpiCards totals={totals(0)} lang="en" />);
    const text = container.textContent ?? '';
    expect(text).toContain('1.0');
    expect(text).toContain('B');
    expect(text).not.toContain('≈ 1.0');
  });

  it('shows the measured share badge when benchmark measurements exist', () => {
    const { container } = render(<KpiCards totals={totals(0.25)} lang="en" />);
    expect(container.textContent).toContain('Partly benchmark-measured (25%)');
  });

  it('shows <1% instead of 0% for a small measured share', () => {
    const { container } = render(<KpiCards totals={totals(0.003764)} lang="en" />);
    const text = container.textContent ?? '';
    expect(text).toContain('Partly benchmark-measured (<1%)');
    expect(text).not.toContain('(0%)');
  });

  it('formats total endpoints with 3 sig. digits and the middle with 2', () => {
    setDisplayLocale('en');
    const t: Totals = {
      ...totals(0),
      co2_kg: { low: 608_000, mid: 5_562_893, high: 241_000_000 },
    };
    const { container } = render(<KpiCards totals={t} lang="en" />);
    const text = container.textContent ?? '';
    expect(text).toContain('608 – 241,000 t');
    expect(text).toContain('middle estimate ≈ 5,600 t');
  });

  it('computes weighted carbon intensity per 10,000 tokens', () => {
    setDisplayLocale('en');
    const t: Totals = {
      ...totals(0),
      total_tokens: 40_428.4e9,
      co2_kg: { low: 1, mid: 5_562_893, high: 10_000_000 },
    };
    const { container } = render(<KpiCards totals={t} lang="en" />);
    const text = container.textContent ?? '';
    expect(text).toContain('≈ 1.4 g');
  });
});
