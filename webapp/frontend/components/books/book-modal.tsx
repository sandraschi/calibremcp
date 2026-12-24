'use client';

import {
  type Book,
  fetchBookMetadataOnline,
  getBook,
  getBookCoverUrl,
  getBookReaderUrl,
  openBookViewer,
  ratingToFiveStarCount,
} from '@/common/api';
import {
  buildBookExternalLinks,
  isTvTropesFleetMirrorEnabled,
  isTvTropesViaConfigured,
  ragToolHref,
} from '@/common/book-external-links';
import { AuthorLinks } from '@/components/authors/author-links';
import { BookManagePanel } from '@/components/books/book-manage-panel';
import { CollectionWorks } from '@/components/books/collection-works';
import {
  BookOpen,
  ExternalLink,
  Eye,
  FileText,
  FlaskConical,
  Globe,
  Maximize2,
  Microscope,
  RefreshCw,
  Search,
  X,
} from 'lucide-react';
import Link from 'next/link';
import { useEffect, useState } from 'react';

interface BookModalProps {
  book: Book;
  onClose: () => void;
}

export function BookModal({ book, onClose }: BookModalProps) {
  const [details, setDetails] = useState<Book | null>(null);
  const [loading, setLoading] = useState(true);
  const [readLoading, setReadLoading] = useState(false);
  const [readError, setReadError] = useState<string | null>(null);
  const [coverError, setCoverError] = useState(false);
  const [coverBust, setCoverBust] = useState(0);
  const [fetchMetaLoading, setFetchMetaLoading] = useState(false);
  const [fetchMetaMessage, setFetchMetaMessage] = useState<string | null>(null);
  const [fetchMetaError, setFetchMetaError] = useState<string | null>(null);
  const [showEmbeddedReader, setShowEmbeddedReader] = useState(false);

  useEffect(() => {
    getBook(book.id)
      .then(setDetails)
      .catch(() => setDetails(book))
      .finally(() => setLoading(false));
  }, [book.id, book]);

  const handleRead = async () => {
    setReadLoading(true);
    setReadError(null);
    try {
      await openBookViewer(book.id);
      onClose();
    } catch (e) {
      setReadError(e instanceof Error ? e.message : 'Failed to open book');
    } finally {
      setReadLoading(false);
    }
  };

  const handleFetchMetadata = async () => {
    setFetchMetaLoading(true);
    setFetchMetaError(null);
    setFetchMetaMessage(null);
    try {
      const res = await fetchBookMetadataOnline(book.id, {
        includeCover: true,
      });
      if (!res.success) {
        setFetchMetaError(res.error ?? 'Metadata download failed');
        return;
      }
      setFetchMetaMessage(res.message ?? 'Metadata updated.');
      const fresh = await getBook(book.id);
      setDetails(fresh);
      setCoverBust((n) => n + 1);
      setCoverError(false);
    } catch (e) {
      setFetchMetaError(e instanceof Error ? e.message : 'Request failed');
    } finally {
      setFetchMetaLoading(false);
    }
  };

  const displayBook = details ?? book;
  const tags =
    displayBook.tags?.map((t) =>
      typeof t === 'string' ? t : ((t as { name?: string }).name ?? String(t)),
    ) ?? [];
  const description = displayBook.comments ?? displayBook.description ?? '';
  const seriesName =
    typeof displayBook.series === 'string'
      ? displayBook.series
      : (displayBook.series as { name?: string })?.name;
  const formats =
    displayBook.formats
      ?.map((f) => (typeof f === 'string' ? f : ((f as { format?: string }).format ?? '')))
      .filter(Boolean) ?? [];

  const externalLinks = buildBookExternalLinks(displayBook);
  const firstAuthor =
    displayBook.authors?.[0] == null
      ? ''
      : typeof displayBook.authors[0] === 'string'
        ? displayBook.authors[0]
        : ((displayBook.authors[0] as { name?: string }).name ?? '');
  const ragMetadataQuery = [displayBook.title, firstAuthor].filter(Boolean).join(' ').trim();

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-slate-950"
      onClick={onClose}
    >
      <div
        className="border border-slate-600 rounded-lg shadow-2xl max-w-5xl w-full max-h-[90vh] overflow-hidden flex flex-col"
        style={{ backgroundColor: '#1e293b' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-col md:flex-row p-0 overflow-auto flex-1 min-h-0">
          {/* Column 1: Cover */}
          <div className="w-full md:w-64 p-6 bg-slate-900/40 flex-shrink-0 border-b md:border-b-0 md:border-r border-slate-700">
            <div className="sticky top-0">
              {!coverError ? (
                <img
                  src={`${getBookCoverUrl(book.id)}${coverBust ? `?v=${coverBust}` : ''}`}
                  alt={book.title}
                  className="w-full aspect-[2/3] object-cover rounded shadow-lg bg-slate-700"
                  onError={() => setCoverError(true)}
                />
              ) : (
                <div className="w-full aspect-[2/3] rounded bg-slate-700 flex items-center justify-center text-slate-500 text-sm">
                  No Cover
                </div>
              )}

              <div className="mt-8 flex flex-col gap-3">
                <button
                  type="button"
                  onClick={handleRead}
                  disabled={readLoading}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 bg-amber text-slate-900 font-bold rounded-md hover:bg-amber/90 disabled:opacity-50 transition-colors shadow-lg"
                >
                  <BookOpen className="w-5 h-5" />
                  {readLoading ? 'Opening...' : 'Read book (Desktop)'}
                </button>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setShowEmbeddedReader(true)}
                    className="inline-flex items-center justify-center gap-1.5 px-3 py-2.5 bg-amber/15 text-amber border border-amber/50 font-semibold rounded-md hover:bg-amber/25 transition-colors shadow text-xs"
                    title="Open reader inside this window"
                  >
                    <Eye className="w-4 h-4 text-amber shrink-0" />
                    Read Here
                  </button>
                  <a
                    href={getBookReaderUrl(book.id)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center justify-center gap-1.5 px-3 py-2.5 bg-slate-800 text-amber font-semibold rounded-md hover:bg-slate-700 border border-amber/40 transition-colors shadow text-xs"
                    title="Open in new browser tab (:8099)"
                  >
                    <ExternalLink className="w-4 h-4 text-amber shrink-0" />
                    New Tab
                  </a>
                </div>
                {readError && <p className="text-xs text-red-400 text-center">{readError}</p>}

                {!loading && (
                  <>
                    <button
                      type="button"
                      onClick={handleFetchMetadata}
                      disabled={fetchMetaLoading}
                      className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-slate-700 text-slate-100 font-medium rounded-md hover:bg-slate-600 disabled:opacity-50 transition-colors text-sm border border-slate-500"
                    >
                      <RefreshCw className={`w-4 h-4 ${fetchMetaLoading ? 'animate-spin' : ''}`} />
                      {fetchMetaLoading ? 'Downloading metadata…' : 'Download metadata (online)'}
                    </button>
                    {fetchMetaError && (
                      <p className="text-xs text-red-400 text-center leading-snug">
                        {fetchMetaError}
                      </p>
                    )}
                    {fetchMetaMessage && !fetchMetaError && (
                      <p className="text-xs text-emerald-400/90 text-center leading-snug">
                        {fetchMetaMessage}
                      </p>
                    )}
                    <p className="text-[10px] text-slate-500 text-center leading-snug">
                      Uses Calibre&apos;s tools on PATH. Close the main Calibre app if the library
                      is locked.
                    </p>
                  </>
                )}

                <button
                  type="button"
                  onClick={onClose}
                  className="w-full px-4 py-2 border border-slate-600 text-slate-300 rounded hover:bg-slate-700/50 transition-colors text-sm"
                >
                  Close
                </button>

                {!loading && (
                  <div className="pt-4 border-t border-slate-700 space-y-4">
                    <div>
                      <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-2">
                        External references
                      </p>
                      <p className="text-[10px] text-slate-500 mb-2 leading-snug">
                        Notable works may have Wikipedia articles; guessed links can 404. Search
                        links always work.
                        {isTvTropesFleetMirrorEnabled() ? (
                          <span className="block mt-1 text-emerald-500/90">
                            TV Tropes opens in fleet mirror{' '}
                            <code className="text-[9px]">tvtropes-mcp</code> (port 10965) when
                            running; Google site search if the page is not cached yet.
                          </span>
                        ) : isTvTropesViaConfigured() ? (
                          <span className="block mt-1 text-emerald-500/90">
                            TV Tropes live links use{' '}
                            <code className="text-[9px]">NEXT_PUBLIC_TVTROPES_VIA</code> (legacy
                            proxy).
                          </span>
                        ) : (
                          <span className="block mt-1">
                            Start <code className="text-[9px]">tvtropes-mcp</code> for cached TV
                            Tropes pages, or use Google site search. Optional:{' '}
                            <code className="text-[9px]">NEXT_PUBLIC_TVTROPES_MCP_URL</code> /{' '}
                            <code className="text-[9px]">NEXT_PUBLIC_TVTROPES_VIA</code> in{' '}
                            <code className="text-[9px]">env.example</code>.
                          </span>
                        )}
                      </p>
                      <div className="flex flex-col gap-1.5">
                        {externalLinks.length === 0 ? (
                          <p className="text-xs text-slate-500 italic">
                            Add ISBN or a Wikipedia identifier in Calibre for stronger matches.
                            Wikipedia / Wikidata search still works from title and author.
                          </p>
                        ) : (
                          externalLinks.map((link) => (
                            <a
                              key={link.href}
                              href={link.href}
                              target="_blank"
                              rel="noopener noreferrer"
                              onClick={(e) => e.stopPropagation()}
                              className="inline-flex items-center gap-1.5 text-xs text-amber/90 hover:text-amber border border-slate-600 rounded px-2 py-1.5 hover:bg-slate-800/80 transition-colors"
                            >
                              <ExternalLink className="w-3 h-3 shrink-0 opacity-80" />
                              <span className="truncate">{link.label}</span>
                            </a>
                          ))
                        )}
                      </div>
                    </div>

                    <div>
                      <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-2">
                        Library AI (RAG)
                      </p>
                      <p className="text-[10px] text-slate-500 mb-2 leading-snug">
                        Opens RAG with this book prefilled. Run the action there (can take 10–30s
                        for research).
                      </p>
                      <div className="flex flex-col gap-1.5">
                        <Link
                          href={ragToolHref({
                            mode: 'metadata',
                            query: ragMetadataQuery,
                          })}
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1.5 text-xs text-slate-200 border border-slate-600 rounded px-2 py-1.5 hover:bg-slate-800/80 transition-colors"
                        >
                          <Search className="w-3 h-3 shrink-0 text-amber/80" />
                          Similar in library
                        </Link>
                        <Link
                          href={ragToolHref({
                            mode: 'passages',
                            query: ragMetadataQuery,
                          })}
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1.5 text-xs text-slate-200 border border-slate-600 rounded px-2 py-1.5 hover:bg-slate-800/80 transition-colors"
                        >
                          <Search className="w-3 h-3 shrink-0 text-amber/80" />
                          Search in books (passages)
                        </Link>
                        <Link
                          href={ragToolHref({
                            mode: 'synopsis',
                            bookId: displayBook.id,
                          })}
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1.5 text-xs text-slate-200 border border-slate-600 rounded px-2 py-1.5 hover:bg-slate-800/80 transition-colors"
                        >
                          <FlaskConical className="w-3 h-3 shrink-0 text-violet-300/90" />
                          AI synopsis
                        </Link>
                        <Link
                          href={ragToolHref({
                            mode: 'research',
                            bookId: displayBook.id,
                          })}
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1.5 text-xs text-slate-200 border border-slate-600 rounded px-2 py-1.5 hover:bg-slate-800/80 transition-colors"
                        >
                          <Microscope className="w-3 h-3 shrink-0 text-emerald-300/90" />
                          Deep research
                        </Link>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Column 2: Metadata */}
          <div className="flex-1 min-w-[300px] p-6 border-b md:border-b-0 md:border-r border-slate-700 bg-slate-800/20">
            <h2 className="text-2xl font-bold text-slate-100 leading-tight">{displayBook.title}</h2>
            <div className="text-lg text-amber/90 mt-2 font-medium">
              <AuthorLinks authors={displayBook.authors ?? []} className="text-amber/90" />
            </div>

            {loading ? (
              <div className="mt-8 flex items-center gap-2 text-slate-500">
                <div className="w-4 h-4 border-2 border-amber border-t-transparent rounded-full animate-spin" />
                <span className="text-sm italic">Retrieving advanced metadata...</span>
              </div>
            ) : (
              <div className="mt-6 space-y-6">
                <div>
                  <h3 className="text-xs font-uppercase tracking-wider text-slate-500 font-bold mb-2 uppercase">
                    Core Details
                  </h3>
                  <dl className="grid grid-cols-1 gap-x-4 gap-y-2 text-sm">
                    {displayBook.rating != null && displayBook.rating > 0 && (
                      <div className="flex justify-between border-b border-slate-700/50 pb-1">
                        <dt className="text-slate-400">Rating</dt>
                        <dd className="text-amber font-mono tracking-widest text-xs">
                          {Array.from({ length: 5 }).map((_, i) => (
                            <span
                              key={i}
                              className={
                                i < ratingToFiveStarCount(displayBook.rating)
                                  ? 'text-amber'
                                  : 'text-slate-600'
                              }
                            >
                              ★
                            </span>
                          ))}
                        </dd>
                      </div>
                    )}
                    {seriesName && (
                      <div className="flex flex-col border-b border-slate-700/50 pb-1">
                        <dt className="text-slate-400 text-xs">Series</dt>
                        <dd className="text-slate-200">
                          <Link
                            href={`/books?series=${encodeURIComponent(seriesName)}`}
                            onClick={(e) => e.stopPropagation()}
                            className="text-amber-400 hover:text-amber-300 hover:underline"
                          >
                            {seriesName}
                          </Link>
                          {displayBook.series_index != null ? ` [${displayBook.series_index}]` : ''}
                        </dd>
                      </div>
                    )}
                    {displayBook.publisher && (
                      <div className="flex justify-between border-b border-slate-700/50 pb-1">
                        <dt className="text-slate-400">Publisher</dt>
                        <dd className="text-slate-200 text-right">
                          <Link
                            href={`/books?publisher=${encodeURIComponent(displayBook.publisher)}`}
                            onClick={(e) => e.stopPropagation()}
                            className="text-amber-400 hover:text-amber-300 hover:underline"
                          >
                            {displayBook.publisher}
                          </Link>
                        </dd>
                      </div>
                    )}
                    {displayBook.identifiers && (
                      <div className="flex flex-col border-b border-slate-700/50 pb-1">
                        <dt className="text-slate-400 text-xs">Identifiers</dt>
                        <dd className="text-slate-200 mt-1">
                          <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
                            {displayBook.identifiers.goodreads && (
                              <a
                                href={`https://www.goodreads.com/book/show/${displayBook.identifiers.goodreads.replace(/\D/g, '')}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                onClick={(e) => e.stopPropagation()}
                                className="text-amber-400 hover:text-amber-300 hover:underline"
                              >
                                Goodreads
                              </a>
                            )}
                            {displayBook.identifiers.amazon &&
                              (() => {
                                const asin = String(displayBook.identifiers.amazon)
                                  .replace(/^asin:/i, '')
                                  .trim();
                                return /^[A-Z0-9]{10}$/i.test(asin) ? (
                                  <a
                                    href={`https://www.amazon.com/dp/${encodeURIComponent(asin)}`}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    onClick={(e) => e.stopPropagation()}
                                    className="text-amber-400 hover:text-amber-300 hover:underline"
                                  >
                                    Amazon
                                  </a>
                                ) : null;
                              })()}
                            {displayBook.identifiers.isbn && (
                              <a
                                href={`https://openlibrary.org/isbn/${encodeURIComponent(displayBook.identifiers.isbn.replace(/[-\s]/g, ''))}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                onClick={(e) => e.stopPropagation()}
                                className="text-amber-400 hover:text-amber-300 hover:underline"
                              >
                                ISBN
                              </a>
                            )}
                            {displayBook.identifiers.doi && (
                              <a
                                href={`https://doi.org/${encodeURIComponent(displayBook.identifiers.doi.trim())}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                onClick={(e) => e.stopPropagation()}
                                className="text-amber-400 hover:text-amber-300 hover:underline"
                              >
                                DOI
                              </a>
                            )}
                            {displayBook.identifiers.openlibrary && (
                              <a
                                href={`https://openlibrary.org/search?q=${encodeURIComponent(displayBook.identifiers.openlibrary)}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                onClick={(e) => e.stopPropagation()}
                                className="text-amber-400 hover:text-amber-300 hover:underline"
                              >
                                Open Library
                              </a>
                            )}
                          </div>
                        </dd>
                      </div>
                    )}
                    {displayBook.pubdate && (
                      <div className="flex justify-between border-b border-slate-700/50 pb-1">
                        <dt className="text-slate-400">Published</dt>
                        <dd className="text-slate-200">
                          {/* Calibre stores a missing date as the year 101 */}
                          {String(displayBook.pubdate).startsWith('0101-')
                            ? 'Unknown'
                            : String(displayBook.pubdate).slice(0, 10)}
                        </dd>
                      </div>
                    )}
                  </dl>
                </div>

                {tags.length > 0 && (
                  <div>
                    <h3 className="text-xs font-uppercase tracking-wider text-slate-500 font-bold mb-2 uppercase">
                      Tags
                    </h3>
                    <div className="flex flex-wrap gap-1.5">
                      {tags.map((t, i) => (
                        <Link
                          key={i}
                          href={`/books?tag=${encodeURIComponent(t)}`}
                          onClick={(e) => e.stopPropagation()}
                          className="text-[10px] uppercase font-bold bg-slate-700 border border-slate-600 px-2 py-0.5 rounded-sm text-slate-300 hover:bg-amber/20 hover:text-amber hover:border-amber/40 transition-colors"
                        >
                          {t}
                        </Link>
                      ))}
                    </div>
                  </div>
                )}

                {formats.length > 0 && (
                  <div>
                    <h3 className="text-xs font-uppercase tracking-wider text-slate-500 font-bold mb-2 uppercase">
                      Available Formats
                    </h3>
                    <div className="flex gap-2">
                      {formats.map((f) => (
                        <span
                          key={f}
                          className="text-xs font-mono bg-amber/10 border border-amber/30 text-amber px-2 py-0.5 rounded"
                        >
                          {String(f).toUpperCase()}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {!loading && (
                  <BookManagePanel
                    bookId={displayBook.id}
                    onChanged={() => {
                      getBook(book.id)
                        .then(setDetails)
                        .catch(() => {});
                    }}
                    onDeleted={onClose}
                  />
                )}
              </div>
            )}
          </div>

          {/* Column 3: Description */}
          <div className="flex-[1.5] min-w-[350px] p-8 bg-slate-900/20">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-slate-200 flex items-center gap-2">
                <FileText className="w-4 h-4 text-amber" />
                Description & Comments
              </h3>
              {!loading && (
                <span className="text-[10px] text-slate-500 font-mono italic">
                  Source: Calibre Metadata
                </span>
              )}
            </div>

            {loading ? (
              <div className="space-y-3">
                <div className="h-4 bg-slate-700/50 rounded w-full animate-pulse" />
                <div className="h-4 bg-slate-700/50 rounded w-5/6 animate-pulse" />
                <div className="h-4 bg-slate-700/50 rounded w-4/6 animate-pulse" />
              </div>
            ) : description ? (
              <div
                className="text-sm leading-relaxed text-slate-300 prose prose-invert prose-slate max-w-none prose-p:my-2"
                dangerouslySetInnerHTML={{
                  __html: description.replace(/\n/g, '<br />'),
                }}
              />
            ) : (
              <div className="flex flex-col items-center justify-center h-full text-slate-500 italic py-12">
                <p>No description available for this volume.</p>
              </div>
            )}
          </div>
        </div>

        <CollectionWorks bookId={book.id} />
      </div>

      {/* Embedded Reader Overlay */}
      {showEmbeddedReader && (
        <div
          className="fixed inset-0 z-[150] bg-black/80 backdrop-blur-sm flex flex-col p-2 sm:p-6"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="bg-slate-900 border border-slate-700 rounded-lg shadow-2xl flex flex-col flex-1 overflow-hidden">
            {/* Header bar */}
            <div className="h-12 px-4 bg-slate-950 border-b border-slate-800 flex items-center justify-between shrink-0">
              <div className="flex items-center gap-2 overflow-hidden">
                <BookOpen className="w-4 h-4 text-amber shrink-0" />
                <span className="text-sm font-semibold text-slate-200 truncate">
                  {displayBook.title}
                </span>
                <span className="text-xs text-slate-500 hidden sm:inline">
                  — Calibre In-Browser Reader (:8099)
                </span>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <a
                  href={getBookReaderUrl(book.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="px-2.5 py-1 text-xs text-amber hover:bg-slate-800 rounded border border-amber/30 flex items-center gap-1 transition-colors"
                  title="Pop out to new tab"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Pop out</span>
                </a>
                <button
                  type="button"
                  onClick={() => setShowEmbeddedReader(false)}
                  className="p-1.5 text-slate-400 hover:text-slate-100 hover:bg-slate-800 rounded transition-colors"
                  title="Close reader"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>
            {/* Reader iframe */}
            <div className="flex-1 w-full bg-slate-950 relative">
              <iframe
                src={getBookReaderUrl(book.id)}
                title={`Reader - ${displayBook.title}`}
                className="w-full h-full border-0"
                allow="fullscreen"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
