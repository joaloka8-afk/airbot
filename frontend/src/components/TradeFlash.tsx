/**
 * Toast-style notification that slides in when a new arb trade fires.
 */
import { useEffect, useState } from "react";

interface Flash {
  id: number;
  slug: string;
  spread: number;
  profit: number;
}

export function TradeFlash({ flashes }: { flashes: Flash[] }) {
  return (
    <div className="fixed bottom-6 right-6 flex flex-col gap-2 z-50">
      {flashes.map((f) => (
        <FlashItem key={f.id} flash={f} />
      ))}
    </div>
  );
}

function FlashItem({ flash }: { flash: Flash }) {
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    const t = setTimeout(() => setVisible(false), 4000);
    return () => clearTimeout(t);
  }, []);

  if (!visible) return null;

  return (
    <div className="bg-green-arb/20 border border-green-arb/50 rounded-lg px-4 py-3 text-sm shadow-xl animate-pulse-once">
      <div className="font-semibold text-green-arb">ARB TRADE FIRED</div>
      <div className="text-[#e6edf3] truncate max-w-[240px]">{flash.slug}</div>
      <div className="text-[#8b949e]">
        spread {(flash.spread * 100).toFixed(1)}¢ — exp. +${flash.profit.toFixed(3)}
      </div>
    </div>
  );
}
