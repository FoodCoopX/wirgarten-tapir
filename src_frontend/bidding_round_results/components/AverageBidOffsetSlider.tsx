import React from "react";
import { Form } from "react-bootstrap";

import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { formatEuro } from "../../utils/resultsFormat.ts";

interface AverageBidOffsetSliderProps {
  value: number;
  onChange: (value: number) => void;
  disabled: boolean;
}

const AVERAGE_BID_OFFSET_HELP_TEXT =
  "Verschiebt das Durchschnittsgebot um den gewählten Betrag nach unten oder oben. " +
  "Der Wert wirkt auf alle daraus abgeleiteten Beträge: Vertragspreise, " +
  "Nicht-Bieter-Satz, Deckung, Finanzierung und Prognose. Nach dem Sperren ist " +
  "der Wert festgeschrieben und der Regler deaktiviert.";

const AverageBidOffsetSlider: React.FC<AverageBidOffsetSliderProps> = ({
  value,
  onChange,
  disabled,
}) => {
  const displayValue = `${value > 0 ? "+" : ""}${formatEuro(value)}`;

  return (
    <div className="d-flex align-items-center gap-2">
      <span className="small text-muted">Durchschnittsgebot</span>
      <Form.Range
        min={-0.75}
        max={1}
        step={0.25}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
        disabled={disabled}
        style={{ width: "10rem" }}
        aria-label={"Auf- oder Abschlag auf das Durchschnittsgebot"}
      />
      <span className="small fw-bold">{displayValue}</span>
      <TapirHelpButton
        buttonSize={"sm"}
        title={"Auf- oder Abschlag"}
        text={AVERAGE_BID_OFFSET_HELP_TEXT}
      />
    </div>
  );
};

export default AverageBidOffsetSlider;
