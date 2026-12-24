import { describe, it, expect, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import Methodology from './Methodology';

const mocks = vi.hoisted(() => ({
  pageData: {
    data: {
      methodology_version: '0.10.0',
      generated_at: '2026-12-23T00:00:00Z',
      data_date: '2026-12-23',
      source_citation: 'Source: OpenRouter (openrouter.ai/rankings), as of 2026-12-23',
      scope_note: '',
      assumptions: {
        input_output_ratio: '80:20',
        pue_band: '1.1 / 1.25 / 1.56',
      },
      sources: [
        {
          id: 'E-CLASS-T-LARGE',
          title: 'ML.ENERGY large class',
          publisher: 'ML.ENERGY benchmark',
          url: 'https://arxiv.org/abs/2601.22076',
          version: '2bdd007',
          accessed: '2026-09-22',
        },
        {
          id: 'C-GRID-EGRID',
          title: 'eGRID2022',
          publisher: 'US EPA',
          url: 'https://www.epa.gov/egrid',
          version: '2022',
          accessed: '2026-06-14',
        },
      ],
      models: [],
      totals: {
        total_tokens: 0,
        uncovered_tokens: 0,
        modeled_traffic_fraction: 0,
        mapped_traffic_fraction: 0,
        unmapped_tokens: 0,
        unmapped_traffic_fraction: 0,
        unmapped_slugs: [],
        co2_kg: { low: 0, mid: 0, high: 0 },
        by_origin: {},
        by_open_closed: {},
      },
    },
    lang: 'en' as 'en' | 'zh' | 'de',
    sensData: null,
  },
}));

vi.mock('../lib/outletContext', () => ({
  usePageData: () => mocks.pageData,
}));

describe('Methodology page source labels', () => {
  it('marks the project-estimate label on the first source row only', () => {
    const label = 'class estimate, not a measurement of this model';
    render(<Methodology />);

    expect(screen.getAllByText(label)).toHaveLength(1);
    const m3Row = screen.getByText('E-CLASS-T-LARGE').closest('tr')!;
    const gridRow = screen.getByText('C-GRID-EGRID').closest('tr')!;
    expect(within(m3Row).getByText(label)).toBeTruthy();
    expect(within(gridRow).queryByText(label)).toBeNull();

    const sourceRows = screen.getAllByRole('row').filter((row) =>
      row.textContent?.includes('E-CLASS-T-LARGE') || row.textContent?.includes('C-GRID-EGRID'),
    );
    expect(sourceRows).toHaveLength(2);
    expect(within(sourceRows[0]).getByText(label)).toBeTruthy();
    expect(within(sourceRows[1]).queryByText(label)).toBeNull();
  });

  it('renders the translated formula line with class estimate or benchmark', () => {
    for (const [lang, expected] of [
      ['en', 'tokens × Wh per token (class estimate or benchmark)'],
      ['zh', 'tokens × 每 token Wh（类别估算或基准实测）'],
      ['de', 'Tokens × Wh pro Token (Klassenschätzung oder Benchmark)'],
    ] as const) {
      mocks.pageData.lang = lang;
      const { container, unmount } = render(<Methodology />);
      const text = container.textContent ?? '';
      expect(text).toContain(expected);
      expect(text).not.toContain('project energy estimates');
      unmount();
    }
    mocks.pageData.lang = 'en';
  });
});
