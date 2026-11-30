import { createRoot } from "react-dom/client";
import { getCsrfToken } from "../utils/getCsrfToken.ts";
import AssociationMembershipCard from "./association_membership/AssociationMembershipCard.tsx";
import MemberBankingDataBase from "./banking_data/MemberBankingDataBase.tsx";
import CoopSharesCard from "./coop_shares/CoopSharesCard.tsx";
import MemberDataDisclosureButton from "./data_disclosure/MemberDataDisclosureButton.tsx";
import DeliveryListCard from "./deliveries_and_jokers/DeliveryListCard.tsx";
import FuturePaymentsCard from "./future_payments/FuturePaymentsCard.tsx";
import MemberMailCategoryCard from "./mail_category/MemberMailCategoryCard.tsx";
import MemberMailingListsCard from "./mailing_lists/MemberMailingListsCard.tsx";
import PaymentExportExclusionPeriodBase from "./payment_export_exclusion/PaymentExportExclusionPeriodBase.tsx";
import MemberProfilePaymentRhythmBase from "./payment_rhythm/MemberProfilePaymentRhythmBase.tsx";
import PersonalDataDropdown from "./personal_data/PersonalDataDropdown.tsx";
import MemberProfileSolidarityContributionCard from "./solidarity_contribution/MemberProfileSolidarityContributionCard.tsx";
import SubscriptionCancellationCard from "./subscription_cancellation/SubscriptionCancellationCard.tsx";
import SubscriptionCards from "./subscriptions/SubscriptionCards.tsx";
import MemberProfileWaitingListCard from "./waiting_list/MemberProfileWaitingListCard.tsx";

const domNodeDeliveryListCard = document.getElementById("delivery_list_card");
if (domNodeDeliveryListCard) {
  const root = createRoot(domNodeDeliveryListCard);

  root.render(
    <DeliveryListCard
      memberId={domNodeDeliveryListCard.dataset.memberId!}
      areJokersEnabled={
        domNodeDeliveryListCard.dataset.jokersEnabled === "true"
      }
      areDonationsEnabled={
        domNodeDeliveryListCard.dataset.donationsEnabled === "true"
      }
      canChangePickupLocation={
        domNodeDeliveryListCard.dataset.canChangePickupLocation === "true"
      }
      membersCanChangePickupLocationThemselves={
        domNodeDeliveryListCard.dataset
          .membersCanChangePickupLocationThemselves === "true"
      }
      contactEmail={domNodeDeliveryListCard.dataset.contactEmail!}
      pickupLocationLabel={domNodeDeliveryListCard.dataset.pickupLocationLabel!}
      csrfToken={getCsrfToken()}
    />,
  );
} else {
  console.error("Failed to render delivery list card from React");
}

const contractTilesElement = document.getElementById("contract-tiles");
if (contractTilesElement) {
  const root = createRoot(contractTilesElement);
  const showCancellationCard =
    contractTilesElement.dataset.showCancellationCard === "True";
  root.render(
    <>
      <SubscriptionCards
        memberId={contractTilesElement.dataset.memberId!}
        csrfToken={getCsrfToken()}
        showContractEdit={
          contractTilesElement.dataset.showContractEdit === "True"
        }
        contactEmail={contractTilesElement.dataset.contactEmail!}
        adminVersion={contractTilesElement.dataset.userIsAdmin === "True"}
        isSupportingMemberAtNextContractStart={
          contractTilesElement.dataset.isSupportingMemberAtNextContractStart ===
          "True"
        }
        nextContractStartDate={
          contractTilesElement.dataset.nextContractStartDate
        }
        nextNonSupportingMembershipStartDate={
          contractTilesElement.dataset.nextNonSupportingMembershipStartDate
        }
      />
      {showCancellationCard && (
        <SubscriptionCancellationCard
          memberId={contractTilesElement.dataset.memberId!}
          csrfToken={getCsrfToken()}
        />
      )}
    </>,
  );
}

const domNodeWaitingListCard = document.getElementById(
  "member_profile_waiting_list_entry",
);
if (domNodeWaitingListCard) {
  const root = createRoot(domNodeWaitingListCard);

  root.render(
    <MemberProfileWaitingListCard
      memberId={domNodeWaitingListCard.dataset.memberId!}
      contactEmail={domNodeWaitingListCard.dataset.contactEmail!}
    />,
  );
} else {
  console.error("Failed to render waiting list card from React");
}

