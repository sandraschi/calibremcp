'use client';

import { useState } from 'react';

import { getBookCoverUrl } from '@/common/api';

/** Small cover; an empty tile when the book has none. `className` sets the size. */
export function CoverThumb({
  bookId,
  alt,
  className,
  onClick,
}: {
  bookId: number;
  alt: string;
  className: string;
  onClick?: () => void;
}) {
  const [missing, setMissing] = useState(false);
  if (missing) {
    return (
      <div
        className={`${className} flex items-center justify-center text-center text-[10px] leading-tight text-slate-400`}
        onClick={onClick}
      >
        No cover
      </div>
    );
  }
  return (
    <img
      src={getBookCoverUrl(bookId)}
      alt={alt}
      className={className}
      loading="lazy"
      onClick={onClick}
      onError={() => setMissing(true)}
    />
  );
}
