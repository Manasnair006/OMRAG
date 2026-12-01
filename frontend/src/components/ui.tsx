import { FileText, FileType, Image, AudioLines, Sparkle } from "lucide-react";
import type { Modality } from "../api/types";
const M = { pdf: { I: FileText, c: "bg-accent-soft text-accent-text", l: "PDF" }, docx: { I: FileType, c: "bg-navy text-aqua", l: "DOCX" }, image: { I: Image, c: "bg-primary-soft text-primary", l: "Image" }, audio: { I: AudioLines, c: "bg-gold/20 text-text", l: "Audio" } } as const;
export function ModalityBadge({ type }: { type: Modality }) {
  const { I, c, l } = M[type];
  return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${c}`}><I size={12} aria-hidden />{l}</span>;
}
export function ScoreBar({ score }: { score: number }) {
  return <div className="flex items-center gap-2" role="img" aria-label={`Relevance ${score.toFixed(2)} of 1`}>
    <div className="h-1.5 w-20 rounded-full bg-surface-2"><div className="h-full rounded-full bg-accent" style={{ width: `${score * 100}%` }} /></div>
    <span className="font-mono text-xs text-text-muted">{score.toFixed(2)}</span></div>;
}
export function CitationChip({ n, onClick }: { n: number; onClick: () => void }) {
  return <button onClick={onClick} aria-label={`Citation ${n}`} className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-accent px-1.5 align-baseline text-xs font-bold text-white hover:opacity-90">{n}</button>;
}
export function Logo() {
  return <div className="flex items-center gap-2.5">
    <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden><circle cx="16" cy="16" r="13" fill="none" stroke="var(--primary)" strokeWidth="2"/><circle cx="16" cy="16" r="8" fill="none" stroke="var(--primary)" strokeOpacity=".5" strokeWidth="1.5"/><path d="M16 8l1.6 6.4L24 16l-6.4 1.6L16 24l-1.6-6.4L8 16l6.4-1.6z" fill="var(--gold)"/></svg>
    <div className="max-md:hidden"><div className="text-lg font-extrabold leading-none tracking-wide">OMRAG</div><div className="text-[10px] text-text-muted">Offline. Multimodal. Verifiable.</div></div></div>;
}
export const Rings = () => <svg className="pointer-events-none absolute inset-0 m-auto h-[520px] w-[520px]" viewBox="0 0 200 200" aria-hidden>
  {[30, 52, 74, 96].map((r, i) => <circle key={r} cx="100" cy="100" r={r} fill="none" stroke="var(--primary)" strokeOpacity={0.12 - i * 0.02} strokeWidth="1"/>)}</svg>;
export const Sparkles = () => <Sparkle size={18} className="relative text-gold" fill="currentColor" aria-hidden />;
