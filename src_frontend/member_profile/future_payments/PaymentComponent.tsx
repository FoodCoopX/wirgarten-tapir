import React from "react";
import { Badge } from "react-bootstrap";
import { ExtendedPayment, Payment } from "../../api-client";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { toApiDate } from "../../utils/apiDate.ts";
import { formatCoopShareLabel } from "../../utils/formatCoopShareLabel.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateNumeric } from "../../utils/formatDateNumeric.ts";
import formatSubscription from "../../utils/formatSubscription.ts";
import { getMaximumDate } from "../../utils/getMaximumDate.ts";
import { getMinimumDate } from "../../utils/getMinimumDate.ts";
import CalculationExplanation from "./CalculationExplanation.tsx";

interface PaymentProps {
  extendedPayment: ExtendedPayment;
  trialPeriodEnabled: boolean;
}

function getStartDate(extendedPayment: ExtendedPayment) {
  const paymentRangeStart =
    extendedPayment.payment.subscriptionPaymentRangeStart;

  const subscriptionStartDates = extendedPayment.subscriptions.map(
    (subscription) => subscription.startDate,
  );

  const contributionsStartDates = extendedPayment.solidarityContributions.map(
    (contribution) => contribution.startDate,
  );

  const membershipStartDates = extendedPayment.associationMemberships.map(
    (membership) => membership.startDate,
  );

  const candidates = [
    ...subscriptionStartDates,
    ...contributionsStartDates,
    ...membershipStartDates,
  ];

  if (candidates.length === 0) {
    return paymentRangeStart!;
  }

  return getMaximumDate([getMinimumDate(candidates), paymentRangeStart!]);
}

function getEndDate(extendedPayment: ExtendedPayment) {
  const paymentRangeEnd = extendedPayment.payment.subscriptionPaymentRangeEnd;

  const subscriptionEndDates = extendedPayment.subscriptions.map(
    (subscription) => subscription.endDate ?? "9999-12-31",
  );

  const contributionEndDates = extendedPayment.solidarityContributions.map(
    (contribution) => contribution.endDate,
  );

  const membershipEndDates = extendedPayment.associationMemberships.map(
    (membership) => membership.endDate ?? "9999-12-31",
  );

  const candidates = [
    ...subscriptionEndDates,
    ...contributionEndDates,
    ...membershipEndDates,
  ];

  if (candidates.length === 0) {
    return paymentRangeEnd!;
  }

  return getMinimumDate([getMaximumDate(candidates), paymentRangeEnd!]);
}

function partialMonthText(extendedPayment: ExtendedPayment) {
  if (
    getStartDate(extendedPayment) !==
      extendedPayment.payment.subscriptionPaymentRangeStart ||
    getEndDate(extendedPayment) !==
      extendedPayment.payment.subscriptionPaymentRangeEnd
  ) {
    return " (anteilig für Monat)";
  }
  return "";
}

function trialPeriodText(
  extendedPayment: ExtendedPayment,
  trialPeriodEnabled: boolean,
) {
  if (
    !trialPeriodEnabled ||
    !extendedPayment.payment.subscriptionPaymentRangeEnd
  ) {
    return "";
  }

  if (
    extendedPayment.payment.dueDate >
    extendedPayment.payment.subscriptionPaymentRangeEnd
  ) {
    return " (Probezeit)";
  }

  return "";
}

function getBadgeBackground(payment: Payment) {
  if (payment.dueDate > toApiDate(new Date())) {
    return "info";
  }

  switch (payment.status) {
    case "OPEN":
      return "danger";
    case "EXPORTED":
      return "info";
    case "PAID":
      return "success";
    default:
      return "info";
  }
}

function getBadgeText(payment: Payment) {
  if (payment.dueDate > toApiDate(new Date())) {
    return "Ausstehend";
  }

  switch (payment.status) {
    case "OPEN":
      return "Offen";
    case "EXPORTED":
      return "An Bank gemeldet";
    case "PAID":
      return "Bezahlt";
    default:
      return payment.status;
  }
}

