import React from 'react';
import type { Lang } from '../lib/i18n';
import { useI18n } from '../lib/i18n';

interface Props {
  version?: string | null;
  accessed?: string | null;
  lang?: Lang;
}

/**
 * FrozenSnapshotNote — states that the capability scores are the pinned v4.3.2
 * snapshot, frozen because AA moved to v5.1 and no longer publishes scores for
 * these models, and not comparable with v5.1 scores.
 */
export const FrozenSnapshotNote: React.FC<Props> = ({ version, accessed, lang = 'en' }) => {
  const tt = useI18n(lang);
  if (typeof version !== 'string' || !version.endsWith('v4.3.2')) return null;
  if (typeof accessed !== 'string' || !accessed.trim()) return null;

  return (
    <div
      role="note"
      aria-label="Frozen capability snapshot note"
      className="card p-3 text-xs text-[var(--text-muted)] border-[var(--border)] bg-[var(--bg-elev)]"
    >
      {tt.frozenSnapshotNote(version, accessed)}
    </div>
  );
};
