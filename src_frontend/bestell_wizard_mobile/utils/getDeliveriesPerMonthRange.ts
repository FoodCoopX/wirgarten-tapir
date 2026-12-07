import { DeliveryCycleEnum, PublicProductType } from "../../api-client";

export function getDeliveriesPerMonthRange(
  productTypes: PublicProductType[],
): { min: number; max: number } | undefined {
  const cycles = new Set(
    productTypes.map((productType) => productType.deliveryCycle),
  );

  if (
    cycles.has(DeliveryCycleEnum.Weekly) ||
    (cycles.has(DeliveryCycleEnum.OddWeeks) &&
      cycles.has(DeliveryCycleEnum.EvenWeeks))
  ) {
    return { min: 4, max: 5 };
  }

  if (
    cycles.has(DeliveryCycleEnum.OddWeeks) ||
    cycles.has(DeliveryCycleEnum.EvenWeeks)
  ) {
    return { min: 2, max: 3 };
  }

  if (cycles.has(DeliveryCycleEnum.EveryFourWeeks)) {
    return { min: 1, max: 2 };
  }

  return undefined;
}
