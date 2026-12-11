import { RefObject, useEffect, useRef, useState } from "react";

const MIN_PAGE_SIZE = 10;
const MAX_PAGE_SIZE = 50;
const RESIZE_DELAY_MS = 200;
const ESTIMATED_ROW_HEIGHT_PX = 38;

interface UseFittingPageSizeParams {
  containerRef: RefObject<HTMLElement | null>;
  pageIndex: number;
  goToPage: (pageIndex: number) => void;
}

// Returns undefined until the container has been measured.
export function useFittingPageSize({
  containerRef,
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
      const rowHeights = Array.from(
        container.querySelectorAll("tbody tr"),
        (row) => row.getBoundingClientRect().height,
      );
      const rowHeight =
        rowHeights.length > 0
          ? Math.min(...rowHeights)
          : ESTIMATED_ROW_HEIGHT_PX;
      const nbRows = Math.floor(
        (container.clientHeight - headerHeight) / rowHeight,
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
    const table = container.querySelector("table");
    if (table) observer.observe(table);
    return () => {
      clearTimeout(timeout);
      observer.disconnect();
    };
  }, [containerRef]);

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
