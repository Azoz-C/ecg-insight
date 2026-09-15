'use client';
import { memo, useEffect, useRef, useState } from 'react';
import type { Data, Layout, PlotlyHTMLElement } from 'plotly.js';

export type PlotSelection = {
  range?: { x?: [number, number] };
  points?: { x: number; customdata?: unknown }[];
};
export type PlotRange = Record<string, unknown>;
type Props = {
  data: Data[];
  layout?: Partial<Layout>;
  className?: string;
  onSelect?: (event: PlotSelection) => void;
  onRange?: (event: PlotRange) => void;
  onClick?: (event: { points: { customdata?: unknown; x: number }[] }) => void;
  label: string;
};
const base: Partial<Layout> = {
  paper_bgcolor: 'transparent',
  plot_bgcolor: '#101a1a',
  font: { family: 'Segoe UI, sans-serif', color: '#8fa9ad', size: 11 },
  margin: { l: 52, r: 20, t: 15, b: 43 },
  showlegend: false,
  autosize: true,
  hovermode: 'closest',
  xaxis: {
    gridcolor: '#203733',
    zerolinecolor: '#34514a',
    title: { text: 'Time (s)', font: { size: 11 } },
    ticks: 'outside',
    tickcolor: '#3d5751',
    automargin: true,
  },
  yaxis: { gridcolor: '#203733', zerolinecolor: '#34514a', automargin: true },
  hoverlabel: {
    bgcolor: '#1e302c',
    bordercolor: '#4b7d6b',
    font: { color: '#d9ebe3', size: 12 },
  },
  dragmode: 'zoom',
};

export const ScientificPlot = memo(function ScientificPlot({
  data,
  layout,
  className = 'generic-plot',
  onSelect,
  onRange,
  onClick,
  label,
}: Props) {
  const element = useRef<HTMLDivElement>(null),
    callbacks = useRef({ onSelect, onRange, onClick });
  useEffect(() => {
    callbacks.current = { onSelect, onRange, onClick };
  }, [onSelect, onRange, onClick]);
  const [lib, setLib] = useState<typeof import('plotly.js') | null>(null),
    [error, setError] = useState('');
  const mounted = useRef(false),
    queue = useRef(Promise.resolve());
  useEffect(() => {
    let active = true;
    import('plotly.js-dist-min')
      .then((module) => {
        if (active) setLib(module.default || module);
      })
      .catch(() =>
        setError('The plotting library could not be loaded. Reload this page.'),
      );
    return () => {
      active = false;
    };
  }, []);
  useEffect(() => {
    if (!lib || !element.current) return;
    const target = element.current;
    const observer = new ResizeObserver(() => {
      if (mounted.current) lib.Plots.resize(target);
    });
    observer.observe(target);
    return () => {
      observer.disconnect();
      void queue.current.finally(() => {
        lib.purge(target);
        mounted.current = false;
      });
    };
  }, [lib]);
  useEffect(() => {
    if (!lib || !element.current) return;
    let canceled = false;
    const target = element.current;
    queue.current = queue.current
      .then(async () => {
        if (canceled) return;
        const rendered = await lib.react(
          target,
          data,
          {
            ...base,
            ...layout,
            xaxis: { ...base.xaxis, ...layout?.xaxis },
            yaxis: { ...base.yaxis, ...layout?.yaxis },
          },
          {
            responsive: true,
            displayModeBar: false,
            scrollZoom: true,
            displaylogo: false,
          },
        );
        if (!mounted.current) {
          const plot: PlotlyHTMLElement = rendered;
          plot.on('plotly_selected', (event: unknown) => {
            if (event) callbacks.current.onSelect?.(event as PlotSelection);
          });
          plot.on('plotly_relayout', (event: unknown) =>
            callbacks.current.onRange?.(event as PlotRange),
          );
          plot.on('plotly_click', (event: unknown) =>
            callbacks.current.onClick?.(
              event as { points: { customdata?: unknown; x: number }[] },
            ),
          );
          mounted.current = true;
        }
      })
      .catch(() =>
        setError(
          'Unable to render this plot. Reload or choose a smaller region.',
        ),
      );
    return () => {
      canceled = true;
    };
  }, [lib, data, layout]);
  return (
    <figure className="plot-shell" aria-label={label}>
      <div ref={element} className={className} />
      {!lib && !error && (
        <div className="plot-loading">
          <span className="spinner" />
          Loading scientific plot…
        </div>
      )}
      {error && (
        <p className="error plot-error" role="alert">
          {error}
        </p>
      )}
    </figure>
  );
});
