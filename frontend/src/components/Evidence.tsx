import { useState } from "react";
import { ChevronDown, ExternalLink } from "lucide-react";
import type { Source } from "../api/types";
import { useUI } from "../store/uiStore";
import { ModalityBadge, ScoreBar } from "./ui";
import { fmtTime } from "../utils/citations";

const where = (s: Source) =>
  s.page
    ? `p. ${s.page}`
    : s.start_time != null
    ? `${fmtTime(s.start_time)}–${fmtTime(s.end_time ?? s.start_time)}`
    : s.bbox
    ? "region"
    : "";

function mark(text: string, q: string) {
  const words = q
    .toLowerCase()
    .split(/\W+/)
    .filter((w) => w.length > 3);
  if (!words.length) return text;
  const escaped = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  return text.split(new RegExp(`(${escaped.join("|")})`, "gi")).map((p, i) =>
    words.includes(p.toLowerCase()) ? (
      <mark key={i} className="rounded bg-accent-soft px-0.5 text-text">
        {p}
      </mark>
    ) : (
      p
    )
  );
}

export function Evidence({
  sources,
  question,
  flash,
}: {
  sources: Source[];
  question: string;
  flash: number | null;
}) {
  const [open, setOpen] = useState(true);
  const [exp, setExp] = useState<number | null>(null);
  const openSource = useUI((s) => s.openSource);

  if (!sources.length) return null;

  return (
    <section className="mt-3" aria-label="Evidence">
      <button
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex items-center gap-1 text-sm font-semibold text-primary"
      >
        <ChevronDown size={16} className={open ? "" : "-rotate-90"} />
        Evidence ({sources.length})
      </button>
      {open && (
        <ul className="mt-2 divide-y divide-border rounded-ctl border border-border">
          {sources.map((s, i) => (
            <li key={s.chunk_id ?? i} id={`ev-${i + 1}`} className={flash === i + 1 ? "flash" : ""}>
              <button
                onClick={() => setExp(exp === i ? null : i)}
                aria-expanded={exp === i}
                className="flex w-full flex-wrap items-center gap-3 px-3 py-2 text-left text-sm hover:bg-surface-2"
              >
                <span className="font-mono text-xs font-bold text-accent-text">[{i + 1}]</span>
                <span className="font-semibold">{s.source}</span>
                <ModalityBadge type={s.type} />
                <span className="font-mono text-xs text-text-muted">{where(s)}</span>
                <span className="ml-auto">
                  <ScoreBar score={s.score} />
                </span>
              </button>
              {exp === i && (
                <div className="bg-surface-2 px-4 py-3 text-sm leading-relaxed">
                  <p>{mark(s.text, question)}</p>
                  {(s.chunk_id || s.doc_id) && (
                    <div className="mt-2 flex justify-end">
                      <button
                        type="button"
                        onClick={() =>
                          openSource({
                            chunkId: s.chunk_id,
                            docId: s.doc_id,
                            page: s.page,
                            startTime: s.start_time,
                            bbox: s.bbox,
                          })
                        }
                        className="inline-flex items-center gap-1 rounded-ctl border border-border bg-surface px-2.5 py-1 text-xs font-semibold text-primary hover:bg-primary-soft"
                      >
                        <ExternalLink size={12} />
                        Inspect in Sources
                      </button>
                    </div>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