function buildDeliveries(deliveryDates: string[]) {
  if (deliveryDates.length < 6) {
    return deliveryDates
      .toSorted()
      .map((deliveryDate) => formatDateNumeric(deliveryDate))
      .join(", ");
  }

  return (
    <TapirHelpButton
      buttonSize={"sm"}
      title={"Liefertage"}
      text={deliveryDates
        .toSorted()
        .map((deliveryDate) => formatDateNumeric(deliveryDate))
        .join(", ")}
    />
  );
}

const PaymentComponent: React.FC<PaymentProps> = ({
  extendedPayment,
  trialPeriodEnabled,
}) => {
  return (
    <div key={extendedPayment.payment.id}>
      <div className={"d-flex flex-column align-items-center"}>
        <strong>{formatCurrency(extendedPayment.payment.amount)}</strong>
        <span className={"text-break"}>
          {extendedPayment.payment.mandateRef}
        </span>
        {extendedPayment.subscriptions.map((subscription) => (
          <span key={subscription.id}>
            {formatSubscription(subscription)}
            {partialMonthText(extendedPayment)}
            {trialPeriodText(extendedPayment, trialPeriodEnabled)}
          </span>
        ))}
        {extendedPayment.coopShareTransactions.map((transaction) => (
          <span key={transaction.id}>
            {transaction.quantity}
            {" × " + formatCoopShareLabel(transaction.quantity)}
            {extendedPayment.payment.instalmentNumber &&
              extendedPayment.numberOfInstalments &&
              ", Rate " +
                extendedPayment.payment.instalmentNumber +
                " von " +
                extendedPayment.numberOfInstalments}
          </span>
        ))}
        {extendedPayment.solidarityContributions.length > 0 && (
          <span>
            Solidarbeitrag{partialMonthText(extendedPayment)}
            {trialPeriodText(extendedPayment, trialPeriodEnabled)}
          </span>
        )}
        {extendedPayment.associationMemberships.map((membership) => (
          <span key={membership.id}>
            Vereinsmitgliedschaft {membership.type.name}{" "}
            {extendedPayment.associationMemberships.length > 1 && (
              <span>
                {formatDateNumeric(membership.startDate)} {" -> "}{" "}
                {membership.endDate
                  ? formatDateNumeric(membership.endDate)
                  : "kein Ende"}
              </span>
            )}
          </span>
        ))}
        {extendedPayment.payment.type === "payment_type_delivery_charge" && (
          <span style={{ textAlign: "center" }}>
            {extendedPayment.deliveryChargePickupLocation
              ? `Lieferzuschlag ${extendedPayment.deliveryChargePickupLocation.name}`
              : "Lieferzuschlag"}{" "}
            {formatCurrency(
              extendedPayment.payment.amount /
                extendedPayment.deliveryDates.length,
            )}{" "}
            pro Lieferung
            <br />
            <span
              style={{ width: "100%" }}
              className={"d-flex justify-content-center"}
            >
              {buildDeliveries(extendedPayment.deliveryDates)}
            </span>
          </span>
        )}
        {(extendedPayment.subscriptions.length > 0 ||
          extendedPayment.solidarityContributions.length > 0 ||
          extendedPayment.associationMemberships.length > 0 ||
          extendedPayment.payment.type === "payment_type_delivery_charge") && (
          <span>
            {formatDateNumeric(getStartDate(extendedPayment))}
            {" -> "}
            {formatDateNumeric(getEndDate(extendedPayment))}
          </span>
        )}
        {extendedPayment.excludedFromExport && (
          <span className={"fst-italic"}>Kein Einzug per Lastschrift</span>
        )}
        <Badge bg={getBadgeBackground(extendedPayment.payment)}>
          {getBadgeText(extendedPayment.payment)}
        </Badge>
        <CalculationExplanation
          text={extendedPayment.payment.calculationExplanation}
        />
      </div>
    </div>
  );
};

export default PaymentComponent;
