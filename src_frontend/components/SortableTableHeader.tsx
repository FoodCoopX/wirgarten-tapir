import React, { ReactNode } from "react";

interface SortableTableHeaderProps {
  field: string;
  ordering: string | undefined;
  setOrdering: (ordering: string) => void;
  children: ReactNode;
  style?: React.CSSProperties;
}

const SortableTableHeader: React.FC<SortableTableHeaderProps> = ({
  field,
  ordering,
  setOrdering,
  children,
  style,
}) => {
  function getSortSymbol() {
    if (ordering === field) return "⮝ ";
    if (ordering === `-${field}`) return "⮟ ";
    return "";
  }

  // Clicks on a help button of the column must not reorder the list.
  function sort(event: React.MouseEvent<HTMLTableCellElement>) {
    if (
      event.target instanceof HTMLElement &&
      event.target.closest("[data-no-sort]")
    ) {
      return;
    }
    setOrdering(ordering === field ? `-${field}` : field);
  }

  return (
    <th style={{ cursor: "pointer", ...style }} onClick={sort}>
      {getSortSymbol()}
      {children}
    </th>
  );
};

export default SortableTableHeader;
