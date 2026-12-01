export type Part = { kind: "text"; text: string } | { kind: "cite"; n: number };
export function parseCitations(s: string): Part[] {
  const out: Part[] = []; let last = 0;
  for (const m of s.matchAll(/\[(\d+)\]/g)) {
    if (m.index! > last) out.push({ kind: "text", text: s.slice(last, m.index) });
    out.push({ kind: "cite", n: +m[1] }); last = m.index! + m[0].length;
  }
  if (last < s.length) out.push({ kind: "text", text: s.slice(last) });
  return out;
}
export const fmtTime = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
