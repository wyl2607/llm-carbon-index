import React from 'react';
import type { DefaultChoice, SensitivityData } from '../types';
import type { Lang } from '../lib/i18n';
import { useI18n } from '../lib/i18n';
import { formatCO2RangeSignificant, formatSignificant, nf } from '../lib/format';

interface Props {
  sensData: SensitivityData | null;
  lang?: Lang;
}

type I18n = ReturnType<typeof useI18n>;

function entryCopy(id: string, tt: I18n): { body: string; altLabels: Record<string, string> } | null {
  switch (id) {
    case 'energy_unknown_size':
      return {
        body: tt.defaultChoicesEnergyUnknownSize,
        altLabels: {
          'E-CLASS-T-SMALL': tt.defaultChoicesEnergySmall,
          'E-CLASS-T-MID': tt.defaultChoicesEnergyMid,
          'E-CLASS-T-LARGE': tt.defaultChoicesEnergyLarge,
        },
      };
    case 'unmapped_grid':
      return {
        body: tt.defaultChoicesUnmappedGrid,
        altLabels: {
          lowest_region: tt.defaultChoicesGridLow,
          highest_region: tt.defaultChoicesGridHigh,
        },
      };
    default:
      return null;
  }
}

function formatSwing(pct: number): string {
  const sign = pct > 0 ? '+' : pct < 0 ? '−' : '';
  return `${sign}${nf(Math.abs(pct), { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
}

/**
 * DefaultChoicesNote — shows which methodology defaults the headline CO₂ mid
 * rests on, how much traffic/share each carries, and the sensitivity of the
 * baseline operational headline if only that default were changed.
 */
export const DefaultChoicesNote: React.FC<Props> = ({ sensData, lang = 'en' }) => {
  const tt = useI18n(lang);
  if (!sensData || !sensData.default_choices || sensData.default_choices.length === 0) {
    return null;
  }

  const entries: { choice: DefaultChoice; copy: { body: string; altLabels: Record<string, string> } }[] = [];
  for (const choice of sensData.default_choices) {
    const copy = entryCopy(choice.id, tt);
    if (copy) entries.push({ choice, copy });
  }

  if (entries.length === 0) return null;

  const headline = typeof sensData.headline_co2_kg_mid === 'number'
    ? (() => {
        const mid = sensData.headline_co2_kg_mid as number;
        const parts = formatCO2RangeSignificant({ low: mid, mid, high: mid });
        return `≈ ${parts.mid} ${parts.unit}`;
      })()
    : '—';

  return (
    <div
      role="note"
      aria-label="Defaults behind the headline note"
      className="card p-4 text-sm border-[var(--border)] bg-[var(--bg-elev)]"
    >
      <div className="uppercase tracking-[1px] text-[var(--text-secondary)] text-xs font-bold flex items-center gap-2 mb-1.5 label-sm">
        <span>⚙</span> {tt.defaultChoicesTitle}
      </div>
      <p className="text-[12px] text-[var(--text-muted)] mb-3">
        {tt.defaultChoicesBaseline(headline)}
      </p>
      <div className="space-y-3">
        {entries.map(({ choice, copy }) => (
          <div key={choice.id} className="border-l-2 border-[var(--border-strong)] pl-2.5">
            <p className="text-[var(--text-secondary)] leading-snug">
              {copy.body}
            </p>
            <p className="text-xs text-[var(--text)] font-medium mt-1">
              <span className="font-mono">{formatSignificant(choice.default_value, 3)} {choice.unit}</span>
              {' · '}{tt.defaultChoicesModels(choice.models)}
              {' · '}{tt.defaultChoicesShare(nf(choice.co2_mid_share * 100, { maximumFractionDigits: 0 }))}
            </p>
            <ul className="text-xs text-[var(--text-secondary)] mt-1 space-y-0.5">
              {choice.alternatives.map((alt) => (
                <li key={alt.label}>
                  {copy.altLabels[alt.label] ?? alt.label}:{' '}
                  <span className="font-mono">{formatSignificant(alt.value, 3)} {choice.unit}</span>
                  {' → '}
                  <span className="font-mono">{tt.defaultChoicesSwing(formatSwing(alt.swing_pct))}</span>
                </li>
              ))}
            </ul>
            <div className="text-[11px] text-[var(--text-muted)] font-mono mt-1">{choice.source_id}</div>
          </div>
        ))}
      </div>
    </div>
  );
};
