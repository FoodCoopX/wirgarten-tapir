import React, { ReactNode } from "react";
import { Card } from "react-bootstrap";
import TapirButton from "./TapirButton.tsx";

interface FilterCardProps {
  filtersActive: boolean;
  onReset: () => void;
  children: ReactNode;
}

const FilterCard: React.FC<FilterCardProps> = ({
  filtersActive,
  onReset,
  children,
}) => {
  return (
    // contain: size makes the card as high as its grid row instead of its content
    <Card className={"mt-3"} style={{ contain: "size" }}>
      <Card.Header
        className={"d-flex justify-content-between align-items-center"}
      >
        <h4 className={"mb-0"}>Filter</h4>
        {filtersActive && (
          <TapirButton
            variant={"outline-secondary"}
            size={"sm"}
            icon={"filter_alt_off"}
            tooltip={"Filter zurücksetzen"}
            tootlipPosition={"bottom"}
            onClick={onReset}
          />
        )}
      </Card.Header>
      <Card.Body style={{ overflowY: "auto" }}>{children}</Card.Body>
    </Card>
  );
};

export default FilterCard;
