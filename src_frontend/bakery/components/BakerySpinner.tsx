import React from "react";

interface BakerySpinnerProps {
  // Colour, size and spacing.
  className?: string;
}

export const BakerySpinner: React.FC<BakerySpinnerProps> = ({
  className = "",
}) => (
  <span className={`spinner-border ${className}`} role="status">
    <span className="visually-hidden">Lädt...</span>
  </span>
);
