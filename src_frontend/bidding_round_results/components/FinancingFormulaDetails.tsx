import React from "react";
import { Collapse } from "react-bootstrap";

import {
  Expression,
  Fraction,
  MathNumber,
  MathOp,
  MathRow,
  MathSpace,
  MathText,
} from "../../components/Formula.tsx";
import { interpolate } from "../../utils/interpolate.ts";

interface FinancingFormulaDetailsProps {
  show: boolean;
  isBidRange: boolean;
  bidLevels: number;
  membershipIncludedInProductType: boolean;
  membershipFeesApply: boolean;
}

const FinancingFormulaDetails: React.FC<FinancingFormulaDetailsProps> = ({
  show,
  isBidRange,
  bidLevels,
  membershipIncludedInProductType,
  membershipFeesApply,
}) => {
  return (
    <Collapse in={show} mountOnEnter unmountOnExit>
      <div className="text-muted small mt-1">
        {isBidRange ? (
          <p className="mb-1">
            <strong>
              {"Der Regler interpoliert die beiden Beträge deines Gebots."}
            </strong>{" "}
            {
              "Interpolieren heißt: Der Betrag wird gleichmäßig zwischen den beiden Werten umgerechnet. Ganz links (Position 0) zählt der Wunsch (Grün), ganz rechts (100) die Schmerzgrenze (Rot)."
            }
          </p>
        ) : bidLevels > 1 ? (
          <p className="mb-1">
            <strong>{"Der Regler wählt die Gebotsstufe."}</strong>{" "}
            {interpolate(
              "Gebot 1 ist der Wunschbetrag; reicht er nicht, gilt automatisch die nächste Stufe (Gebot 1 bis Gebot {count}). Gerechnet wird mit dem Betrag der gewählten Stufe.",
              { count: bidLevels },
            )}
          </p>
        ) : (
          <p className="mb-1">
            <strong>{"Alle Gebote haben genau einen Betrag."}</strong>{" "}
            {"Gerechnet wird mit diesem Betrag."}
          </p>
        )}
        <div className="tapir-formula-row mt-2">
          <strong>{"Durchschnittsgebot der Bietenden"}</strong>
          <Fraction
            display="block"
            label={
              "Durchschnittsgebot der Bietenden gleich Summe aller Gebote der Saison geteilt durch gebotene Ernteanteile mal zwölf Monate"
            }
            numerator={<MathText>Summe aller Gebote der Saison</MathText>}
            denominator={
              <MathRow>
                <MathText>gebotene Ernteanteile</MathText>
                <MathOp>×</MathOp>
                <MathNumber>12</MathNumber>
                <MathSpace />
                <MathText>Monate</MathText>
              </MathRow>
            }
          />
          <div>
            {"Das ist der durchschnittliche Beitrag pro Anteil und Monat."}
          </div>
        </div>
        <div className="tapir-formula-row">
          <strong>{"Beitrag der Nicht-Bietenden"}</strong>
          <Fraction
            display="block"
            label={
              "Beitrag der Nicht-Bietenden gleich Jahresbudget minus Gebote der Bietenden minus Mitgliedsbeiträge minus Lieferzuschlag, geteilt durch Anteile automatisch verlängerter Verträge plus offene Anteile, mal zwölf"
            }
            numerator={
              <MathRow>
                <MathText>Jahresbudget</MathText>
                <MathOp>−</MathOp>
                <MathText>Gebote der Bietenden</MathText>
                <MathOp>−</MathOp>
                <MathText>Mitgliedsbeiträge</MathText>
                <MathOp>−</MathOp>
                <MathText>Lieferzuschlag</MathText>
              </MathRow>
            }
            denominator={
              <MathRow>
                <MathOp>(</MathOp>
                <MathText>Anteile automatisch verlängerter Verträge</MathText>
                <MathOp>+</MathOp>
                <MathText>offene Anteile</MathText>
                <MathOp>)</MathOp>
                <MathOp>×</MathOp>
                <MathNumber>12</MathNumber>
              </MathRow>
            }
          />
          <div>
            {
              "Er ist so gewählt, dass das Jahresbudget bei voller Auslastung gedeckt ist."
            }{" "}
            {
              "Nicht-Bietende zahlen dabei mindestens das Durchschnittsgebot der Bietenden."
            }
            {membershipIncludedInProductType && (
              <>
                {" "}
                {
                  "Mitgliedsbeiträge: an den Ernteanteil angerechnet, daher nicht separat gerechnet."
                }
              </>
            )}
            {!membershipIncludedInProductType && membershipFeesApply && (
              <>
                {" "}
                {
                  "Mitgliedsbeiträge: werden als eigener fester Beitrag gerechnet."
                }
              </>
            )}
          </div>
        </div>
        <div className="tapir-formula-row">
          <strong>{"Summe bei voller Auslastung"}</strong>
          <Expression
            display="block"
            label={
              "Summe bei voller Auslastung gleich Gebote der Bietenden plus Mitgliedsbeiträge plus Lieferzuschlag plus Beitrag der Nicht-Bietenden mal Anteile automatisch verlängerter Verträge plus offene Anteile, mal zwölf"
            }
          >
            <MathText>Gebote der Bietenden</MathText>
            <MathOp>+</MathOp>
            <MathText>Mitgliedsbeiträge</MathText>
            <MathOp>+</MathOp>
            <MathText>Lieferzuschlag</MathText>
            <MathOp>+</MathOp>
            <MathText>Beitrag der Nicht-Bietenden</MathText>
            <MathOp>×</MathOp>
            <MathOp>(</MathOp>
            <MathText>Anteile automatisch verlängerter Verträge</MathText>
            <MathOp>+</MathOp>
            <MathText>offene Anteile</MathText>
            <MathOp>)</MathOp>
            <MathOp>×</MathOp>
            <MathNumber>12</MathNumber>
          </Expression>
          <div>
            {"Bei voller Auslastung deckt diese Summe das Jahresbudget."}
          </div>
        </div>
        <p className="mt-1 mb-0">
          {
            "Ein optionaler Aufschlag erhöht die Gebote und/oder den Ø; bei der Gebotsspanne nie über die Schmerzgrenze (Rot) hinaus."
          }
        </p>
      </div>
    </Collapse>
  );
};

export default FinancingFormulaDetails;
