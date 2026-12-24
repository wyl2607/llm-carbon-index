import { describe, it, expect } from 'vitest';
import { energySourceLabel } from './energySource';
import { translations } from './i18n';

describe('energySourceLabel', () => {
  it.each(['en', 'zh', 'de'] as const)('maps known energy sources in %s', (lang) => {
    const tt = translations[lang];
    expect(energySourceLabel('ai_energy_score', tt)).toBe(tt.energySourceModelEstimate);
    expect(energySourceLabel('ecologits', tt)).toBe(tt.energySourceEcoLogits);
    expect(energySourceLabel('parameter_class_fallback', tt)).toBe(tt.energySourceParameterClass);
  });

  it('shows an unknown value as its raw string', () => {
    expect(energySourceLabel('some_future_source', translations.en)).toBe('some_future_source');
  });
});
