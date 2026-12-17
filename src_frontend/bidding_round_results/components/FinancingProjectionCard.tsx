import React, { useState } from "react";
import { Alert, Badge, Card, Form } from "react-bootstrap";

import type { FinancingProjection } from "../../api-client/models/FinancingProjection.ts";
import type { RoundResultsResponse } from "../../api-client/models/RoundResultsResponse.ts";
import { applyDisplayName } from "../../bidding_round/utils/applyDisplayName.ts";
import {
  ADMIN_AVERAGE_BID_HELP_TEXT,
  AUTO_RENEWED_EVALUATION_HELP_TEXT,
  NON_BIDDER_CONTRIBUTION_HELP_TEXT,
} from "../../bidding_round/utils/statusHelpTexts.ts";
import DeckungAuslastungBars from "../../components/DeckungAuslastungBars.tsx";
import { Fraction, MathText } from "../../components/Formula.tsx";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { interpolate } from "../../utils/interpolate.ts";
import {
  formatEuro,
  formatNumber,
  levelFromPosition,
} from "../../utils/resultsFormat.ts";
import type { CoverageTarget, TwelveMonthProjection } from "../types.ts";
import type { FinancingProjectionResult } from "../utils/financingProjection.ts";
import AverageBidRoundingInput from "./AverageBidRoundingInput.tsx";
import ExampleBidsTable from "./ExampleBidsTable.tsx";
import FinancingBreakdownTable from "./FinancingBreakdownTable.tsx";
import FinancingFormulaDetails from "./FinancingFormulaDetails.tsx";
import FinancingSurchargePanel from "./FinancingSurchargePanel.tsx";
import TwelveMonthProjectionChart from "./TwelveMonthProjectionChart.tsx";

interface FinancingProjectionCardProps {
  data: RoundResultsResponse;
  displayName: string;
  isBidRange: boolean;
  bidLevels: number;
  recommendedLevel: number;
  bidRangePosition: number;
  onBidRangePositionChange: (position: number) => void;
  includeAutoRenewed: boolean;
  onIncludeAutoRenewedChange: (enabled: boolean) => void;
  averageBidRounding: number;
  onAverageBidRoundingChange: (value: number) => void;
  surchargePercent: number;
  onSurchargePercentChange: (percent: number) => void;
  surchargeOnBids: boolean;
  onSurchargeOnBidsChange: (enabled: boolean) => void;
  surchargeOnAverage: boolean;
  onSurchargeOnAverageChange: (enabled: boolean) => void;
  surchargeFactor: number;
  membershipIncludedInProductType: boolean;
  membershipFeesApply: boolean;
  financingProjection: FinancingProjection;
  dynamicProjection: FinancingProjectionResult;
  coverageTarget: CoverageTarget | null;
  onGoToCoverageTarget: () => void;
  averageBidLocked: boolean;
  contractsCreatedAt: string | null;
  onLockAverageBid: () => void;
  onUnlockAverageBid: () => void;
  twelveMonthProjection: TwelveMonthProjection | null;
  showProjection: boolean;
  onToggleProjection: () => void;
  newMembersPerMonth: number;
  onNewMembersPerMonthChange: (membersPerMonth: number) => void;
}

