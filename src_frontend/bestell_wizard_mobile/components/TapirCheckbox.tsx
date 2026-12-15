import React from "react";
import "./tapir_checkbox.css";

interface TapirCheckboxProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  controlId: string;
  label?: string;
  disabled?: boolean;
  showError?: boolean;
}

const TapirCheckbox: React.FC<TapirCheckboxProps> = ({
  checked,
  onChange,
  controlId,
  label,
  disabled,
  showError,
}) => {
  return (
    <div className={"d-flex flex-row gap-2"}>
      <input
        type={"checkbox"}
        className={"inp-cbx" + (showError ? " invalid" : "")}
        style={{ display: "none" }}
        id={controlId}
        checked={checked}
        onChange={(event) => {
          onChange(event.target.checked);
        }}
        disabled={disabled}
      />
      <label
        className={
          "cbx d-flex flex-row align-items-start" +
          (showError ? " text-danger" : "")
        }
        htmlFor={controlId}
      >
        <span style={{ flexShrink: 0 }}>
          <svg
            width={"12px"}
            height={"10px"}
            viewBox={"0 0 12 10"}
            aria-hidden={true}
          >
            <polyline points={"1.5 6 4.5 9 10.5 1"} />
          </svg>
        </span>
        {label && <span dangerouslySetInnerHTML={{ __html: label }} />}
      </label>
    </div>
  );
};

export default TapirCheckbox;
