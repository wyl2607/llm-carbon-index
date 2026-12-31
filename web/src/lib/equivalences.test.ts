import { describe, it, expect } from 'vitest';
import { computeEquivalents } from './equivalences';
import { translations } from './i18n';

describe('computeEquivalents', () => {
  it('annualises flights like cars, trees and homes', () => {
    const eq = computeEquivalents(1000);
    expect(eq.flights).toBe(365);
    expect(eq.cars).toBe(Math.round((1000 * 365) / 4600));
  });

  it('labels flights as an annual quantity in all three languages', () => {
    expect(translations.en.equivFlights).toMatch(/1 yr|year/i);
    expect(translations.zh.equivFlights).toMatch(/年/);
    expect(translations.de.equivFlights).toMatch(/Jahr/);
  });
});
