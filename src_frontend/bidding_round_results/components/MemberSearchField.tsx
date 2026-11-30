import React from "react";
import { Search, XLg } from "react-bootstrap-icons";

interface MemberSearchFieldProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

const MemberSearchField: React.FC<MemberSearchFieldProps> = ({
  value,
  onChange,
  placeholder = "Mitglied suchen...",
}) => (
  <div className="input-group input-group-sm" style={{ maxWidth: "280px" }}>
    <span className="input-group-text bg-white border-end-0">
      <Search size={14} />
    </span>
    <input
      type="text"
      className="form-control border-start-0"
      placeholder={placeholder}
      aria-label={placeholder}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    />
    {value && (
      <button
        type="button"
        className="btn btn-sm btn-outline-secondary border-start-0"
        title="Suche zurücksetzen"
        aria-label="Suche zurücksetzen"
        onClick={() => onChange("")}
      >
        <XLg size={14} />
      </button>
    )}
  </div>
);

export default MemberSearchField;
