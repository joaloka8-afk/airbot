import { useCallback, useEffect, useRef, useState } from "react";
import { PriceChart } from "./components/PriceChart";
import { StatCard } from "./components/StatCard";
import { TradeRow } from "./components/TradeRow";
import { TradeFlash } from "./components/TradeFlash";
import { useWebSocket } from "./hooks/useWebSocket";

interface BotState {
  running: boolean;
  starting_balance: number;
  current_balance: number;
  total_trades: number;
  winning_trades: number;
  total_profit: number;
  win_rate: number;
}

interface PricePoint {
  time: number;
  poly_yes: number;
  kalshi_yes: number;
}

interface Trade {
  id: number;
  created_at: string;
  market_slug: string;
  buy_on: string;
  spread: number;
  expected_profit: number;
  actual_profit: number | null;
  status: string;
  poly_price: number;
  kalshi_price: number;
}

interface Flash {
  id: number;
  slug: string;
  spread: number;
  profit: number;
}

const API = "";   // same-origin in prod; Vite proxy handles dev

export default function App() {
  const [state, setState] = useState<BotState | null>(null);
  const [trades, setTrades] = useState<Trade[]>([]);
  const [slugs, setSlugs] = useState<string[]>([]);
  const [activeSlug, setActiveSlug] = useState<string>("");
  const [history, setHistory] = useState<PricePoint[]>([]);
  const [livePrice, setLivePrice] = useState<PricePoint | null>(null);
  const [flashes, setFlashes] = useState<Flash[]>([]);
  const [connected, setConnected] = useState(false);
  const flashId = useRef(0);

  // Fetch initial data
  useEffect(() => {
    fetch(`${API}/api/state`).then((r) => r.json()).then(setState);
    fetch(`${API}/api/trades?limit=50`).then((r) => r.json()).then(setTrades);
    fetch(`${API}/api/prices/slugs`).then((r) => r.json()).then((s: string[]) => {
      setSlugs(s);
      if (s.length) setActiveSlug(s[0]);
    });
  }, []);

  // Load price history when slug changes
  useEffect(() => {
    if (!activeSlug) return;
    fetch(`${API}/api/prices/${activeSlug}?minutes=60`)
      .then((r) => r.json())
      .then(setHistory);
  }, [activeSlug]);

  // WebSocket handler
  const handleWsMessage = useCallback((event: { type: string; data: unknown }) => {
    setConnected(true);
    if (event.type === "price") {
      const d = event.data as { slug: string; ts: number; poly_yes: number; kalshi_yes: number };
      if (d.slug === activeSlug) {
        setLivePrice({ time: d.ts, poly_yes: d.poly_yes, kalshi_yes: d.kalshi_yes });
      }
      // refresh state occasionally
      fetch(`${API}/api/state`).then((r) => r.json()).then(setState);
    }
    if (event.type === "trade") {
      const d = event.data as Trade & { slug: string; expected_profit: number };
      setTrades((prev) => [
        {
          id: d.id,
          created_at: new Date().toISOString(),
          market_slug: d.slug,
          buy_on: "poly",
          spread: d.spread,
          expected_profit: d.expected_profit,
          actual_profit: null,
          status: d.status,
          poly_price: 0,
          kalshi_price: 0,
        },
        ...prev.slice(0, 49),
      ]);
      setFlashes((prev) => [
        ...prev,
        { id: ++flashId.current, slug: d.slug, spread: d.spread, profit: d.expected_profit },
      ]);
    }
  }, [activeSlug]);

  useWebSocket(handleWsMessage);

  const toggleBot = async () => {
    const endpoint = state?.running ? "/api/bot/stop" : "/api/bot/start";
    await fetch(`${API}${endpoint}`, { method: "POST" });
    fetch(`${API}/api/state`).then((r) => r.json()).then(setState);
  };

  const pnl = state ? state.current_balance - state.starting_balance : 0;
  const pnlColor = pnl >= 0 ? "text-green-arb" : "text-red-arb";

  return (
    <div className="min-h-screen bg-bg text-white">
      {/* Header */}
      <header className="border-b border-border px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-xl font-bold tracking-tight">AIRBOT</span>
          <span className="text-xs text-[#8b949e] border border-border rounded px-1.5 py-0.5">POLY × KALSHI</span>
          <span
            className={`text-xs rounded px-1.5 py-0.5 border ${
              connected ? "text-green-arb border-green-arb/30 bg-green-arb/10" : "text-[#8b949e] border-border"
            }`}
          >
            {connected ? "LIVE" : "CONNECTING..."}
          </span>
        </div>
        <button
          onClick={toggleBot}
          className={`px-4 py-1.5 rounded text-sm font-semibold transition-colors ${
            state?.running
              ? "bg-red-arb/20 border border-red-arb/50 text-red-arb hover:bg-red-arb/30"
              : "bg-green-arb/20 border border-green-arb/50 text-green-arb hover:bg-green-arb/30"
          }`}
        >
          {state?.running ? "STOP BOT" : "START BOT"}
        </button>
      </header>

      <main className="px-6 py-6 space-y-6 max-w-[1400px] mx-auto">
        {/* Stats row */}
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
          <StatCard label="Balance" value={`$${(state?.current_balance ?? 200).toFixed(2)}`} />
          <StatCard
            label="P&L"
            value={`${pnl >= 0 ? "+" : ""}$${pnl.toFixed(2)}`}
            positive={pnl > 0}
            negative={pnl < 0}
          />
          <StatCard label="Total Trades" value={state?.total_trades ?? 0} />
          <StatCard label="Win Rate" value={`${state?.win_rate ?? 0}%`} positive={(state?.win_rate ?? 0) > 50} />
          <StatCard label="Total Profit" value={`$${(state?.total_profit ?? 0).toFixed(3)}`} positive={(state?.total_profit ?? 0) > 0} />
          <StatCard label="Status" value={state?.running ? "RUNNING" : "IDLE"} positive={state?.running} />
        </div>

        {/* Chart + slug selector */}
        <div className="space-y-2">
          <div className="flex gap-2 flex-wrap">
            {slugs.map((s) => (
              <button
                key={s}
                onClick={() => setActiveSlug(s)}
                className={`text-xs px-3 py-1 rounded border transition-colors ${
                  s === activeSlug
                    ? "border-accent text-accent bg-accent/10"
                    : "border-border text-[#8b949e] hover:border-accent/50"
                }`}
              >
                {s}
              </button>
            ))}
          </div>
          {activeSlug ? (
            <PriceChart slug={activeSlug} history={history} live={livePrice} />
          ) : (
            <div className="h-[316px] rounded-lg border border-border flex items-center justify-center text-[#8b949e]">
              Waiting for price data...
            </div>
          )}
        </div>

        {/* Trade table */}
        <div className="rounded-lg border border-border overflow-hidden">
          <div className="px-4 py-2 bg-surface border-b border-border text-sm font-semibold">
            Recent Trades
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="text-xs text-[#8b949e] border-b border-border">
                  <th className="px-3 py-2 text-left">#</th>
                  <th className="px-3 py-2 text-left">Market</th>
                  <th className="px-3 py-2 text-left">Direction</th>
                  <th className="px-3 py-2 text-left">Poly</th>
                  <th className="px-3 py-2 text-left">Kalshi</th>
                  <th className="px-3 py-2 text-left">Spread</th>
                  <th className="px-3 py-2 text-left">Profit</th>
                  <th className="px-3 py-2 text-left">Status</th>
                </tr>
              </thead>
              <tbody>
                {trades.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-3 py-8 text-center text-[#8b949e]">
                      No trades yet — start the bot to begin scanning
                    </td>
                  </tr>
                ) : (
                  trades.map((t) => <TradeRow key={t.id} trade={t} />)
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>

      <TradeFlash flashes={flashes} />
    </div>
  );
}