const FinancingProjectionCard: React.FC<FinancingProjectionCardProps> = ({
  data,
  displayName,
  isBidRange,
  bidLevels,
  recommendedLevel,
  bidRangePosition,
  onBidRangePositionChange,
  includeAutoRenewed,
  onIncludeAutoRenewedChange,
  averageBidRounding,
  onAverageBidRoundingChange,
  surchargePercent,
  onSurchargePercentChange,
  surchargeOnBids,
  onSurchargeOnBidsChange,
  surchargeOnAverage,
  onSurchargeOnAverageChange,
  surchargeFactor,
  membershipIncludedInProductType,
  membershipFeesApply,
  financingProjection,
  dynamicProjection,
  coverageTarget,
  onGoToCoverageTarget,
  averageBidLocked,
  contractsCreatedAt,
  onLockAverageBid,
  onUnlockAverageBid,
  twelveMonthProjection,
  showProjection,
  onToggleProjection,
  newMembersPerMonth,
  onNewMembersPerMonthChange,
}) => {
  const [showFormula, setShowFormula] = useState(false);
  const [showSurcharge, setShowSurcharge] = useState(false);
  const [showExample, setShowExample] = useState(false);

  return (
    <Card className="mb-4">
      <Card.Body>
        <div className="d-flex flex-row justify-content-between align-items-center">
          <div>
            <Card.Title className="mb-0">
              {isBidRange
                ? "Finanzierung & dynamisches Durchschnittsgebot"
                : "Finanzierung & Durchschnittsgebot"}
            </Card.Title>
            <div className="text-muted small">
              {"Was-wäre-wenn (Jahresbudget gedeckt)"}
            </div>
          </div>
        </div>
        <div className="text-muted small mb-0 d-flex flex-wrap align-items-center gap-3">
          <span className="d-inline-flex align-items-center gap-1">
            {"Deckung ="}
            <Fraction
              label={
                "Deckung gleich erreichte Beiträge geteilt durch zu deckendes Jahresbudget"
              }
              numerator={<MathText>erreichte Beiträge</MathText>}
              denominator={<MathText>zu deckendes Jahresbudget</MathText>}
            />
          </span>
          <span className="d-inline-flex align-items-center gap-1">
            {"Auslastung ="}
            <Fraction
              label={
                "Auslastung gleich gebotene Anteile geteilt durch verfügbare Anteile"
              }
              numerator={<MathText>gebotene Anteile</MathText>}
              denominator={<MathText>verfügbare Anteile</MathText>}
            />
          </span>
        </div>
        {isBidRange ? (
          <>
            <p className="text-muted mt-2 mb-1">
              {"Der Regler ist das"}{" "}
              <strong>{"gewählte Solidaritätsniveau"}</strong>
              {": eine Skala von"} <em>{"Grün (0, Wunsch)"}</em> {"bis"}{" "}
              <em>{"Rot (100, Schmerzgrenze)"}</em>
              {". Zu jedem Gebot gehören zwei Beträge —"}{" "}
              <em>{"Wunsch (Grün)"}</em> {"und"}{" "}
              <em>{"Schmerzgrenze (Rot)"}</em>
              {
                ". Die Regler-Position legt fest, mit welchem dieser Beträge gerechnet wird (dazwischen stufenlos interpoliert)."
              }
            </p>
            <p className="text-muted small mb-2">
              <strong>{"Warum solidarisch?"}</strong>{" "}
              {"Je weiter der Regler in Richtung"} <em>{"Rot"}</em>
              {
                ", desto mehr zahlen die Bietenden (bis zur Schmerzgrenze) und desto stärker tragen sie den Bedarf mit — dadurch"
              }{" "}
              <strong>{"sinkt"}</strong>{" "}
              {
                "das Durchschnittsgebot für alle, die nicht geboten haben. In Richtung"
              }{" "}
              <em>{"Grün"}</em>{" "}
              {
                "zahlen die Bietenden nur ihren Wunsch, dann übernehmen die übrigen mehr. In beiden Fällen bleibt das Jahresbudget bei voller Auslastung gedeckt."
              }
            </p>
          </>
        ) : (
          <p className="text-muted mt-2 mb-2">
            {bidLevels > 1 ? (
              <>
                {interpolate(
                  "Jedes Gebot hat mehrere Beträge (Gebot 1 bis Gebot {count}).",
                  { count: bidLevels },
                )}{" "}
                {
                  "Gebot 1 ist der Wunschbetrag; reicht er nicht, gilt automatisch die nächste Stufe. Bietende zahlen den Betrag der gültigen Stufe. Alle, die nicht geboten haben – automatisch verlängerte Verträge und Mitglieder, die erst nach der"
                }{" "}
                {applyDisplayName("Beitragsrunde", displayName)}{" "}
                {" dazukommen – zahlen das"}{" "}
                <strong>{"dynamische Durchschnittsgebot"}</strong>
                {
                  ". Es ist so berechnet, dass bei voller Auslastung das zu deckende Jahresbudget erreicht wird."
                }
              </>
            ) : (
              <>
                {
                  "Jedes Gebot hat genau einen Betrag. Bietende zahlen diesen Betrag. Alle, die nicht geboten haben – automatisch verlängerte Verträge und Mitglieder, die erst nach der"
                }{" "}
                {applyDisplayName("Beitragsrunde", displayName)}{" "}
                {" dazukommen – zahlen das"}{" "}
                <strong>{"dynamische Durchschnittsgebot"}</strong>
                {
                  ". Es ist so berechnet, dass bei voller Auslastung das zu deckende Jahresbudget erreicht wird."
                }
              </>
            )}
          </p>
        )}
        <div className="mt-1 mb-2">
          <TapirButton
            variant="link"
            size="sm"
            className="p-0 small"
            icon={showFormula ? "expand_less" : "expand_more"}
            text={
              showFormula
                ? "Wie wird gerechnet? ausblenden"
                : "Wie wird gerechnet?"
            }
            onClick={() => setShowFormula(!showFormula)}
          />
          <FinancingFormulaDetails
            show={showFormula}
            isBidRange={isBidRange}
            bidLevels={bidLevels}
            membershipIncludedInProductType={membershipIncludedInProductType}
            membershipFeesApply={membershipFeesApply}
          />
        </div>
        <ul className="text-muted small mb-3">
          <li>
            <strong>{"Bietende Mitglieder"}</strong>{" "}
            {"zahlen ihr abgegebenes Gebot"}
            {isBidRange
              ? " — auf dem gewählten Niveau"
              : bidLevels > 1
                ? " — auf der gewählten Stufe"
                : ""}{" "}
            {"im Ø"}{" "}
            <strong>
              {formatEuro(dynamicProjection.bidderAveragePerMonth)}
            </strong>{" "}
            {"/ Anteil / Monat."}
          </li>
          <li>
            <strong>{"Alle, die nicht geboten haben"}</strong>{" "}
            {"— automatisch verlängerte Verträge und Mitglieder, die nach der"}{" "}
            {applyDisplayName("Beitragsrunde", displayName)}{" "}
            {"— zahlen dasselbe"}{" "}
            <strong>{"dynamische Durchschnittsgebot"}</strong>{" "}
            <strong>
              {formatEuro(dynamicProjection.averagePerSharePerMonth)}
            </strong>{" "}
            {interpolate(
              "/ Anteil / Monat. Es ist so berechnet, dass bei voller Auslastung ({capacity} Anteile) das zu deckende Jahresbudget ({target}) gedeckt ist.",
              {
                capacity: formatNumber(financingProjection.capacityShares),
                target: formatEuro(dynamicProjection.target),
              },
            )}
          </li>
          {isBidRange && (
            <li>
              {"Regler nach"} <em>{"Grün"}</em>{" "}
              {"→ Bietende zahlen weniger ⇒ das Durchschnittsgebot"}{" "}
              <strong>{"steigt"}</strong>
              {"; Regler nach"} <em>{"Rot"}</em>{" "}
              {"→ Bietende zahlen mehr ⇒ das Durchschnittsgebot"}{" "}
              <strong>{"sinkt"}</strong>.
            </li>
          )}
        </ul>

        {isBidRange && (
          <>
            <div className="position-relative">
              <div
                style={{
                  height: "0.5rem",
                  borderRadius: "0.25rem",
                  background:
                    "linear-gradient(90deg, #198754 0%, #dc3545 100%)",
                  opacity: 0.5,
                }}
              />
              <Form.Range
                min={0}
                max={100}
                step={1}
                value={bidRangePosition}
                onChange={(event) =>
                  onBidRangePositionChange(Number(event.target.value))
                }
                disabled={averageBidLocked}
                className="w-100"
                style={{ marginTop: "-0.95rem" }}
                aria-label={"Solidaritätsniveau"}
              />
            </div>
            <div className="d-flex justify-content-between small text-muted">
              <span>{"Grün (Wunsch)"}</span>
              <span>{"Rot (Schmerzgrenze)"}</span>
            </div>
          </>
        )}
        {!isBidRange && bidLevels > 1 && (
          <>
            <p className="text-muted small mb-1">
              {"Empfohlene Stufe:"}{" "}
              <strong>
                {interpolate("Gebot {level}", {
                  level: recommendedLevel,
                })}
              </strong>{" "}
              {"(erste Stufe mit mindestens 90 % Deckung)."}
            </p>
            <Form.Range
              min={1}
              max={bidLevels}
              step={1}
              value={levelFromPosition(bidRangePosition, bidLevels)}
              onChange={(event) =>
                onBidRangePositionChange((Number(event.target.value) - 1) * 50)
              }
              disabled={averageBidLocked}
              className="w-100"
              aria-label={"Gebotsstufe"}
            />
            <div className="d-flex justify-content-between small text-muted">
              {Array.from({ length: bidLevels }, (_, i) => i + 1).map(
                (level) => (
                  <span key={level}>
                    {interpolate("Gebot {level}", { level })}
                    {level === recommendedLevel ? " (empfohlen)" : ""}
                  </span>
                ),
              )}
            </div>
          </>
        )}

        <div className="row mt-3 align-items-center">
          <div className="col-md-6">
            <div className="display-6">
              {formatEuro(dynamicProjection.bidderAveragePerMonth)}
            </div>
            <div>
              <span className="text-muted small">
                {"/ Anteil / Monat für"}{" "}
              </span>
              <span className="d-inline-flex align-items-center gap-1">
                <span className="fw-bold fs-5">
                  {"Durchschnittsgebot der Bietenden"}
                </span>
                <TapirHelpButton
                  buttonSize={"sm"}
                  title={"Durchschnittsgebot"}
                  text={ADMIN_AVERAGE_BID_HELP_TEXT}
                />
              </span>
            </div>
            <div className="text-muted small mb-2">
              = {formatEuro(dynamicProjection.bidderAveragePerMonth * 12)}{" "}
              {"/ Anteil / Jahr Ø"}
            </div>
            <div className="display-6">
              {formatEuro(dynamicProjection.averagePerSharePerMonth)}
            </div>
            <div>
              <span className="text-muted small">
                {"/ Anteil / Monat für"}{" "}
              </span>
              <span className="d-inline-flex align-items-center gap-1">
                <span className="fw-bold fs-5">
                  {"Beitrag der Nicht-Bietenden"}
                </span>
                <TapirHelpButton
                  buttonSize={"sm"}
                  title={"Beitrag der Nicht-Bietenden"}
                  text={NON_BIDDER_CONTRIBUTION_HELP_TEXT}
                />
              </span>
            </div>
            <div className="text-muted small">
              = {formatEuro(dynamicProjection.averagePerSharePerMonth * 12)}{" "}
              {"/ Anteil / Jahr"}
            </div>
            <div className="text-muted small">
              {"Satz der Nicht-Bietenden: "}
              {formatEuro(dynamicProjection.averagePerSharePerMonth)}{" "}
              {"/ Anteil / Monat"}
            </div>
          </div>
          <div className="col-md-6">
            <DeckungAuslastungBars
              utilization={dynamicProjection.utilization}
              currentShares={dynamicProjection.currentShares}
              capacityShares={dynamicProjection.capacityShares}
              currentCoverage={dynamicProjection.currentCoverage}
              currentTotal={dynamicProjection.currentTotal}
              target={dynamicProjection.target}
              fullCoverage={dynamicProjection.coverage}
              fullTotal={dynamicProjection.total}
            />
          </div>
        </div>

        <div className="d-flex flex-wrap align-items-center gap-3 mt-3">
          <AverageBidRoundingInput
            value={averageBidRounding}
            onChange={onAverageBidRoundingChange}
            disabled={averageBidLocked}
          />
          <Form.Check
            type="switch"
            label={
              <span className="d-inline-flex align-items-center gap-1">
                {"Automatisch verlängerte Verträge berücksichtigen"}
                <TapirHelpButton
                  buttonSize="sm"
                  text={AUTO_RENEWED_EVALUATION_HELP_TEXT}
                />
              </span>
            }
            checked={includeAutoRenewed}
            onChange={(event) =>
              onIncludeAutoRenewedChange(event.target.checked)
            }
          />
        </div>

        <div className="mt-3">
          <TapirButton
            variant="link"
            size="sm"
            className="p-0"
            icon={showSurcharge ? "expand_less" : "expand_more"}
            text={showSurcharge ? "Aufschlag ausblenden" : "Aufschlag anzeigen"}
            onClick={() => setShowSurcharge(!showSurcharge)}
          />
          <FinancingSurchargePanel
            show={showSurcharge}
            isBidRange={isBidRange}
            surchargePercent={surchargePercent}
            onSurchargePercentChange={onSurchargePercentChange}
            surchargeOnBids={surchargeOnBids}
            onSurchargeOnBidsChange={onSurchargeOnBidsChange}
            surchargeOnAverage={surchargeOnAverage}
            onSurchargeOnAverageChange={onSurchargeOnAverageChange}
            averageBidLocked={averageBidLocked}
            currentCoverage={dynamicProjection.currentCoverage}
          />
        </div>

        <div className="mt-3 d-flex align-items-center gap-2 flex-wrap">
          <TapirButton
            variant="primary"
            icon="lock"
            text="Durchschnittsgebot festlegen"
            onClick={onLockAverageBid}
            disabled={averageBidLocked}
          />
          <TapirButton
            variant="primary"
            icon="lock_open"
            text="Sperre aufheben"
            onClick={onUnlockAverageBid}
            disabled={!averageBidLocked || contractsCreatedAt != null}
          />
          {isBidRange && (
            <TapirButton
              variant="outline-primary"
              icon="track_changes"
              text="Ziel decken"
              onClick={onGoToCoverageTarget}
              disabled={averageBidLocked || !coverageTarget}
            />
          )}
          {isBidRange &&
            coverageTarget &&
            coverageTarget.position === 100 &&
            !coverageTarget.targetCovered && (
              <Alert variant="warning" className="mb-0 py-1">
                {
                  "Das Jahresbudget ist auch mit dem roten Betrag nicht gedeckt."
                }
              </Alert>
            )}
          {averageBidLocked && (
            <div className="p-2 bg-light rounded small">
              <strong>{"Gesperrtes Durchschnittsgebot"}</strong>
              {": "}
              {interpolate("Solidaritätsfaktor {factor}", {
                factor: Number(data.averageBid.factor ?? 1).toFixed(2),
              })}
              {" · "}
              {interpolate("Durchschnittsgebot je Bietenden {amount} / Monat", {
                amount: formatEuro(Number(data.averageBid.amountPerMonth ?? 0)),
              })}
              {" · "}
              {interpolate(
                "Beitrag der Nicht-Bietenden {percent} % des Richtwerts",
                {
                  percent: Number(
                    (Number(data.nonBidderFactor ?? 1) * 100).toFixed(2),
                  ),
                },
              )}
              {" · "}
              {interpolate("Aufschlag {percent} %", {
                percent: Number(data.lockedSurchargePercent ?? 0),
              })}
              {" ("}
              {data.lockedSurchargeOnBids && data.lockedSurchargeOnAverage
                ? "auf Gebote und Durchschnittsgebot"
                : data.lockedSurchargeOnBids
                  ? "auf Gebote"
                  : data.lockedSurchargeOnAverage
                    ? "auf Durchschnittsgebot"
                    : "inaktiv"}
              {")"}
            </div>
          )}
          {contractsCreatedAt != null && (
            <Badge bg="warning" text="dark">
              {"Verträge erzeugt"}
            </Badge>
          )}
        </div>

        <FinancingBreakdownTable
          isBidRange={isBidRange}
          bidRangePosition={bidRangePosition}
          bidLevels={bidLevels}
          includeAutoRenewed={includeAutoRenewed}
          financingProjection={financingProjection}
          dynamicProjection={dynamicProjection}
          surchargePercent={surchargePercent}
          surchargeOnBids={surchargeOnBids}
          surchargeOnAverage={surchargeOnAverage}
        />

        <ExampleBidsTable
          isBidRange={isBidRange}
          bidRangePosition={bidRangePosition}
          surchargeOnBids={surchargeOnBids}
          surchargePercent={surchargePercent}
          surchargeFactor={surchargeFactor}
          averageBidRounding={averageBidRounding}
          showExample={showExample}
          onToggle={() => setShowExample(!showExample)}
        />

        <TwelveMonthProjectionChart
          show={showProjection}
          onToggle={onToggleProjection}
          projection={twelveMonthProjection}
          newMembersPerMonth={newMembersPerMonth}
          onNewMembersPerMonthChange={onNewMembersPerMonthChange}
        />
      </Card.Body>
    </Card>
  );
};

export default FinancingProjectionCard;
