import { usePathname } from 'next/navigation';

/** True in the installed desktop app, whose pages are a static export served by the backend. */
export const IS_DESKTOP = process.env.NEXT_PUBLIC_DESKTOP === '1';

export const BACKEND_HINT = IS_DESKTOP
  ? 'Close Calibre MCP and start it again.'
  : 'From repo root run webapp\\start.ps1 (backend 10720, frontend 10721).';

/**
 * Id of a detail page. The static export has one page per kind (built for id 0), which the
 * backend serves for every id, so there the real id is in the address.
 */
export function useDetailId(id: string): string {
  const pathname = usePathname();
  return IS_DESKTOP ? (pathname.split('/').filter(Boolean).pop() ?? id) : id;
}
