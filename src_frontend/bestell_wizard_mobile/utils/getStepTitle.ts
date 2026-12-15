import { BestellWizardSettings } from "../../bestell_wizard/types/BestellWizardSettings.ts";
import { Step } from "../types/Step.ts";

export function getStepTitle(
  step: Step,
  settings: BestellWizardSettings,
  isWaitingListOnly: boolean,
): string | undefined {
  switch (step) {
    case "1a_welcome":
      return settings.strings.step1aTitle;
    case "1b_welcome_waiting_list":
      return settings.strings.step1bTitle;
    case "2_first_name":
      return settings.strings.step2Title;
    case "3_product_type_choice":
      return settings.strings.step3Title;
    case "3b_growing_period_choice":
      return settings.strings.step3bTitle;
    case "5a_pickup_location_intro":
      return settings.strings.step5aTitle;
    case "5b_delivery_mode_choice":
      return "Abholung oder Hauslieferung?";
    case "5c_pickup_location_choice":
      return settings.strings.step5bTitle;
    case "5d_home_delivery_choice":
      return settings.strings.step5bHomeDeliveryTitle;
    case "5e_pickup_location_confirm_waiting_list":
      return settings.strings.step5cTitle;
    case "6a_coop_intro":
      return settings.strings.step6aTitle;
    case "6b_coop_shares":
    case "6b_association_membership":
      return settings.strings.step6bTitle;
    case "6d_association_deposit":
      return settings.associationDeposit.name;
    case "6c_coop_member_now":
      return settings.strings.step6cTitle;
    case "7_solidarity_contribution":
      return settings.strings.step4dTitle;
    case "8_personal_data":
      return settings.strings.step8Title;
    case "8b_delivery_address":
      return "Lieferadresse";
    case "9_banking_data":
      return settings.strings.step9Title;
    case "10_summary":
      return isWaitingListOnly
        ? settings.strings.step10TitleWaitingList
        : settings.strings.step10Title;
    case "11_legal":
      return settings.strings.step11Title;
    case "12_channel":
      return settings.strings.step12Title;
    case "13_feedback":
      return settings.strings.step13Title;
    case "14_confirmation":
      return settings.strings.step14Title;
    case "14b_confirmation_waiting_list":
      return settings.strings.step14bTitle;
    case "loading":
      return "";
  }

  // If the step is not one of the predefined ones, then it's a product type step
  const separatorIndex = step.lastIndexOf("_");
  const productId = step.slice(0, separatorIndex);
  const productType = settings.productTypes.find(
    (productType) => productType.id === productId,
  );
  if (productType === undefined) {
    return "Fehler: ungültiges Schritt " + step;
  }

  const subStep = step.slice(separatorIndex + 1);
  if (subStep === "intro") {
    return productType.titleBestellwizardIntro;
  }
  return productType.titleBestellwizardProductChoice;
}
