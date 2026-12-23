import {
  AssociationMembershipType,
  BestellWizardGrowingPeriodChoice,
  BestellWizardImages,
  BestellWizardStrings,
  LegalStatusEnum,
  PublicAssociationDepositSettings,
  PublicPickupLocation,
  PublicProductType,
  type SolidarityStepPositionEnum,
} from "../../api-client";
import { TapirTheme } from "../../types/TapirTheme.ts";

export type BestellWizardSettings = {
  associationDeposit: PublicAssociationDepositSettings;
  theme: TapirTheme;
  pickupLocations: PublicPickupLocation[];
  productTypes: PublicProductType[];
  associationMembershipTypes: AssociationMembershipType[];
  priceOfAShare: number;
  coopMinShares: number;
  coopShareInstalmentsEnabled: boolean;
  coopShareInstalmentAmount: number;
  allowInvestingMembership: boolean;
  associationsAllowInvestingMembership: boolean;
  forceWaitingList: boolean;
  showCoopContent: boolean;
  labelCheckboxSepaMandat: string;
  explanationCheckboxSepaMandat: string;
  labelCheckboxContractPolicy: string;
  explanationCheckboxContractPolicy: string;
  trialPeriodLengthInWeeks: number;
  paymentRhythmChoices: { [key: string]: string };
  studentStatusAllowed: boolean;
  phoneNumberRequired: boolean;
  pseudonymEnabled: boolean;
  introEnabled: boolean;
  productTypeIdsThatAreAlreadyAtCapacity: string[];
  productIdsThatAreAlreadyAtCapacity: string[];
  coopStatuteLink: string;
  organizationName: string;
  logoUrl: string;
  contactMailAddress: string;
  websiteUrl: string;
  distributionChannels: { [key: string]: string };
  solidarityContributionChoices: string[];
  solidarityContributionMinimum: number | null;
  solidarityContributionDefault: number;
  feedbackStepEnabled: boolean;
  growingPeriodChoices: BestellWizardGrowingPeriodChoice[];
  solidarityStepPosition: SolidarityStepPositionEnum;
  legalStatus: LegalStatusEnum;
  strings: BestellWizardStrings;
  images: BestellWizardImages;
  debug: boolean;
};
