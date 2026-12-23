import React from 'react';
import type { Lang } from '../lib/i18n';
import { useI18n } from '../lib/i18n';

export const EnergyBasisNote: React.FC<{ lang?: Lang; className?: string }> = ({ lang = 'en', className = '' }) => {
  const tt = useI18n(lang);
  return (
    <div role="note" aria-label={tt.energyBasisAria} className={`card p-4 text-sm border-[var(--border)] bg-[var(--bg-elev)]${className ? ` ${className}` : ''}`}>
      <p className="text-[var(--text-secondary)] leading-snug">
        {tt.energyBasisBody}{' '}
        <a className="text-[var(--accent)] hover:underline" href="https://github.com/wyl2607/llm-carbon-index/blob/main/docs/ASSUMPTIONS.md" target="_blank" rel="noreferrer">
          {tt.energyBasisLink}
        </a>
      </p>
    </div>
  );
};
