import React from 'react';
import type { Lang } from '../lib/i18n';
import type { Totals } from '../types';
import { useI18n } from '../lib/i18n';

export const EnergyBasisNote: React.FC<{ lang?: Lang; className?: string; totals?: Totals }> = ({ lang = 'en', className = '', totals }) => {
  const tt = useI18n(lang);
  const low = totals?.co2_kg?.low;
  const high = totals?.co2_kg?.high;
  const factor = low && low > 0 && high && high >= low ? high / low : null;
  const factorText = factor ? Math.round(factor).toLocaleString('en-US', { maximumSignificantDigits: 1 }) : null;
  const precision = totals?.precision;
  const coverage = precision
    && typeof precision.models_measured === 'number'
    && typeof precision.models_total === 'number'
    && precision.models_total > 0
    ? tt.energyBasisCoverage(precision.models_measured, precision.models_total)
    : '';
  return (
    <div role="note" aria-label={tt.energyBasisAria} className={`card p-4 text-sm border-[var(--border)] bg-[var(--bg-elev)]${className ? ` ${className}` : ''}`}>
      <p className="text-[var(--text-secondary)] leading-snug">
        {tt.energyBasisBody(coverage)}{factorText ? ` ${tt.energyBasisRange(factorText)}` : ''}{' '}
        <a className="text-[var(--accent)] hover:underline" href="https://github.com/wyl2607/llm-carbon-index/blob/main/docs/ASSUMPTIONS.md" target="_blank" rel="noreferrer">
          {tt.energyBasisLink}
        </a>
      </p>
    </div>
  );
};
