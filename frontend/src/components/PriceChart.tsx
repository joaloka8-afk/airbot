/**
 * TradingView Lightweight Charts — dual line chart showing
 * Polymarket YES price vs Kalshi YES price in real time.
 */
import { useEffect, useRef } from "react";
import {
  createChart,
  ColorType,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
  type LineData,
} from "lightweight-charts";

interface PricePoint {
  time: number;
  poly_yes: number;
  kalshi_yes: number;
}

interface Props {
  slug: string;
  history: PricePoint[];
  live: PricePoint | null;
}

export function PriceChart({ slug, history, live }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const polySeries = useRef<ISeriesApi<"Line"> | null>(null);
  const kalshiSeries = useRef<ISeriesApi<"Line"> | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#161b22" },
        textColor: "#8b949e",
      },
      grid: {
        vertLines: { color: "#21262d" },
        horzLines: { color: "#21262d" },
      },
      crosshair: { mode: 1 },
      rightPriceScale: {
        borderColor: "#30363d",
        scaleMargins: { top: 0.1, bottom: 0.1 },
      },
      timeScale: {
        borderColor: "#30363d",
        timeVisible: true,
        secondsVisible: true,
      },
      width: containerRef.current.clientWidth,
      height: 300,
    });

    polySeries.current = chart.addLineSeries({
      color: "#58a6ff",
      lineWidth: 2,
      lineStyle: LineStyle.Solid,
      title: "Polymarket YES",
      priceFormat: { type: "price", precision: 3, minMove: 0.001 },
    });

    kalshiSeries.current = chart.addLineSeries({
      color: "#3fb950",
      lineWidth: 2,
      lineStyle: LineStyle.Solid,
      title: "Kalshi YES",
      priceFormat: { type: "price", precision: 3, minMove: 0.001 },
    });

    chartRef.current = chart;

    const ro = new ResizeObserver(() => {
      chart.applyOptions({ width: containerRef.current!.clientWidth });
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
    };
  }, []);

  // Load historical data
  useEffect(() => {
    if (!polySeries.current || !kalshiSeries.current || !history.length) return;
    const polyData: LineData[] = history.map((p) => ({
      time: p.time as LineData["time"],
      value: p.poly_yes,
    }));
    const kalshiData: LineData[] = history.map((p) => ({
      time: p.time as LineData["time"],
      value: p.kalshi_yes,
    }));
    polySeries.current.setData(polyData);
    kalshiSeries.current.setData(kalshiData);
    chartRef.current?.timeScale().fitContent();
  }, [history]);

  // Stream live ticks
  useEffect(() => {
    if (!live || !polySeries.current || !kalshiSeries.current) return;
    polySeries.current.update({ time: live.time as LineData["time"], value: live.poly_yes });
    kalshiSeries.current.update({ time: live.time as LineData["time"], value: live.kalshi_yes });
  }, [live]);

  return (
    <div className="rounded-lg border border-border overflow-hidden">
      <div className="px-4 py-2 flex items-center gap-4 bg-surface border-b border-border text-sm">
        <span className="font-semibold text-white">{slug}</span>
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-accent inline-block" /> Polymarket YES</span>
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-green-arb inline-block" /> Kalshi YES</span>
      </div>
      <div ref={containerRef} className="w-full" />
    </div>
  );
}
