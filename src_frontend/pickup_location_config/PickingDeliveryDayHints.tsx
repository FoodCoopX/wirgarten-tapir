import React from "react";
import { Alert } from "react-bootstrap";
import {
  OpeningTimeRow,
  sortOpeningTimes,
  WEEKDAYS,
} from "./pickupLocationForm.ts";

const MONDAY = 0;
const SATURDAY = 5;
const SUNDAY = 6;

const weekdayListFormat = new Intl.ListFormat("de", { type: "conjunction" });

interface PickingDeliveryDayHintsProps {
  openingTimes: OpeningTimeRow[];
  pickingOpeningTime: OpeningTimeRow;
}

const PickingDeliveryDayHints: React.FC<PickingDeliveryDayHintsProps> = ({
  openingTimes,
  pickingOpeningTime,
}) => {
  if (openingTimes.length < 2) return null;

  const [deliveryDay, ...otherDays] = [
    ...new Set<number>(
      sortOpeningTimes(openingTimes).map(
        (openingTime) => openingTime.dayOfWeek,
      ),
    ),
  ];
  const timesOnDeliveryDay = openingTimes.filter(
    (openingTime) => openingTime.dayOfWeek === deliveryDay,
  ).length;
  const otherDaysList = weekdayListFormat.format(
    otherDays.map((day) => WEEKDAYS[day]),
  );
  let firstDayBeforeMonday = [SUNDAY, SATURDAY].find((day) =>
    otherDays.includes(day),
  );
  while (
    firstDayBeforeMonday !== undefined &&
    otherDays.includes(firstDayBeforeMonday - 1)
  ) {
    firstDayBeforeMonday--;
  }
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
          (otherDays.length > 1
            ? ` ${otherDaysList} sind weitere Abholmöglichkeiten für dieselbe Lieferung und werden nicht extra kommissioniert.`
            : ` ${otherDaysList} ist eine weitere Abholmöglichkeit für dieselbe Lieferung und wird nicht extra kommissioniert.`)}
        {timesOnDeliveryDay > 1 &&
          (timesOnDeliveryDay > 2
            ? ` Die weiteren Abholzeiten am ${WEEKDAYS[deliveryDay]} werden nicht übernommen.`
            : ` Die weitere Abholzeit am ${WEEKDAYS[deliveryDay]} wird nicht übernommen.`)}
      </Alert>
      {deliveryDay === MONDAY && firstDayBeforeMonday !== undefined && (
        <Alert variant={"warning"} className={"small mt-2 mb-0 py-2"}>
          Die Woche beginnt am Montag: Wird die Ware schon am{" "}
          {WEEKDAYS[firstDayBeforeMonday]} geliefert und bis Montag abgeholt,
          steht in der Kommissionierung trotzdem Montag als Liefertag.
        </Alert>
      )}
    </>
  );
};

export default PickingDeliveryDayHints;
