/** GSTIN check digit, for instant feedback while typing. The backend validates again; this only helps the reviewer. */
const CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";

function expectedCheck(body: string) {
  let acc = 0;
  [...body].reverse().forEach((ch, i) => {
    const v = CHARS.indexOf(ch) * (i % 2 === 0 ? 2 : 1);
    acc += Math.floor(v / 36) + (v % 36);
  });
  return CHARS[(36 - (acc % 36)) % 36];
}

export function checkGstin(raw: string, states?: Record<string, string>): { ok: boolean; reason: string } {
  const g = raw.trim().toUpperCase();
  if (!g) return { ok: false, reason: "empty" };
  if (g.length !== 15) return { ok: false, reason: `${g.length} of 15 characters` };
  if ([...g].some((c) => !CHARS.includes(c))) return { ok: false, reason: "letters and digits only" };
  if (states && !states[g.slice(0, 2)]) return { ok: false, reason: `unknown state code ${g.slice(0, 2)}` };
  if (!(/^[A-Z]{5}$/.test(g.slice(2, 7)) && /^\d{4}$/.test(g.slice(7, 11)) && /^[A-Z]$/.test(g[11]) && g[13] === "Z"))
    return { ok: false, reason: "does not follow the PAN-based pattern" };
  const want = expectedCheck(g.slice(0, 14));
  if (want !== g[14]) return { ok: false, reason: `check digit should be ${want}` };
  return { ok: true, reason: states ? `valid, ${states[g.slice(0, 2)]}` : "valid" };
}
