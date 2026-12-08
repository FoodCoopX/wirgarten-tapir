import dayjs from "dayjs";
import React from "react";
import {
  LegalStatusEnum,
  PaymentRhythmEnum,
  PaymentsHelpTextSettings,
} from "../../api-client";
import { toApiDate } from "../../utils/apiDate.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateMonthAndYear } from "../../utils/formatDateMonthAndYear.ts";

interface PaymentsHelpTextProps {
  settings: PaymentsHelpTextSettings;
  trialPeriodEnabled: boolean;
  deliveryChargeEnabled: boolean;
}

const PROPORTIONAL_RULE_TEXT =
  "nur den Anteil, der auf deine Liefertermine fällt, z. B. bei 2 von 4 Lieferterminen die Hälfte des Monatspreises";

const NON_MONTHLY_RHYTHMS: Partial<
  Record<PaymentRhythmEnum, { adverb: string; months: string }>
> = {
  [PaymentRhythmEnum.Quarterly]: { adverb: "vierteljährlich", months: "drei" },
  [PaymentRhythmEnum.Semiannually]: { adverb: "halbjährlich", months: "sechs" },
  [PaymentRhythmEnum.Yearly]: { adverb: "jährlich", months: "zwölf" },
};

function joinNames(names: string[]) {
  if (names.length <= 1) {
    return names.join("");
  }
  return names.slice(0, -1).join(", ") + " und " + names[names.length - 1];
}

function buildRhythmText(settings: PaymentsHelpTextSettings) {
  const dueDay = settings.paymentDueDay;
  const rhythm = NON_MONTHLY_RHYTHMS[settings.paymentRhythm];

  if (rhythm === undefined) {
    return `Regelmäßige Beiträge zahlst du jeden Monat im Voraus, z. B. am ${dueDay}. April für April.`;
  }

  let text = `Regelmäßige Beiträge zahlst du ${rhythm.adverb} im Voraus: Am ${dueDay}. des ersten Monats eines Zeitraums wird der Betrag für ${rhythm.months} Monate auf einmal abgebucht. Die Zeiträume richten sich nach der Vertragsperiode. Beginnt ein Vertrag mitten in einem Zeitraum oder kommt etwas dazu, wird der fehlende Betrag im jeweiligen Monat abgebucht.`;
  if (settings.productTypesPricedPerDelivery.length > 0) {
    text += ` Für ${joinNames(settings.productTypesPricedPerDelivery)} wird immer monatlich abgebucht.`;
  }
  return text;
}

function buildTrialText(
  settings: PaymentsHelpTextSettings,
  deliveryChargeEnabled: boolean,
) {
  const concerned = ["deine Verträge", "einen Solidarbeitrag"];
  if (deliveryChargeEnabled) {
    concerned.push("einen Lieferzuschlag");
  }
  return `Monate, in denen deine Probezeit noch läuft, werden einzeln und erst im Folgemonat abgebucht, z. B. am ${settings.paymentDueDay}. Mai für April. Das gilt für ${joinNames(concerned)}. Im ersten Monat nach der Probezeit wird deshalb zweimal abgebucht: einmal nachträglich für den letzten Monat der Probezeit und einmal im Voraus.`;
}

function buildPartialMonthText(settings: PaymentsHelpTextSettings) {
  const withoutDelivery = joinNames(settings.productTypesWithoutDelivery);
  let text: string;

  if (settings.partialMonthProportionalModeActive) {
    text = `Beginnt, endet oder ändert sich dein Vertrag mitten im Monat, zahlst du für diesen Monat ${PROPORTIONAL_RULE_TEXT}.`;
    if (withoutDelivery) {
      text += ` Für ${withoutDelivery} gibt es keine Liefertermine, dort wird tagesgenau gerechnet.`;
    }
  } else {
    text =
      "Beginnt, endet oder ändert sich dein Vertrag mitten im Monat, zahlst du den vollen Monatspreis, wenn in diesem Monat genug Lieferungen auf deinen Vertrag fallen (bei wöchentlicher Lieferung 4, bei 14-täglicher 2, bei 4-wöchentlicher 1). Sonst zahlst du pro Lieferung.";
    if (withoutDelivery) {
      text += ` Für ${withoutDelivery} gibt es keine Liefertermine, dort zahlst du auch im angebrochenen Monat den vollen Monatspreis.`;
    }

    const startDate = settings.partialMonthProportionalStartDate;
    if (startDate <= toApiDate(dayjs().add(12, "month").toDate())) {
      text += ` Ab ${formatDateMonthAndYear(startDate)} zahlst du stattdessen ${PROPORTIONAL_RULE_TEXT}`;
      if (withoutDelivery) {
        text += `; für ${withoutDelivery} wird dann tagesgenau gerechnet`;
      }
      text += ".";
    }
  }

  if (settings.productTypesPricedPerDelivery.length > 0) {
    text += ` Für ${joinNames(settings.productTypesPricedPerDelivery)} zahlst du immer pro Lieferung.`;
  }

  return (
    text +
    " Ein Solidarbeitrag wird in angebrochenen Monaten tagesgenau berechnet. Was du für den Zeitraum schon bezahlt hast, wird abgezogen."
  );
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

function buildCoopSharesText(settings: PaymentsHelpTextSettings) {
  let text = `Genossenschaftsanteile zahlst du erst nach deinem Beitritt zur Genossenschaft: Der Betrag wird einmalig am ersten Abbuchungstag (${settings.paymentDueDay}. des Monats) ab deinem Beitrittsdatum abgebucht.`;
  if (settings.coopShareInstalmentAmount !== null) {
    text += ` Hast du Ratenzahlung gewählt, wird er stattdessen in monatlichen Raten zu je ${formatCurrency(settings.coopShareInstalmentAmount)} abgebucht, die erste Rate am selben Tag.`;
  }
  return text;
}

function buildAssociationFeeText(trialPeriodEnabled: boolean) {
  const text =
    "Den Vereinsbeitrag zahlst du ab deinem Eintritt in den Verein, für den Eintrittsmonat tagesgenau. Er wird wie deine anderen regelmäßigen Beiträge im Voraus abgebucht";
  if (!trialPeriodEnabled) {
    return text + ".";
  }
  return (
    text +
    ", auch während der Probezeit. Trittst du während der Probezeit ein, wird der Beitrag für den Eintrittsmonat erst im Folgemonat abgebucht."
  );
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
        und wofür. Unter „Berechnung anzeigen“ siehst du, wie sich ein Betrag
        zusammensetzt. Wenn sich an deinen Verträgen etwas ändert (z. B. weil du
        weitere Anteile zeichnest), passt sich die Liste automatisch an.
      </p>
      <h6>Wann wird abgebucht?</h6>
      <p>{buildRhythmText(settings)}</p>
      {trialPeriodEnabled && (
        <>
          <h6>Während der Probezeit</h6>
          <p>{buildTrialText(settings, deliveryChargeEnabled)}</p>
        </>
      )}
      <h6>Angebrochene Monate</h6>
      <p>{buildPartialMonthText(settings)}</p>
      {deliveryChargeEnabled && (
        <>
          <h6>Lieferzuschlag</h6>
          <p>{buildDeliveryChargeText(settings)}</p>
        </>
      )}
      {settings.legalStatus === LegalStatusEnum.Coop && (
        <>
          <h6>Genossenschaftsanteile</h6>
          <p>{buildCoopSharesText(settings)}</p>
        </>
      )}
      {settings.legalStatus === LegalStatusEnum.Association && (
        <>
          <h6>Vereinsbeitrag</h6>
          <p>{buildAssociationFeeText(trialPeriodEnabled)}</p>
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
