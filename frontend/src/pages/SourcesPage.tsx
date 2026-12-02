import { useEffect, useRef, useState, type FormEvent } from "react";
import { ChevronLeft, ChevronRight, FileSearch, Image as ImageIcon, Search } from "lucide-react";
import {
  ApiError,
  getDocxText,
  getFile,
  getSource,
  getTranscript,
  listFiles,
  mediaUrl,
  searchImages,
} from "../api/client";
import type {
  DocumentItem,
  DocxTextResponse,
  ImageSearchResult,
  SourceDetail,
  TranscriptResponse,
} from "../api/types";
import { useUI } from "../store/uiStore";
import { ModalityBadge } from "../components/ui";
import { fmtTime } from "../utils/citations";

export function SourcesPage() {
  const { sourceTarget, clearSourceTarget } = useUI();
  const [files, setFiles] = useState<DocumentItem[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null);
  const [chunkDetail, setChunkDetail] = useState<SourceDetail | null>(null);
  const [page, setPage] = useState(1);
  const [pdfMode, setPdfMode] = useState<"page" | "raw">("page");
  const [transcript, setTranscript] = useState<TranscriptResponse | null>(null);
  const [docxText, setDocxText] = useState<DocxTextResponse | null>(null);
  const [bbox, setBbox] = useState<number[] | null>(null);
  const [seekTo, setSeekTo] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [imgQuery, setImgQuery] = useState("");
  const [imgResults, setImgResults] = useState<ImageSearchResult[]>([]);
  const [imgSearching, setImgSearching] = useState(false);
  const [imgError, setImgError] = useState<string | null>(null);

  const audioRef = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    listFiles()
      .then(setFiles)
      .catch(() => {});
  }, []);

  async function openDocument(docId: string, opts?: { page?: number | null; startTime?: number | null; bbox?: number[] | null; keepChunk?: boolean }) {
    setError(null);
    setTranscript(null);
    setDocxText(null);
    if (!opts?.keepChunk) setChunkDetail(null);
    setBbox(opts?.bbox ?? null);
    setSeekTo(opts?.startTime ?? null);
    try {
      const doc = await getFile(docId);
      setSelectedDoc(doc);
      setPage(Math.max(1, opts?.page ?? 1));
      if (doc.modality === "audio" && doc.status === "indexed") {
        getTranscript(doc.doc_id)
          .then(setTranscript)
          .catch(() => {});
      } else if (doc.modality === "docx") {
        getDocxText(doc.doc_id)
          .then(setDocxText)
          .catch(() => {});
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not load file.");
    }
  }

  useEffect(() => {
    if (!sourceTarget) return;
    const t = sourceTarget;
    clearSourceTarget();
    (async () => {
      if (t.chunkId) {
        try {
          const detail = await getSource(t.chunkId);
          setChunkDetail(detail);
          await openDocument(detail.doc_id, {
            page: detail.page ?? t.page,
            startTime: detail.start_time ?? t.startTime,
            bbox: detail.bbox ?? t.bbox,
            keepChunk: true,
          });
          return;
        } catch (e) {
          setError(e instanceof ApiError ? e.message : "Could not load chunk.");
        }
      }
      if (t.docId) {
        await openDocument(t.docId, {
          page: t.page,
          startTime: t.startTime,
          bbox: t.bbox,
        });
      }
    })();
  }, [sourceTarget]);

  const jumpAudio = (sec: number) => {
    setSeekTo(sec);
    if (audioRef.current) {
      audioRef.current.currentTime = sec;
      audioRef.current.play().catch(() => {});
    }
  };

  async function onImageSearch(e: FormEvent) {
    e.preventDefault();
    if (!imgQuery.trim()) return;
    setImgSearching(true);
    setImgError(null);
    try {
      const res = await searchImages(imgQuery.trim(), 8);
      setImgResults(res.results);
    } catch (err) {
      setImgError(err instanceof ApiError ? err.message : "Image search failed.");
      setImgResults([]);
    } finally {
      setImgSearching(false);
    }
  }

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden p-6">
      <div className="mx-auto flex min-h-0 w-full max-w-6xl flex-1 flex-col gap-5">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold">Sources & Visual Search</h1>
            <p className="text-sm text-text-muted">
              Inspect cited PDF pages, OCR regions, audio timestamps, Word text, or search images by description.
            </p>
          </div>
          <form onSubmit={onImageSearch} className="flex w-full max-w-md gap-2">
            <input
              value={imgQuery}
              onChange={(e) => setImgQuery(e.target.value)}
              placeholder="CLIP image search (e.g. white van, gate pass)…"
              className="flex-1 rounded-ctl border border-border bg-surface px-3 py-1.5 text-sm"
            />
            <button
              type="submit"
              disabled={imgSearching || !imgQuery.trim()}
              className="flex items-center gap-1 rounded-ctl bg-primary px-3 py-1.5 text-sm font-semibold text-on-primary disabled:opacity-50"
            >
              <Search size={14} />
              {imgSearching ? "Searching…" : "Images"}
            </button>
          </form>
        </div>

        {imgError && (
          <div className="card border-warning/40 bg-warning/10 p-3 text-sm text-warning">
            {imgError}
          </div>
        )}

        {imgResults.length > 0 && (
          <div className="card p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="flex items-center gap-1.5 text-sm font-bold">
                <ImageIcon size={15} className="text-primary" />
                Image Search Results ({imgResults.length})
              </h2>
              <button
                onClick={() => setImgResults([])}
                className="text-xs text-text-muted hover:text-text"
              >
                Clear
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {imgResults.map((img) => (
                <button
                  key={img.doc_id}
                  onClick={() => openDocument(img.doc_id)}
                  className="overflow-hidden rounded-ctl border border-border bg-surface-2 text-left hover:border-primary"
                >
                  <img
                    src={mediaUrl(img.raw_url)}
                    alt={img.source}
                    className="h-28 w-full object-cover"
                  />
                  <div className="flex items-center justify-between px-2 py-1.5 text-xs">
                    <span className="truncate font-semibold">{img.source}</span>
                    <span className="font-mono text-text-muted">{img.score.toFixed(2)}</span>
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div className="card border-danger/40 bg-danger/10 p-3 text-sm text-danger">{error}</div>
        )}

        <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[260px_1fr]">
          <div className="card flex min-h-0 flex-col p-3">
            <div className="mb-2 text-xs font-bold uppercase text-text-muted">
              Library Files ({files.length})
            </div>
            <div className="flex-1 space-y-1 overflow-y-auto">
              {files.map((f) => (
                <button
                  key={f.doc_id}
                  onClick={() => openDocument(f.doc_id)}
                  className={`flex w-full items-center justify-between gap-2 rounded-ctl px-2.5 py-2 text-left text-xs ${
                    selectedDoc?.doc_id === f.doc_id
                      ? "bg-primary-soft font-semibold text-primary"
                      : "hover:bg-surface-2"
                  }`}
                >
                  <span className="truncate">{f.file_name}</span>
                  <span className="shrink-0 font-mono uppercase text-[10px] text-text-muted">
                    {f.modality}
                  </span>
                </button>
              ))}
              {files.length === 0 && (
                <p className="p-2 text-xs text-text-muted">No files available.</p>
              )}
            </div>
          </div>

          <div className="card flex min-h-0 flex-col overflow-y-auto p-4">
            {!selectedDoc ? (
              <div className="flex flex-1 flex-col items-center justify-center text-center text-text-muted">
                <FileSearch size={36} className="mb-2 text-primary/60" />
                <p className="font-semibold text-text">Select a document or click “Inspect in Sources”</p>
                <p className="mt-1 text-sm">
                  View rendered PDF pages, bounding-box OCR highlights, audio transcripts, or Word extracts.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
                  <div className="flex items-center gap-2">
                    <h2 className="text-lg font-bold">{selectedDoc.file_name}</h2>
                    <ModalityBadge type={selectedDoc.modality} />
                  </div>
                  {selectedDoc.modality === "pdf" && (
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => setPdfMode(pdfMode === "page" ? "raw" : "page")}
                        className="rounded-ctl border border-border px-2.5 py-1 text-xs font-semibold hover:bg-surface-2"
                      >
                        {pdfMode === "page" ? "Open Raw PDF" : "Page Image View"}
                      </button>
                      {pdfMode === "page" && (
                        <div className="flex items-center gap-1 font-mono text-xs">
                          <button
                            disabled={page <= 1}
                            onClick={() => setPage((p) => Math.max(1, p - 1))}
                            className="rounded-ctl border border-border p-1 disabled:opacity-40"
                            aria-label="Previous page"
                          >
                            <ChevronLeft size={14} />
                          </button>
                          <span className="px-2">
                            Page {page} / {selectedDoc.page_count ?? "?"}
                          </span>
                          <button
                            disabled={
                              selectedDoc.page_count != null && page >= selectedDoc.page_count
                            }
                            onClick={() => setPage((p) => p + 1)}
                            className="rounded-ctl border border-border p-1 disabled:opacity-40"
                            aria-label="Next page"
                          >
                            <ChevronRight size={14} />
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {chunkDetail && (
                  <div className="rounded-ctl border border-primary/40 bg-primary-soft/40 p-3 text-sm">
                    <div className="mb-1 flex items-center justify-between text-xs font-bold text-primary">
                      <span>Cited Passage</span>
                      <span className="font-mono">
                        {chunkDetail.page ? `page ${chunkDetail.page}` : ""}
                        {chunkDetail.start_time != null
                          ? ` ${fmtTime(chunkDetail.start_time)}–${fmtTime(
                              chunkDetail.end_time ?? chunkDetail.start_time
                            )}`
                          : ""}
                      </span>
                    </div>
                    <p className="whitespace-pre-wrap leading-relaxed">{chunkDetail.text}</p>
                  </div>
                )}

                {selectedDoc.modality === "pdf" &&
                  (pdfMode === "page" ? (
                    <div className="flex justify-center rounded-ctl bg-surface-2 p-3">
                      <img
                        src={mediaUrl(`/api/files/${selectedDoc.doc_id}/page/${page}`)}
                        alt={`${selectedDoc.file_name} page ${page}`}
                        className="max-h-[65vh] rounded border border-border bg-white shadow"
                      />
                    </div>
                  ) : (
                    <iframe
                      title={selectedDoc.file_name}
                      src={mediaUrl(`/api/files/${selectedDoc.doc_id}/raw`)}
                      className="h-[65vh] w-full rounded-ctl border border-border"
                    />
                  ))}

                {selectedDoc.modality === "image" && (
                  <div className="flex justify-center rounded-ctl bg-surface-2 p-3">
                    <div className="relative inline-block">
                      <img
                        src={mediaUrl(`/api/files/${selectedDoc.doc_id}/raw`)}
                        alt={selectedDoc.file_name}
                        className="max-h-[65vh] rounded border border-border"
                      />
                      {bbox && bbox.length === 4 && (
                        <div
                          aria-label="Highlighted OCR region"
                          style={{
                            left: `${bbox[0] * 100}%`,
                            top: `${bbox[1] * 100}%`,
                            width: `${(bbox[2] - bbox[0]) * 100}%`,
                            height: `${(bbox[3] - bbox[1]) * 100}%`,
                          }}
                          className="pointer-events-none absolute border-2 border-accent bg-accent/15"
                        />
                      )}
                    </div>
                  </div>
                )}

                {selectedDoc.modality === "audio" && (
                  <div className="space-y-4">
                    <audio
                      ref={audioRef}
                      controls
                      className="w-full"
                      src={mediaUrl(`/api/files/${selectedDoc.doc_id}/raw`)}
                      onLoadedMetadata={() => {
                        if (seekTo != null && audioRef.current) {
                          audioRef.current.currentTime = seekTo;
                        }
                      }}
                    />
                    {transcript ? (
                      <div className="space-y-2">
                        <div className="text-xs font-bold uppercase text-text-muted">
                          Transcript {transcript.language ? `(${transcript.language})` : ""}
                        </div>
                        <ul className="max-h-80 divide-y divide-border overflow-y-auto rounded-ctl border border-border">
                          {transcript.segments.map((seg, i) => (
                            <li key={i}>
                              <button
                                onClick={() => jumpAudio(seg.start)}
                                className="flex w-full items-start gap-3 px-3 py-2 text-left text-sm hover:bg-surface-2"
                              >
                                <span className="shrink-0 font-mono text-xs font-semibold text-primary">
                                  {fmtTime(seg.start)}
                                </span>
                                <span>{seg.text}</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : (
                      <p className="text-sm text-text-muted">No transcript available.</p>
                    )}
                  </div>
                )}

                {selectedDoc.modality === "docx" && (
                  <div className="space-y-3">
                    {docxText ? (
                      docxText.pages.map((p) => (
                        <div key={p.page} className="rounded-ctl border border-border bg-bg p-4">
                          <div className="mb-1 font-mono text-xs font-bold text-text-muted">
                            Section / Page {p.page}
                          </div>
                          <div className="whitespace-pre-wrap text-sm leading-relaxed">
                            {p.text}
                          </div>
                        </div>
                      ))
                    ) : (
                      <p className="text-sm text-text-muted">Loading extracted Word text…</p>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
