import dayjs from "dayjs";
import React from "react";
import { PaymentRhythmEnum, PaymentsHelpTextSettings } from "../../api-client";
import { toApiDate } from "../../utils/apiDate.ts";
import { formatDateMonthAndYear } from "../../utils/formatDateMonthAndYear.ts";

interface PaymentsHelpTextProps {
  settings: PaymentsHelpTextSettings;
  trialPeriodEnabled: boolean;
  deliveryChargeEnabled: boolean;
}

function buildRhythmText(rhythm: PaymentRhythmEnum, dueDay: number) {
  switch (rhythm) {
    case PaymentRhythmEnum.Quarterly:
      return `Du zahlst vierteljährlich im Voraus: Der Betrag für drei Monate wird am ${dueDay}. des ersten dieser Monate auf einmal abgebucht.`;
    case PaymentRhythmEnum.Semiannually:
      return `Du zahlst halbjährlich im Voraus: Der Betrag für sechs Monate wird am ${dueDay}. des ersten dieser Monate auf einmal abgebucht.`;
    case PaymentRhythmEnum.Yearly:
      return `Du zahlst jährlich im Voraus: Der Betrag für zwölf Monate wird am ${dueDay}. des ersten dieser Monate auf einmal abgebucht.`;
    default:
      return `Du zahlst jeden Monat im Voraus, z. B. am ${dueDay}. April für April.`;
  }
}

const PROPORTIONAL_RULE_EXAMPLE =
  "z. B. bei 2 von 4 Lieferterminen die Hälfte des Monatspreises";

function buildPartialMonthText(settings: PaymentsHelpTextSettings) {
  if (settings.partialMonthProportionalModeActive) {
    return `Beginnt, endet oder ändert sich dein Vertrag mitten im Monat, zahlst du für diesen Monat nur den Anteil, der auf deine Liefertermine fällt, ${PROPORTIONAL_RULE_EXAMPLE}.`;
  }

  let text =
    "Beginnt, endet oder ändert sich dein Vertrag mitten im Monat, zahlst du den vollen Monatspreis, wenn in diesem Monat genug Lieferungen auf deinen Vertrag fallen (bei wöchentlicher Lieferung 4, bei 14-täglicher 2, bei 4-wöchentlicher 1). Sonst zahlst du pro Lieferung.";

  const startDate = settings.partialMonthProportionalStartDate;
  if (startDate <= toApiDate(dayjs().add(12, "month").toDate())) {
    text += ` Ab ${formatDateMonthAndYear(startDate)} zahlst du stattdessen nur den Anteil, der auf deine Liefertermine fällt, ${PROPORTIONAL_RULE_EXAMPLE}.`;
  }

  return text;
}

function buildDeliveryChargeText(settings: PaymentsHelpTextSettings) {
  let text =
    "Erhebt dein Abholort einen Lieferzuschlag, zahlst du ihn pro Lieferung, z. B. 1,50 € × 4 Lieferungen = 6,00 €.";
  if (settings.jokerCreditsEnabled) {
    text +=
      " Setzt du einen Joker ein, bekommst du den Zuschlag mit der Joker-Gutschrift zurück.";
  }
  if (settings.deliveryDonationEnabled) {
    text +=
      " Spendest du eine Lieferung, bleibt der Zuschlag bestehen, weil sie trotzdem geliefert wird.";
  }
  return text;
}

const PaymentsHelpText: React.FC<PaymentsHelpTextProps> = ({
  settings,
  trialPeriodEnabled,
  deliveryChargeEnabled,
}) => {
  return (
    <div>
      <p>
        Hier siehst du, welche Beträge wann von deinem Konto abgebucht werden
        und wofür. Unter „Berechnung anzeigen“ steht bei jedem Betrag, wie er
        sich zusammensetzt. Wenn sich an deinen Verträgen etwas ändert (z. B.
        weil du weitere Anteile zeichnest), passt sich die Liste automatisch an.
      </p>
      <h6>Wann wird abgebucht?</h6>
      <p>{buildRhythmText(settings.paymentRhythm, settings.paymentDueDay)}</p>
      {trialPeriodEnabled && (
        <>
          <h6>Während der Probezeit</h6>
          <p>
            Monate, in denen deine Probezeit noch läuft, werden einzeln und erst
            im Folgemonat abgebucht, z. B. am {settings.paymentDueDay}. Mai für
            April. Im ersten Monat nach der Probezeit wird deshalb zweimal
            abgebucht: einmal nachträglich für den letzten Monat der Probezeit
            und einmal im Voraus.
          </p>
        </>
      )}
      <h6>Angebrochene Monate</h6>
      <p>
        {buildPartialMonthText(settings)} Ein Solidarbeitrag wird in solchen
        Monaten tagesgenau berechnet. Was du für den Zeitraum schon bezahlt
        hast, wird abgezogen.
      </p>
      {deliveryChargeEnabled && (
        <>
          <h6>Lieferzuschlag</h6>
          <p>{buildDeliveryChargeText(settings)}</p>
        </>
      )}
      <h6>Gutschriften</h6>
      <p>
        Grün markierte Gutschriften sind Beträge, die du zurückbekommst
        {settings.jokerCreditsEnabled && ", z. B. für einen eingesetzten Joker"}
        . Sie werden dir überwiesen. Bereits überwiesene Gutschriften findest du
        unter „Vergangene Zahlungen anzeigen“.
      </p>
      <h6>Status</h6>
      <p className={"mb-0"}>
        <strong>Geplant:</strong> Die Abbuchung steht noch bevor.
        <br />
        <strong>Offen:</strong> Der Betrag ist fällig, aber noch nicht
        eingezogen.
        <br />
        <strong>Bezahlt:</strong> Der Betrag wurde eingezogen.
      </p>
    </div>
  );
};

export default PaymentsHelpText;
