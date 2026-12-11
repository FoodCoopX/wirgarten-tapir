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

  return (
    <th
      style={{ cursor: "pointer", ...style }}
      onClick={() => setOrdering(ordering === field ? `-${field}` : field)}
    >
      {getSortSymbol()}
      {children}
    </th>
  );
};

export default SortableTableHeader;
