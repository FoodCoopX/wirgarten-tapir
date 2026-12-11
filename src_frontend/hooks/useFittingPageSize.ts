import { RefObject, useEffect, useRef, useState } from "react";

const MIN_PAGE_SIZE = 10;
const MAX_PAGE_SIZE = 50;
const RESIZE_DELAY_MS = 200;

interface UseFittingPageSizeParams {
  containerRef: RefObject<HTMLElement | null>;
  rowHeightPx: number;
  pageIndex: number;
  goToPage: (pageIndex: number) => void;
}

// Returns undefined until the container has been measured.
export function useFittingPageSize({
  containerRef,
  rowHeightPx,
  pageIndex,
  goToPage,
}: UseFittingPageSizeParams): number | undefined {
  const [pageSize, setPageSize] = useState<number>();
  const previousPageSize = useRef<number>(undefined);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    function measure(container: HTMLElement) {
      const headerHeight =
        container.querySelector("thead")?.getBoundingClientRect().height ?? 0;
      const nbRows = Math.floor(
        (container.clientHeight - headerHeight) / rowHeightPx,
      );
      setPageSize(Math.min(MAX_PAGE_SIZE, Math.max(MIN_PAGE_SIZE, nbRows)));
    }

    measure(container);
    let timeout: ReturnType<typeof setTimeout>;
    const observer = new ResizeObserver(() => {
      clearTimeout(timeout);
      timeout = setTimeout(() => measure(container), RESIZE_DELAY_MS);
    });
    observer.observe(container);
    return () => {
      clearTimeout(timeout);
      observer.disconnect();
    };
  }, [containerRef, rowHeightPx]);

  useEffect(() => {
    if (pageSize === undefined) return;

    const previous = previousPageSize.current;
    previousPageSize.current = pageSize;
    if (previous === undefined || previous === pageSize) return;

    const firstVisibleRowIndex = pageIndex * previous;
    goToPage(Math.floor(firstVisibleRowIndex / pageSize));
  }, [pageSize]);

  return pageSize;
}
