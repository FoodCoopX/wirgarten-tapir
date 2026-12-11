import React from "react";
import { Badge, ProgressBar } from "react-bootstrap";

import {
  COVERAGE_HELP_TEXT,
  FULL_UTILIZATION_COVERAGE_HELP_TEXT,
  UTILIZATION_HELP_TEXT,
} from "../bidding_round/utils/statusHelpTexts.ts";
import {
  coverageVariant,
  formatEuro,
  formatNumber,
  formatPercent,
} from "../utils/resultsFormat.ts";
import TapirHelpButton from "./TapirHelpButton.tsx";

interface DeckungAuslastungBarsProps {
  utilization: number;
  currentShares: number;
  capacityShares: number;
  currentCoverage: number;
  currentTotal: number;
  target: number;
  fullCoverage?: number;
  fullTotal?: number;
}

// The utilization and current coverage bars, in a fixed order, shared by the
// admin and the public evaluation.
const DeckungAuslastungBars: React.FC<DeckungAuslastungBarsProps> = ({
  utilization,
  currentShares,
  capacityShares,
  currentCoverage,
  currentTotal,
  target,
  fullCoverage,
  fullTotal,
}) => {
  return (
    <>
      <div className="d-flex justify-content-between align-items-center">
        <span className="d-inline-flex align-items-center gap-1">
          {"Aktuelle Auslastung Ernteanteile"}
          <TapirHelpButton
            buttonSize={"sm"}
            title={"Auslastung Ernteanteile"}
            text={UTILIZATION_HELP_TEXT}
          />
        </span>
        <Badge bg="secondary">{formatPercent(utilization)}</Badge>
      </div>
      <ProgressBar
        className="mt-1"
        variant="info"
        now={Math.min(utilization, 100)}
        label={`${formatNumber(currentShares)} / ${formatNumber(
          capacityShares,
        )} ${"Anteile"}`}
      />

      <div className="d-flex justify-content-between align-items-center mt-2">
        <span className="d-inline-flex align-items-center gap-1">
          {"Aktuelle Deckung des Jahresbudgets"}
          <TapirHelpButton
            buttonSize={"sm"}
            title={"Deckung des Jahresbudgets"}
            text={COVERAGE_HELP_TEXT}
          />
        </span>
        <Badge bg={coverageVariant(currentCoverage)}>
          {formatPercent(currentCoverage)}
        </Badge>
      </div>
      <ProgressBar
        className="mt-1"
        variant={coverageVariant(currentCoverage)}
        now={Math.min(currentCoverage, 100)}
        label={`${formatEuro(currentTotal)} / ${formatEuro(target)}`}
      />
      {fullCoverage !== undefined && fullTotal !== undefined && (
        <>
          <div className="d-flex justify-content-between align-items-center mt-2">
            <span className="d-inline-flex align-items-center gap-1">
              {"Deckung bei voller Auslastung"}
              <TapirHelpButton
                buttonSize={"sm"}
                title={"Deckung bei voller Auslastung"}
                text={FULL_UTILIZATION_COVERAGE_HELP_TEXT}
              />
            </span>
            <Badge bg={coverageVariant(fullCoverage)}>
              {formatPercent(fullCoverage)}
            </Badge>
          </div>
          <ProgressBar
            className="mt-1"
            variant={coverageVariant(fullCoverage)}
            now={Math.min(fullCoverage, 100)}
            label={`${formatEuro(fullTotal)} / ${formatEuro(target)}`}
          />
        </>
      )}
    </>
  );
};

export default DeckungAuslastungBars;
