import React, { useEffect, useRef, useState } from "react";

// Bootstrap paints the cell background (stripes, hover, selection) with this inset shadow.
const BOOTSTRAP_CELL_BACKGROUND =
  "inset 0 0 0 9999px var(--bs-table-bg-state, var(--bs-table-bg-type, var(--bs-table-accent-bg)))";
const EDGE_SHADOW = "inset -8px 0 6px -6px rgba(0, 0, 0, 0.25)";

// Keeps the first columns of a horizontally scrolling table in view.
export function useStickyColumns(nbStickyColumns: number) {
  const headerRowRef = useRef<HTMLTableRowElement>(null);
  const [offsets, setOffsets] = useState<number[]>([]);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const headerRow = headerRowRef.current;
    if (!headerRow) return;

    const stickyCells = Array.from(headerRow.cells).slice(0, nbStickyColumns);
    const observer = new ResizeObserver(() => {
      let left = 0;
      setOffsets(
        stickyCells.map((cell) => {
          const offset = left;
          left += cell.getBoundingClientRect().width;
          return offset;
        }),
      );
    });
    stickyCells.forEach((cell) => observer.observe(cell));

    const scrollContainer = headerRow.closest("table")?.parentElement;
    function onScroll() {
      setScrolled((scrollContainer?.scrollLeft ?? 0) > 0);
    }
    scrollContainer?.addEventListener("scroll", onScroll);

    return () => {
      observer.disconnect();
      scrollContainer?.removeEventListener("scroll", onScroll);
    };
  }, [nbStickyColumns]);

  function getStickyStyle(
    columnIndex: number,
    style?: React.CSSProperties,
  ): React.CSSProperties | undefined {
    if (columnIndex >= nbStickyColumns) return style;
    return {
      ...style,
      position: "sticky",
      left: offsets[columnIndex] ?? 0,
      zIndex: 1,
      ...(scrolled &&
        columnIndex === nbStickyColumns - 1 && {
          boxShadow: `${EDGE_SHADOW}, ${BOOTSTRAP_CELL_BACKGROUND}`,
        }),
    };
  }

  return { headerRowRef, getStickyStyle };
}
