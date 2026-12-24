import React from 'react';
import type { Totals, Range } from '../types';
import type { Lang } from '../lib/i18n';
import { useI18n } from '../lib/i18n';
import { useAnimatedNumber } from '../lib/useAnimatedNumber';
import { formatMeasuredShare, formatSignificant, nf } from '../lib/format';
import { Cpu, Cloud, Zap, TrendingDown } from 'lucide-react';

interface Props {
  totals: Totals;
  baselineCo2?: Range;
  shift?: number;
  lang: Lang;
  modeledFraction?: number;
}

interface KPICardProps {
  title: string;
  sub: string;
  midValue: number;
  low?: number;
  high?: number;
  unit?: string;
  icon: React.ComponentType<{ className?: string }>;
  highlight?: boolean;
  rangeLabel: string;
  badge?: string;
  approx?: boolean;
  observed?: boolean;
}

// Module-scope component (not defined during render) so React can keep its identity stable.
const KPICard: React.FC<KPICardProps> = ({ title, sub, midValue, low, high, unit, icon: Icon, highlight = false, rangeLabel, badge, approx = false, observed = false }) => {
  const hasRange = low !== undefined && high !== undefined && low !== 0 && high !== 0;
  return (
    <div className={`relative overflow-hidden rounded-2xl border ${highlight ? 'border-[var(--accent-border)]' : 'border-[var(--border)]'} bg-[var(--bg-card)] p-6 shadow-sm min-h-[156px] transition-all hover:border-[var(--border-strong)] hover:shadow-md group`}>
      {/* Badge is absolutely positioned so it never squeezes the title into a
          narrow column (which forced mid-word breaks at the lg 4-col width). */}
      {highlight && <span className="absolute top-6 right-6 shrink-0 whitespace-nowrap text-[10px] px-2 py-0.5 rounded-full bg-[var(--accent-bg)] text-[var(--accent)] border border-[var(--accent-border)] font-black">SCENARIO</span>}
      <div className={`flex items-start gap-2 text-xs font-bold uppercase tracking-widest ${highlight ? 'text-[var(--accent)] pt-7' : 'text-[var(--text-muted)]'}`}>
        <Icon className={`w-4 h-4 shrink-0 ${highlight ? 'text-[var(--accent)]' : 'text-[var(--accent)]/60 group-hover:text-[var(--accent)]'} transition-colors`} />
        <span className="min-w-0 break-words">{title}</span>
      </div>
      {hasRange ? (
        <div className={`mt-4 text-2xl sm:text-3xl font-black tracking-tight tabular-nums break-words ${highlight ? 'text-[var(--accent)]' : 'text-[var(--text)]'}`}>
          {formatSignificant(low, 3)} – {formatSignificant(high, 3)} {unit || 't'}
        </div>
      ) : observed ? (
        <div className="mt-4 flex items-baseline gap-2">
          <span className={`text-4xl sm:text-5xl font-black tracking-tight tabular-nums ${highlight ? 'text-[var(--accent)]' : 'text-[var(--text)]'}`}>
            {nf(midValue, { minimumFractionDigits: 1, maximumFractionDigits: 1 })}
          </span>
          {unit && <span className={`text-xl font-bold ${highlight ? 'text-[var(--accent)]/80' : 'text-[var(--text-muted)]'}`}>{unit}</span>}
        </div>
      ) : (
        <div className="mt-4 text-3xl sm:text-4xl font-black tracking-tight tabular-nums break-words">{approx ? '≈ ' : ''}{formatSignificant(midValue, 2)} {unit || ''}</div>
      )}
      {hasRange && badge && <div className="mt-2 inline-flex max-w-full whitespace-normal rounded-full border border-[var(--accent-border)] bg-[var(--accent-bg)] px-2 py-1 text-xs font-bold leading-tight text-[var(--accent)]">{badge}</div>}
      {hasRange && <div className="mt-2 text-sm text-[var(--text-muted)]">{rangeLabel} ≈ {formatSignificant(midValue, 2)} {unit || ''}</div>}
      <div className="mt-5 text-xs text-[var(--text-muted)] border-t border-[var(--border)] pt-3 leading-relaxed">{sub}</div>
    </div>
  );
};

export const KpiCards: React.FC<Props> = ({ totals, shift = 0, lang, modeledFraction = 0 }) => {
  const tt = useI18n(lang);

  // 1. Total Estimated Emissions (tCO2e)
  const co2MidTons = totals.co2_kg.mid / 1000;
  const co2LowTons = totals.co2_kg.low / 1000;
  const co2HighTons = totals.co2_kg.high / 1000;

  // 2. Aggregate Inference Volume (Billions)
  const tokensB = totals.total_tokens / 1e9;

  // 3. Weighted Carbon Intensity (gCO2e per 10k tokens)
  // kg * 1000 g/kg / (tokens / 10,000) = kg * 1e7 / tokens
  const avgGCo2e10k = totals.total_tokens > 0
    ? (totals.co2_kg.mid * 1e7) / totals.total_tokens
    : 0;

  // 4. Substitution Potential (Max scenario)
  // Logic: if 100% shifted to 50g grid, what % is avoided?
  const maxPotential = modeledFraction > 0 ? modeledFraction * 42 : 0;

  const isActive = shift > 0;

  const animatedCo2 = useAnimatedNumber(co2MidTons, 650);
  const animatedTokens = useAnimatedNumber(tokensB, 650);
  const animatedIntensity = useAnimatedNumber(avgGCo2e10k, 650);
  const animatedPotential = useAnimatedNumber(maxPotential, 650);
  const precision = totals.precision?.energy_measured_fraction ?? 0;
  const badge = precision > 0
    ? `${tt.kpiPartlyMeasured} (${formatMeasuredShare(precision)})`
    : tt.kpiClassEstimate;

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
      <KPICard
        title={tt.kpiCo2}
        sub={tt.kpiCo2Sub}
        midValue={animatedCo2}
        low={co2LowTons}
        high={co2HighTons}
        unit="t"
        icon={Cloud}
        highlight={isActive}
        rangeLabel={tt.kpiMiddleEstimate}
        badge={badge}
      />

      <KPICard
        title={tt.kpiTokens}
        sub={tt.kpiTokensSub}
        midValue={animatedTokens}
        unit="B"
        icon={Cpu}
        rangeLabel={tt.kpiRange}
        observed
      />

      <KPICard
        title={tt.kpiIntensity}
        sub={tt.kpiIntensitySub}
        midValue={animatedIntensity}
        unit="g"
        icon={Zap}
        rangeLabel={tt.kpiRange}
        approx
      />

      <KPICard
        title={tt.kpiPotential}
        sub={tt.kpiPotentialSub}
        midValue={animatedPotential}
        unit="%"
        icon={TrendingDown}
        highlight={true}
        rangeLabel={tt.kpiRange}
        approx
      />
    </div>
  );
};
