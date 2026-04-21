interface Props {
  label: string;
  value: string | number;
  sub?: string;
  positive?: boolean;
  negative?: boolean;
}

export function StatCard({ label, value, sub, positive, negative }: Props) {
  const color = positive ? "text-green-arb" : negative ? "text-red-arb" : "text-white";
  return (
    <div className="bg-surface border border-border rounded-lg p-4 flex flex-col gap-1">
      <span className="text-xs text-[#8b949e] uppercase tracking-wider">{label}</span>
      <span className={`text-2xl font-bold ${color}`}>{value}</span>
      {sub && <span className="text-xs text-[#8b949e]">{sub}</span>}
    </div>
  );
}
