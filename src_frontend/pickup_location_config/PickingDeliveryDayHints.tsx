import React from "react";
import { Alert } from "react-bootstrap";
import { OpeningTimeRow, WEEKDAYS } from "./pickupLocationForm.ts";

const MONDAY = 0;
const SATURDAY = 5;
const SUNDAY = 6;

function joinWithAnd(words: string[]) {
  if (words.length <= 1) return words.join("");
  return `${words.slice(0, -1).join(", ")} und ${words.at(-1)}`;
}

interface PickingDeliveryDayHintsProps {
  openingTimes: OpeningTimeRow[];
  pickingOpeningTime: OpeningTimeRow;
}

const PickingDeliveryDayHints: React.FC<PickingDeliveryDayHintsProps> = ({
  openingTimes,
  pickingOpeningTime,
}) => {
  if (openingTimes.length < 2) return null;

  const deliveryDay = pickingOpeningTime.dayOfWeek;
  const otherDays: number[] = [
    ...new Set(openingTimes.map((openingTime) => openingTime.dayOfWeek)),
  ]
    .filter((day) => day !== deliveryDay)
    .sort((a, b) => a - b);
  const moreTimesOnDeliveryDay =
    openingTimes.filter((openingTime) => openingTime.dayOfWeek === deliveryDay)
      .length - 1;
  const weekendDay = [SATURDAY, SUNDAY].find((day) => otherDays.includes(day));
  const times =
    pickingOpeningTime.openTime && pickingOpeningTime.closeTime
      ? `, ${pickingOpeningTime.openTime}–${pickingOpeningTime.closeTime} Uhr`
      : "";

  return (
    <>
      <Alert variant={"info"} className={"small mt-3 mb-0 py-2"}>
        In der Kommissionierung wird dieser Abholort mit{" "}
        <strong>
          {WEEKDAYS[deliveryDay]}
          {times}
        </strong>{" "}
        geführt.
        {otherDays.length > 0 &&
          ` ${joinWithAnd(otherDays.map((day) => WEEKDAYS[day]))} ${
            otherDays.length > 1
              ? "sind weitere Abholmöglichkeiten"
              : "ist eine weitere Abholmöglichkeit"
          } für dieselbe Lieferung und ${
            otherDays.length > 1 ? "werden" : "wird"
          } nicht extra kommissioniert.`}
        {moreTimesOnDeliveryDay > 0 &&
          (moreTimesOnDeliveryDay > 1
            ? ` Die weiteren Abholzeiten am ${WEEKDAYS[deliveryDay]} werden nicht übernommen.`
            : ` Die weitere Abholzeit am ${WEEKDAYS[deliveryDay]} wird nicht übernommen.`)}
      </Alert>
      {deliveryDay === MONDAY && weekendDay !== undefined && (
        <Alert variant={"warning"} className={"small mt-2 mb-0 py-2"}>
          Die Woche beginnt am Montag: Wird die Ware schon am{" "}
          {WEEKDAYS[weekendDay]} geliefert und bis Montag abgeholt, steht in der
          Kommissionierung trotzdem Montag als Liefertag.
        </Alert>
      )}
    </>
  );
};

export default PickingDeliveryDayHints;