const domNodeSolidarityCard = document.getElementById(
  "member_profile_solidarity_contribution",
);
if (domNodeSolidarityCard) {
  const root = createRoot(domNodeSolidarityCard);

  root.render(
    <MemberProfileSolidarityContributionCard
      memberId={domNodeSolidarityCard.dataset.memberId!}
      contactEmail={domNodeSolidarityCard.dataset.contactEmail!}
      adminVersion={domNodeSolidarityCard.dataset.userIsAdmin === "True"}
      membersCanChangeContribution={
        domNodeSolidarityCard.dataset.membersCanChangeContribution === "True"
      }
    />,
  );
} else {
  console.error("Failed to render solidarity card from React");
}

const domNodeFuturePaymentsCard = document.getElementById(
  "future_payments_card",
);
if (domNodeFuturePaymentsCard) {
  const deliveryChargeEnabled =
    domNodeFuturePaymentsCard.dataset.deliveryChargeEnabled === "True";
  const root = createRoot(domNodeFuturePaymentsCard);

  root.render(
    <FuturePaymentsCard
      memberId={domNodeFuturePaymentsCard.dataset.memberId!}
      csrfToken={getCsrfToken()}
      deliveryChargeEnabled={deliveryChargeEnabled}
    />,
  );
}

const domNodePaymentRhythmButton = document.getElementById(
  "payment_rhythm_button",
);
if (domNodePaymentRhythmButton) {
  const root = createRoot(domNodePaymentRhythmButton);

  root.render(
    <MemberProfilePaymentRhythmBase
      memberId={domNodePaymentRhythmButton.dataset.memberId!}
      csrfToken={getCsrfToken()}
    />,
  );
} else {
  console.error("Failed to render payment rhythm button from React");
}

const domNodePaymentExportExclusionButton = document.getElementById(
  "payment_export_exclusion_period_button",
);
if (domNodePaymentExportExclusionButton) {
  const root = createRoot(domNodePaymentExportExclusionButton);

  root.render(
    <PaymentExportExclusionPeriodBase
      memberId={domNodePaymentExportExclusionButton.dataset.memberId!}
      csrfToken={getCsrfToken()}
    />,
  );
}

const domNodeCoopSharesCard = document.getElementById("coop_shares_card");
if (domNodeCoopSharesCard) {
  const root = createRoot(domNodeCoopSharesCard);

  root.render(
    <CoopSharesCard
      memberId={domNodeCoopSharesCard.dataset.memberId!}
      csrfToken={getCsrfToken()}
      adminVersion={domNodeCoopSharesCard.dataset.userIsAdmin === "True"}
    />,
  );
}

const domNodeMemberMailCategory = document.getElementById(
  "member_mail_category",
);
if (domNodeMemberMailCategory) {
  const root = createRoot(domNodeMemberMailCategory);

  root.render(
    <MemberMailCategoryCard
      memberId={domNodeMemberMailCategory.dataset.memberId!}
      csrfToken={getCsrfToken()}
    />,
  );
}

const domNodeMemberDataDisclosure = document.getElementById(
  "member_data_disclosure",
);
if (domNodeMemberDataDisclosure) {
  const root = createRoot(domNodeMemberDataDisclosure);

  root.render(
    <MemberDataDisclosureButton
      memberId={domNodeMemberDataDisclosure.dataset.memberId!}
      csrfToken={getCsrfToken()}
    />,
  );
}

const domNodePersonalDataDropdown = document.getElementById(
  "personal_data_dropdown",
);
if (domNodePersonalDataDropdown) {
  const root = createRoot(domNodePersonalDataDropdown);

  root.render(
    <PersonalDataDropdown
      memberId={domNodePersonalDataDropdown.dataset.memberId!}
      csrfToken={getCsrfToken()}
      extraEmailAddressesEnabled={
        domNodePersonalDataDropdown.dataset.extraEmailAddressesEnabled == "True"
      }
      hasHomeDelivery={
        domNodePersonalDataDropdown.dataset.hasHomeDelivery === "True"
      }
    />,
  );
}

const domNodeBankData = document.getElementById("bank_data_button");
if (domNodeBankData) {
  const root = createRoot(domNodeBankData);

  root.render(
    <MemberBankingDataBase
      memberId={domNodeBankData.dataset.memberId!}
      csrfToken={getCsrfToken()}
    />,
  );
}

const domNodeAssociationMembershipCard = document.getElementById(
  "association_membership_card",
);
if (domNodeAssociationMembershipCard) {
  const root = createRoot(domNodeAssociationMembershipCard);

  root.render(
    <AssociationMembershipCard
      memberId={domNodeAssociationMembershipCard.dataset.memberId!}
      csrfToken={getCsrfToken()}
    />,
  );
}

const domNodeMailingLists = document.getElementById("member_mailing_list");
if (domNodeMailingLists) {
  const root = createRoot(domNodeMailingLists);

  root.render(
    <MemberMailingListsCard
      memberId={domNodeMailingLists.dataset.memberId!}
      csrfToken={getCsrfToken()}
    />,
  );
}
