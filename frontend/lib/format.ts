export const rupees = (n: number) => {
  const v = Number(n || 0);
  return (v < 0 ? "−₹" : "₹") + Math.abs(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
};

export const rupeesShort = (n: number) => "₹" + Math.round(Number(n || 0)).toLocaleString("en-IN");

export function periodLabel(p?: string) {
  if (!p || !/^\d{4}-\d{2}$/.test(p)) return p ?? "";
  const [y, m] = p.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleString("en-IN", { month: "long", year: "numeric" });
}

export const fileName = (path: string) => path.split("/").pop() ?? path;

export function clockTime(at: number) {
  return new Date(at * 1000).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
