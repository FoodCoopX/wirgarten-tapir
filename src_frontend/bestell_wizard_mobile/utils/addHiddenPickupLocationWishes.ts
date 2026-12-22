import {
  BestellWizardGrowingPeriodChoice,
  PublicWaitingListEntryDetails,
} from "../../api-client";

export function addHiddenPickupLocationWishes(
  growingPeriod: BestellWizardGrowingPeriodChoice | undefined,
  waitingListEntryDetails: PublicWaitingListEntryDetails,
): BestellWizardGrowingPeriodChoice | undefined {
  if (growingPeriod === undefined) {
    return undefined;
  }

  return {
    ...growingPeriod,
    pickupLocations: [
      ...growingPeriod.pickupLocations,
      ...waitingListEntryDetails.hiddenPickupLocationWishes,
    ],
  };
}
