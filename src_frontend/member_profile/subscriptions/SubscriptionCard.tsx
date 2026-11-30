import "dayjs/locale/de";
import React, { useState } from "react";
import { Card, Modal } from "react-bootstrap";
import { PublicProductType, PublicSubscription } from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateNumeric } from "../../utils/formatDateNumeric.ts";
import { isSubscriptionActive } from "../../utils/isSubscriptionActive.ts";

interface SubscriptionCardProps {
  subscriptions: PublicSubscription[];
  productType: PublicProductType;
  bestellWizardUrl: string;
  showContractEdit: boolean;
  contactEmail: string;
  adminVersion: boolean;
  isSupportingMemberAtNextContractStart: boolean;
  nextContractStartDate?: string;
  nextNonSupportingMembershipStartDate?: string;
}

const SubscriptionCard: React.FC<SubscriptionCardProps> = ({
  subscriptions,
  productType,
  bestellWizardUrl,
  showContractEdit,
  contactEmail,
  adminVersion,
  isSupportingMemberAtNextContractStart,
  nextContractStartDate,
  nextNonSupportingMembershipStartDate,
}) => {
  const [showSupportingMembershipWarning, setShowSupportingMembershipWarning] =
    useState(false);

  function buildHelpText() {
    if (adminVersion) {
      return (
        <p className={"mb-0"}>
          Beachte: Das Mitglied kann seine Vertragskonstellation ändern, solange
          sie insgesamt nicht kleiner wird als die bisherige. Nur du als Admin
          kannst die Anteile insgesamt reduzieren.
        </p>
      );
    }
    const contactEmailLink = (
      <a href={"mailto:" + contactEmail}>{contactEmail}</a>
    );
    return (
      <p className={"mb-0"}>
        Beachte: Du kannst deine Vertragskonstellation ändern, solange sie
        insgesamt nicht kleiner wird als deine bisherige. Du kannst zum Beispiel
        einen größeren Anteil gegen mehrere kleinere tauschen, wenn sie zusammen
        mindestens gleich groß sind. Möchtest du deine Anteile insgesamt
        reduzieren, wende dich bitte an die Verwaltung ({contactEmailLink}).
      </p>
    );
  }

  function onContractButtonClicked() {
    if (!isSupportingMemberAtNextContractStart) {
      location.assign(bestellWizardUrl);
      return;
    }
    setShowSupportingMembershipWarning(true);
  }

  function buildSupportingMembershipWarningText() {
    const nextStartDate = nextNonSupportingMembershipStartDate
      ? formatDateNumeric(nextNonSupportingMembershipStartDate)
      : undefined;
    const earliestPossibleStart = nextContractStartDate
      ? formatDateNumeric(nextContractStartDate)
      : undefined;

    if (adminVersion) {
      return (
        <>
          <p>Dieses Mitglied ist Fördermitglied.</p>
          {nextStartDate ? (
            <p>
              Ab dem <strong>{nextStartDate}</strong> kann es Produktverträge
              abschließen. Du kannst den Bestell-Wizard trotzdem öffnen und dort
              eine Vertragsperiode ab diesem Datum wählen.
            </p>
          ) : (
            <p>
              Ändere zuerst unter „Mitglieder“ den Mitgliedschaftstyp; erst
              danach sind Produktverträge möglich.
              {earliestPossibleStart && (
                <>
                  {" "}
                  Der nächste mögliche Vertragsstart ist der{" "}
                  <strong>{earliestPossibleStart}</strong>.
                </>
              )}
            </p>
          )}
        </>
      );
    }

    return (
      <>
        {nextStartDate ? (
          <p>
            Du bist aktuell noch Fördermitglied. Ab dem{" "}
            <strong>{nextStartDate}</strong> kannst du Produktverträge
            abschließen. Du kannst den Bestell-Wizard trotzdem öffnen und dort
            eine Vertragsperiode ab diesem Datum wählen.
          </p>
        ) : (
          <p>
            Du bist Fördermitglied. Produktverträge kannst du erst abschließen,
            nachdem die Verwaltung deinen Mitgliedschaftstyp geändert hat. Bitte
            wende dich an die Verwaltung (
            <a href={"mailto:" + contactEmail}>{contactEmail}</a>).
            {earliestPossibleStart && (
              <>
                {" "}
                Der nächste mögliche Vertragsstart ist der{" "}
                <strong>{earliestPossibleStart}</strong>.
              </>
            )}
          </p>
        )}
      </>
    );
  }

  return (
    <>
      <Card>
        <Card.Body>
          <div className={"contract-tile-number"}>
            <strong>
              {subscriptions.reduce(
                (sum, subscription) =>
                  isSubscriptionActive(subscription)
                    ? sum + subscription.quantity
                    : sum,
                0,
              )}
            </strong>
            {" ×"}
          </div>
          <strong>{productType.name}</strong>
          {subscriptions.length > 0 && (
            <>
              <hr />
              <small className={"d-flex flex-column"}>
                {subscriptions.map((subscription) => (
                  <span
                    className={
                      "d-flex flex-column " +
                      (isSubscriptionActive(subscription)
                        ? ""
                        : "fw-light text-secondary")
                    }
                    key={subscription.productId}
                  >
                    <span>
                      <strong>{subscription.quantity}</strong>
                      {" × "}
                      {subscription.productName}{" "}
                    </span>
                    <span>
                      {formatDateNumeric(subscription.startDate)}
                      {subscription.endDate && (
                        <>
                          {" - "}
                          {formatDateNumeric(subscription.endDate)}
                        </>
                      )}
                    </span>
                  </span>
                ))}
              </small>
            </>
          )}
        </Card.Body>
        <Card.Footer>
          <div
            className={
              "d-flex flex-row justify-content-between align-items-center"
            }
          >
            <span>
              <strong>
                {formatCurrency(
                  subscriptions.reduce(
                    (sum, subscription) =>
                      isSubscriptionActive(subscription)
                        ? sum + subscription.monthlyPrice
                        : sum,
                    0,
                  ),
                )}
              </strong>
              <small>
                {" "}
                / {productType.pricePerDelivery ? "Lieferung" : "Monat"}
              </small>
            </span>
            {showContractEdit && (
              <div className={"d-flex flex-row gap-2"}>
                {subscriptions.length > 0 && (
                  <TapirHelpButton text={buildHelpText()} />
                )}
                <TapirButton
                  variant={"outline-primary"}
                  icon={subscriptions.length == 0 ? "add" : "contract_edit"}
                  onClick={onContractButtonClicked}
                />
              </div>
            )}
          </div>
        </Card.Footer>
      </Card>
      <Modal
        show={showSupportingMembershipWarning}
        onHide={() => setShowSupportingMembershipWarning(false)}
        centered={true}
      >
        <Modal.Header closeButton={true}>
          <Modal.Title>Fördermitgliedschaft</Modal.Title>
        </Modal.Header>
        <Modal.Body>{buildSupportingMembershipWarningText()}</Modal.Body>
        <Modal.Footer>
          <TapirButton
            variant={"outline-secondary"}
            text={"Schließen"}
            icon={"close"}
            onClick={() => setShowSupportingMembershipWarning(false)}
          />
          {nextNonSupportingMembershipStartDate && (
            <TapirButton
              variant={"outline-primary"}
              text={"Weiter zum Bestell-Wizard"}
              icon={"arrow_forward"}
              onClick={() => location.assign(bestellWizardUrl)}
            />
          )}
        </Modal.Footer>
      </Modal>
    </>
  );
};

export default SubscriptionCard;
