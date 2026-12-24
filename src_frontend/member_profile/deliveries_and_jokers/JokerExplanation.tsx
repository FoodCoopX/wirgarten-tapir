import React from "react";
import { JokerExplanationSettings } from "../../api-client";
import { JokerWording } from "../../types/JokerWording.ts";

interface JokerExplanationProps {
  settings: JokerExplanationSettings;
  areJokersEnabled: boolean;
  areDonationsEnabled: boolean;
  jokerWording: JokerWording;
  adminVersion: boolean;
}

const NO_CREDIT_TEXT =
  "Dein Beitrag bleibt gleich, eine Gutschrift bekommst du dafür nicht.";
const NO_CREDIT_TEXT_ADMIN =
  "Der Beitrag bleibt gleich, eine Gutschrift gibt es dafür nicht.";

const namesListFormat = new Intl.ListFormat("de", { type: "conjunction" });

const JokerExplanation: React.FC<JokerExplanationProps> = ({
  settings,
  areJokersEnabled,
  areDonationsEnabled,
  jokerWording,
  adminVersion,
}) => {
  const noCreditText = adminVersion ? NO_CREDIT_TEXT_ADMIN : NO_CREDIT_TEXT;
  const creditText = adminVersion
    ? "Es bekommt dafür eine Gutschrift."
    : "Du bekommst dafür eine Gutschrift.";

  return (
    <>
      {areJokersEnabled && (
        <p>
          <strong>
            {jokerWording.singular} {jokerWording.infinitive}:
          </strong>{" "}
          {adminVersion ? "Die Lieferung des Mitglieds" : "Deine Lieferung"}{" "}
          fällt in dieser Woche aus.{" "}
          {settings.jokerCreditsEnabled ? creditText : noCreditText}
        </p>
      )}
      {areDonationsEnabled && (
        <p>
          <strong>Lieferung spenden:</strong>{" "}
          {adminVersion
            ? "Das Mitglied gibt seine Lieferung"
            : "Du gibst deine Lieferung"}{" "}
          in dieser Woche ab. {noCreditText}
          {settings.donationsOnlyAfterJokers &&
            ` ${adminVersion ? "Spenden geht" : "Spenden kannst du"} erst, wenn alle ${jokerWording.plural} aufgebraucht sind.`}
        </p>
      )}
      {settings.limitedToProductTypes.length > 0 && (
        <p>
          Das gilt nur für{" "}
          {namesListFormat.format(settings.limitedToProductTypes)}.
        </p>
      )}
    </>
  );
};

export default JokerExplanation;
