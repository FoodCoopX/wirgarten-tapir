import React, { useEffect, useState } from "react";
import { Form, InputGroup } from "react-bootstrap";

import { AVERAGE_BID_ROUNDING_HELP_TEXT } from "../../bidding_round/utils/statusHelpTexts.ts";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";

interface AverageBidRoundingInputProps {
  value: number;
  onChange: (value: number) => void;
  disabled: boolean;
}

const formatStep = (value: number) => value.toFixed(2).replace(".", ",");

const normalizeDecimalInput = (raw: string): string => {
  const cleaned = raw.replace(/\s/g, "").replace(/\./g, ",");
  const [integerPart, ...decimalParts] = cleaned.split(",");
  const digits = integerPart.replace(/\D/g, "").slice(0, 2);
  if (decimalParts.length === 0) {
    return digits;
  }
  const decimals = decimalParts.join("").replace(/\D/g, "").slice(0, 2);
  return `${digits},${decimals}`;
};

const parseStep = (text: string): number | null => {
  if (text.trim() === "") {
    return null;
  }
  const parsed = Number.parseFloat(text.replace(",", "."));
  return Number.isFinite(parsed) ? parsed : null;
};

const AverageBidRoundingInput: React.FC<AverageBidRoundingInputProps> = ({
  value,
  onChange,
  disabled,
}) => {
  const [text, setText] = useState(formatStep(value));
  const [focused, setFocused] = useState(false);

  useEffect(() => {
    if (!focused) {
      setText(formatStep(value));
    }
  }, [focused, value]);

  const handleChange = (raw: string) => {
    const nextText = normalizeDecimalInput(raw);
    setText(nextText);
    const parsed = parseStep(nextText);
    if (parsed !== null && parsed >= 0 && parsed <= 1) {
      onChange(parsed);
    }
  };

  const handleBlur = () => {
    setFocused(false);
    if (text.trim() === "") {
      setText(formatStep(0));
      if (value !== 0) {
        onChange(0);
      }
      return;
    }
    const parsed = parseStep(text);
    const next = parsed !== null && parsed >= 0 && parsed <= 1 ? parsed : value;
    setText(formatStep(next));
    if (next !== value) {
      onChange(next);
    }
  };

  return (
    <div className="d-flex align-items-center gap-2 flex-wrap">
      <span className="small text-muted">{"Runden auf"}</span>
      <InputGroup size="sm" style={{ width: "7rem" }}>
        <Form.Control
          value={text}
          onChange={(event) => handleChange(event.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={handleBlur}
          disabled={disabled}
          inputMode="decimal"
          aria-label={"Rundungsstufe für das Durchschnittsgebot in Euro"}
        />
        <InputGroup.Text>{"€"}</InputGroup.Text>
      </InputGroup>
      <TapirHelpButton
        buttonSize={"sm"}
        title={"Rundung"}
        text={AVERAGE_BID_ROUNDING_HELP_TEXT}
      />
    </div>
  );
};

export default AverageBidRoundingInput;
