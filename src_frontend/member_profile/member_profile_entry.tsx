import { createRoot } from "react-dom/client";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import { mountHelpButtons } from "../components/mountHelpButtons.tsx";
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
      jokerWording={JSON.parse(domNodeDeliveryListCard.dataset.jokerWording!)}
      adminVersion={domNodeDeliveryListCard.dataset.userIsAdmin === "True"}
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
        showContractEdit={
          contractTilesElement.dataset.showContractEdit === "True"
        }
        contactEmail={contractTilesElement.dataset.contactEmail!}
        adminVersion={contractTilesElement.dataset.userIsAdmin === "True"}
        membersCanUpdateContracts={
          contractTilesElement.dataset.membersCanUpdateContracts === "True"
        }
      />
      {showCancellationCard && (
        <SubscriptionCancellationCard
          memberId={contractTilesElement.dataset.memberId!}
          adminVersion={contractTilesElement.dataset.userIsAdmin === "True"}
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
      pickupLocationLabel={domNodeWaitingListCard.dataset.pickupLocationLabel!}
      adminVersion={domNodeWaitingListCard.dataset.userIsAdmin === "True"}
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
      deliveryChargeEnabled={deliveryChargeEnabled}
      adminVersion={domNodeFuturePaymentsCard.dataset.userIsAdmin === "True"}
    />,
  );
}

const domNodePaymentRhythmHelpButton = document.getElementById(
  "payment_rhythm_help_button",
);
if (domNodePaymentRhythmHelpButton) {
  const root = createRoot(domNodePaymentRhythmHelpButton);
  const contactEmail = domNodePaymentRhythmHelpButton.dataset.contactEmail!;

  root.render(
    <TapirHelpButton
      buttonSize={"sm"}
      text={
        <>
          Wenn du dein Zahlungsintervall ändern möchtest, wende dich bitte an
          die Verwaltung (<a href={`mailto:${contactEmail}`}>{contactEmail}</a>
          ).
        </>
      }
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
    />,
  );
}

const domNodeCoopSharesCard = document.getElementById("coop_shares_card");
if (domNodeCoopSharesCard) {
  const root = createRoot(domNodeCoopSharesCard);

  root.render(
    <CoopSharesCard
      memberId={domNodeCoopSharesCard.dataset.memberId!}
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
      adminVersion={domNodeMemberMailCategory.dataset.userIsAdmin === "True"}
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
      adminVersion={domNodeBankData.dataset.userIsAdmin === "True"}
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
      adminVersion={
        domNodeAssociationMembershipCard.dataset.userIsAdmin === "True"
      }
    />,
  );
}

const domNodeMailingLists = document.getElementById("member_mailing_list");
if (domNodeMailingLists) {
  const root = createRoot(domNodeMailingLists);

  root.render(
    <MemberMailingListsCard memberId={domNodeMailingLists.dataset.memberId!} />,
  );
}

const domNodeLinkCardHelpButton = document.getElementById(
  "member_link_card_help_button",
);
if (domNodeLinkCardHelpButton) {
  const root = createRoot(domNodeLinkCardHelpButton);

  root.render(
    <TapirHelpButton
      title={domNodeLinkCardHelpButton.dataset.title}
      text={
        <span style={{ whiteSpace: "pre-line" }}>
          {domNodeLinkCardHelpButton.dataset.helpText}
        </span>
      }
    />,
  );
}

mountHelpButtons();
