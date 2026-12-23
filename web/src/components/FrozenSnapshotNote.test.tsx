import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { FrozenSnapshotNote } from './FrozenSnapshotNote';

const VERSION = 'Artificial Analysis Intelligence Index v4.3.2';
const ACCESSED = '2026-10-24';
const PHRASE = 'Artificial Analysis Intelligence Index';

describe('FrozenSnapshotNote', () => {
  it('renders the frozen snapshot note in en', () => {
    render(<FrozenSnapshotNote version={VERSION} accessed={ACCESSED} lang="en" />);
    const text = screen.getByRole('note').textContent ?? '';
    expect(text).toContain('v4.3.2');
    expect(text).toContain('2026-10-24');
    expect(text).toContain('v5.1');
    expect(text).toContain('headline CO₂');
    expect(text.split(PHRASE)).toHaveLength(2);
  });

  it('renders the frozen snapshot note in zh', () => {
    render(<FrozenSnapshotNote version={VERSION} accessed={ACCESSED} lang="zh" />);
    const text = screen.getByRole('note').textContent ?? '';
    expect(text).toContain('v4.3.2');
    expect(text).toContain('2026-10-24');
    expect(text).toContain('v5.1');
    expect(text).toContain('主指标 CO₂');
    expect(text.split(PHRASE)).toHaveLength(2);
  });

  it('renders the frozen snapshot note in de', () => {
    render(<FrozenSnapshotNote version={VERSION} accessed={ACCESSED} lang="de" />);
    const text = screen.getByRole('note').textContent ?? '';
    expect(text).toContain('v4.3.2');
    expect(text).toContain('2026-10-24');
    expect(text).toContain('v5.1');
    expect(text).toContain('Hauptkennzahl');
    expect(text).toContain('Fähigkeitswerte');
    expect(text.split(PHRASE)).toHaveLength(2);
  });

  it('renders nothing for another version or a missing one', () => {
    const { container, rerender } = render(
      <FrozenSnapshotNote version="Artificial Analysis Intelligence Index v5.1" accessed={ACCESSED} lang="en" />,
    );
    expect(container.firstChild).toBeNull();

    rerender(<FrozenSnapshotNote version={undefined} accessed={ACCESSED} lang="en" />);
    expect(container.firstChild).toBeNull();

    rerender(<FrozenSnapshotNote version="" accessed={ACCESSED} lang="en" />);
    expect(container.firstChild).toBeNull();

    rerender(<FrozenSnapshotNote version={VERSION} accessed={undefined} lang="en" />);
    expect(container.firstChild).toBeNull();
  });
});
