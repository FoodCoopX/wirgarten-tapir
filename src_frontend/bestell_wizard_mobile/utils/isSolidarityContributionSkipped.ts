import {
  PublicProductType,
  PublicWaitingListEntryDetails,
} from "../../api-client";
import { BestellWizardSettings } from "../../bestell_wizard/types/BestellWizardSettings.ts";
import { ShoppingCart } from "../../bestell_wizard/types/ShoppingCart.ts";
import { areAllOrderedProductsInWaitingList } from "../../bestell_wizard/utils/areAllOrderedProductsInWaitingList.ts";

export function isSolidarityContributionSkipped(
  settings: BestellWizardSettings,
  shoppingCart: ShoppingCart,
  productTypesInWaitingList: Set<PublicProductType>,
  waitingListEntryDetails: PublicWaitingListEntryDetails | undefined,
) {
  if (waitingListEntryDetails !== undefined) {
    return false;
  }

  return (
    settings.forceWaitingList ||
    areAllOrderedProductsInWaitingList(shoppingCart, productTypesInWaitingList)
  );
}
