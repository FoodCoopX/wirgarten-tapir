import { RoundTexts } from "../../api-client";

export const PICKUP_LOCATION_FALLBACK_TITLE = "Abholort";
export const DELIVERY_CHARGE_FALLBACK_LABEL = "Lieferzuschlag";

export function getPickupLocationTitle(texts: RoundTexts): string {
  return texts.pickupLocationTitle || PICKUP_LOCATION_FALLBACK_TITLE;
}

export function getDeliveryChargeLabel(texts: RoundTexts): string {
  return texts.deliveryChargeLabel || DELIVERY_CHARGE_FALLBACK_LABEL;
}
