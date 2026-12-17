import React from "react";
import { Badge, Card, ProgressBar } from "react-bootstrap";

import { PublicEvaluationResponse, RoundTexts } from "../../api-client";
import NextStepButton from "../../components/mobile_wizard/NextStepButton.tsx";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { formatAmountNumber } from "../../utils/formatAmountNumber.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatPercent } from "../../utils/formatPercent.ts";
import { getBiddingRoundLoginUrl } from "../utils/getBiddingRoundLoginUrl.ts";
import {
  COVERAGE_HELP_TEXT,
  PUBLIC_AVERAGE_BID_HELP_TEXT,
  REFERENCE_VALUE_HELP_TEXT,
  UTILIZATION_HELP_TEXT,
} from "../utils/statusHelpTexts.ts";

const COVERAGE_STATUS_VARIANT: Record<string, string> = {
  green: "success",
  yellow: "warning",
  red: "danger",
};

const COVERAGE_STATUS_LABEL: Record<string, string> = {
  green: "Grün",
  yellow: "Gelb",
  red: "Rot",
};

interface BiddingRoundIntroStepProps {
  texts: RoundTexts;
  isAuthenticated: boolean;
  hasActiveRound: boolean;
  liveEvaluation: PublicEvaluationResponse | null;
  referenceValue?: number | null;
  quantity?: number;
  goToNextStep: () => void;
  stepActive: boolean;
}

const LiveEvaluationCard: React.FC<{
  texts: RoundTexts;
  liveEvaluation: PublicEvaluationResponse;
  referenceValue?: number | null;
  quantity?: number;
}> = ({ texts, liveEvaluation, referenceValue, quantity = 1 }) => {
  const coverageStatusVariant =
    COVERAGE_STATUS_VARIANT[liveEvaluation.coverageStatus] ?? "secondary";
  const bidderFactor = Number(liveEvaluation.bidderAverageFactor ?? 1);
  const bidderAverage =
    referenceValue && referenceValue > 0 ? referenceValue * bidderFactor : null;
  const averageToReferencePercent = bidderFactor * 100;
  const totalReference =
    referenceValue && referenceValue > 0 ? referenceValue * quantity : null;

  return (
    <Card className={"mb-4 w-100"}>
      <Card.Header>
        <strong>{texts.statusTitle || "Zwischenstand"}</strong>
        <Badge bg={coverageStatusVariant} className={"ms-2"}>
          {COVERAGE_STATUS_LABEL[liveEvaluation.coverageStatus] ??
            liveEvaluation.coverageStatus}
        </Badge>
      </Card.Header>
      <Card.Body>
        <div className={"d-flex justify-content-between mb-1"}>
          <span className={"d-inline-flex align-items-center gap-1"}>
            Aktuelle Deckung des Jahresbudgets
            <TapirHelpButton
              buttonSize={"sm"}
              title={"Deckung des Jahresbudgets"}
              text={COVERAGE_HELP_TEXT}
            />
          </span>
          <strong>{formatPercent(liveEvaluation.coveragePercent)}</strong>
        </div>
        <ProgressBar
          now={Math.min(liveEvaluation.coveragePercent, 100)}
          variant={coverageStatusVariant}
          className={"mb-3"}
        />
        <div className={"d-flex justify-content-between mb-1"}>
          <span className={"d-inline-flex align-items-center gap-1"}>
            Aktuelle Auslastung Ernteanteile
            <TapirHelpButton
              buttonSize={"sm"}
              title={"Auslastung Ernteanteile"}
              text={UTILIZATION_HELP_TEXT}
            />
          </span>
          <strong>{formatPercent(liveEvaluation.utilizationPercent)}</strong>
        </div>
        <ProgressBar
          now={Math.min(liveEvaluation.utilizationPercent, 100)}
          variant={"info"}
          className={"mb-3"}
          label={`${formatAmountNumber(
            Number(liveEvaluation.currentShares),
          )} / ${formatAmountNumber(
            Number(liveEvaluation.capacityShares),
          )} Anteile`}
        />
        <div className={"d-flex justify-content-between mb-1"}>
          <span className={"d-inline-flex align-items-center gap-1"}>
            momentanes Durchschnittsgebot
            <TapirHelpButton
              buttonSize={"sm"}
              title={"momentanes Durchschnittsgebot"}
              text={PUBLIC_AVERAGE_BID_HELP_TEXT}
            />
          </span>
          <strong>
            {bidderAverage !== null
              ? `${formatCurrency(bidderAverage)} / Monat`
              : formatPercent(averageToReferencePercent)}
          </strong>
        </div>
        {referenceValue && referenceValue > 0 && (
          <>
            <hr />
            <div className={"d-flex justify-content-between mb-1"}>
              <span className={"d-inline-flex align-items-center gap-1"}>
                Richtwert je Anteil
                <TapirHelpButton
                  buttonSize={"sm"}
                  title={"Richtwert"}
                  text={REFERENCE_VALUE_HELP_TEXT}
                />
              </span>
              <strong>{formatCurrency(referenceValue)} / Monat</strong>
            </div>
            {quantity > 1 && totalReference !== null && (
              <div className={"d-flex justify-content-between mb-1"}>
                <span>Dein Richtwert bei {quantity} Anteilen</span>
                <strong>{formatCurrency(totalReference)} / Monat</strong>
              </div>
            )}
            <div className={"d-flex justify-content-between"}>
              <span>Durchschnittsgebot im Verhältnis zum Richtwert</span>
              <strong>{formatPercent(averageToReferencePercent)}</strong>
            </div>
          </>
        )}
      </Card.Body>
    </Card>
  );
};

const BiddingRoundIntroStep: React.FC<BiddingRoundIntroStepProps> = ({
  texts,
  isAuthenticated,
  hasActiveRound,
  liveEvaluation,
  referenceValue,
  quantity,
  goToNextStep,
  stepActive,
}) => {
  if (!hasActiveRound) {
    return (
      <div
        className={"text-center"}
        dangerouslySetInnerHTML={{ __html: texts.endedText }}
      />
    );
  }
  const liveEvaluationCard = liveEvaluation ? (
    <LiveEvaluationCard
      texts={texts}
      liveEvaluation={liveEvaluation}
      referenceValue={referenceValue}
      quantity={quantity}
    />
  ) : null;

  if (!isAuthenticated) {
    return (
      <>
        <Card className={"mb-4"}>
          <Card.Body dangerouslySetInnerHTML={{ __html: texts.introText }} />
        </Card>
        {liveEvaluationCard}
        <Card>
          <Card.Body className={"text-center"}>
            {texts.loginTitle && <strong>{texts.loginTitle}</strong>}
            {texts.loginText && (
              <p
                className={"text-muted mt-2"}
                dangerouslySetInnerHTML={{ __html: texts.loginText }}
              />
            )}
            <TapirButton
              variant="outline-primary"
              icon="login"
              text="Anmelden"
              href={getBiddingRoundLoginUrl()}
            />
          </Card.Body>
        </Card>
      </>
    );
  }

  return (
    <>
      <div
        className={"text-center"}
        dangerouslySetInnerHTML={{ __html: texts.introText }}
      />
      {liveEvaluationCard}
      <NextStepButton onClick={goToNextStep} stepActive={stepActive} />
    </>
  );
};

export default BiddingRoundIntroStep;
