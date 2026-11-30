import React from "react";

import "./formula.css";

type FormulaDisplay = "inline" | "block";

interface MathAtomProps {
  children: React.ReactNode;
}

const MathText: React.FC<MathAtomProps> = ({ children }) =>
  React.createElement("mtext", null, children);

const MathRow: React.FC<MathAtomProps> = ({ children }) =>
  React.createElement("mrow", null, children);

const MathOp: React.FC<MathAtomProps> = ({ children }) =>
  React.createElement("mo", null, children);

const MathNumber: React.FC<MathAtomProps> = ({ children }) =>
  React.createElement("mn", null, children);

const MathSpace: React.FC = () =>
  React.createElement("mspace", { width: "0.25em" });

function mathElement(
  display: FormulaDisplay,
  label: string,
  children: React.ReactNode,
): React.ReactElement {
  return React.createElement(
    "math",
    { display, "aria-label": label },
    children,
  );
}

interface FractionProps {
  numerator: React.ReactNode;
  denominator: React.ReactNode;
  label: string;
  display?: FormulaDisplay;
}

const Fraction: React.FC<FractionProps> = ({
  numerator,
  denominator,
  label,
  display = "inline",
}) => {
  const Wrapper = display === "block" ? "div" : "span";
  return (
    <Wrapper className={`tapir-formula tapir-formula--${display}`}>
      {mathElement(
        display,
        label,
        React.createElement(
          "mfrac",
          null,
          React.createElement("mrow", null, numerator),
          React.createElement("mrow", null, denominator),
        ),
      )}
    </Wrapper>
  );
};

interface ExpressionProps {
  children: React.ReactNode;
  label: string;
  display?: FormulaDisplay;
}

const Expression: React.FC<ExpressionProps> = ({
  children,
  label,
  display = "block",
}) => {
  const Wrapper = display === "block" ? "div" : "span";
  return (
    <Wrapper className={`tapir-formula tapir-formula--${display}`}>
      {mathElement(display, label, React.createElement("mrow", null, children))}
    </Wrapper>
  );
};

export {
  Expression,
  Fraction,
  MathNumber,
  MathOp,
  MathRow,
  MathSpace,
  MathText,
};
export default Fraction;
