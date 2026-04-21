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

export function TradeRow({ trade }: { trade: Trade }) {
  const isOpen = trade.status === "open";
  const profit = trade.actual_profit ?? trade.expected_profit;
  const profitColor = profit >= 0 ? "text-green-arb" : "text-red-arb";
  const statusColor = isOpen ? "text-accent" : profit >= 0 ? "text-green-arb" : "text-red-arb";

  return (
    <tr className="border-b border-border hover:bg-white/5 text-sm">
      <td className="px-3 py-2 text-[#8b949e]">#{trade.id}</td>
      <td className="px-3 py-2 max-w-[200px] truncate" title={trade.market_slug}>{trade.market_slug}</td>
      <td className="px-3 py-2">
        <span className="text-xs bg-surface border border-border rounded px-1.5 py-0.5">
          buy {trade.buy_on}
        </span>
      </td>
      <td className="px-3 py-2">{(trade.poly_price * 100).toFixed(1)}¢</td>
      <td className="px-3 py-2">{(trade.kalshi_price * 100).toFixed(1)}¢</td>
      <td className="px-3 py-2">{(trade.spread * 100).toFixed(1)}¢</td>
      <td className={`px-3 py-2 font-semibold ${profitColor}`}>
        {isOpen ? `~$${profit.toFixed(3)}` : `$${profit.toFixed(3)}`}
      </td>
      <td className={`px-3 py-2 uppercase text-xs font-semibold ${statusColor}`}>{trade.status}</td>
    </tr>
  );
}
