import dayjs from "dayjs";

// Same rule as the backend: a growing period owns the ISO weeks whose Thursday it contains.
export function getIsoWeekInPeriod(
  week: number,
  periodStart: Date,
  periodEnd: Date,
): { monday: Date; sunday: Date } | null {
  if (!Number.isInteger(week)) {
    return null;
  }

  for (
    let year = periodStart.getFullYear();
    year <= periodEnd.getFullYear();
    year++
  ) {
    const january4 = dayjs(new Date(year, 0, 4));
    const daysSinceMonday = (january4.day() + 6) % 7;
    const thursday = january4.add(3 - daysSinceMonday + 7 * (week - 1), "day");

    if (thursday.year() !== year) continue;
    if (thursday.isBefore(periodStart, "day")) continue;
    if (thursday.isAfter(periodEnd, "day")) continue;

    return {
      monday: thursday.subtract(3, "day").toDate(),
      sunday: thursday.add(3, "day").toDate(),
    };
  }

  return null;
}
