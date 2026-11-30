import { createRoot } from "react-dom/client";
import { getCsrfToken } from "../utils/getCsrfToken.ts";
import AssociationMembershipCancelButton from "./AssociationMembershipCancelButton.tsx";
import AssociationMembershipUpdateButton from "./AssociationMembershipUpdateButton.tsx";
import DeliveriesButton from "./DeliveriesButton.tsx";
import MemberDeleteButton from "./MemberDeleteButton.tsx";
import MemberSearchHelpButton from "./MemberSearchHelpButton.tsx";
import PaymentsButton from "./PaymentsButton.tsx";
import SendVerificationEmailsButton from "./SendVerificationEmailsButton.tsx";
import SubscriptionCancellationButton from "./SubscriptionCancellationButton.tsx";

const domNodeSubscriptionCancellationButton = document.getElementById(
  "subscription_cancellation_button",
);
if (domNodeSubscriptionCancellationButton) {
  const root = createRoot(domNodeSubscriptionCancellationButton);
  root.render(<SubscriptionCancellationButton csrfToken={getCsrfToken()} />);
} else {
  console.error("Cancellation button not found");
}

const domNodeMemberDeleteButton = document.getElementById(
  "member_delete_button",
);
if (domNodeMemberDeleteButton) {
  const root = createRoot(domNodeMemberDeleteButton);
  root.render(<MemberDeleteButton csrfToken={getCsrfToken()} />);
} else {
  console.error("Member delete button not found");
}

const domNodePaymentButton = document.getElementById("payments_button");
if (domNodePaymentButton) {
  const deliveryChargeEnabled =
    domNodePaymentButton.dataset.deliveryChargeEnabled === "True";
  const root = createRoot(domNodePaymentButton);
  root.render(
    <PaymentsButton
      csrfToken={getCsrfToken()}
      deliveryChargeEnabled={deliveryChargeEnabled}
    />,
  );
} else {
  console.error("Member payments button not found");
}

const domNodeDeliveriesButton = document.getElementById("deliveries_button");
if (domNodeDeliveriesButton) {
  const root = createRoot(domNodeDeliveriesButton);
  root.render(<DeliveriesButton csrfToken={getCsrfToken()} />);
} else {
  console.error("Member deliveries button not found");
}

const domNodeUpdateAssociationMembership = document.getElementById(
  "association_membership_update_button",
);
if (domNodeUpdateAssociationMembership) {
  const root = createRoot(domNodeUpdateAssociationMembership);
  root.render(
    <AssociationMembershipUpdateButton
      csrfToken={getCsrfToken()}
      nextContractStartDate={
        domNodeUpdateAssociationMembership.dataset.nextContractStartDate
      }
    />,
  );
}

const domNodeCancelAssociationMembership = document.getElementById(
  "association_membership_cancel_button",
);
if (domNodeCancelAssociationMembership) {
  const root = createRoot(domNodeCancelAssociationMembership);
  root.render(<AssociationMembershipCancelButton csrfToken={getCsrfToken()} />);
}

const domNodeMemberSearchHelpButton = document.getElementById(
  "filter_search_help_button",
);
if (domNodeMemberSearchHelpButton) {
  const root = createRoot(domNodeMemberSearchHelpButton);
  root.render(<MemberSearchHelpButton />);
}

const domNodeSendVerificationEmailsButton = document.getElementById(
  "send_verification_emails_button",
);
if (domNodeSendVerificationEmailsButton) {
  const root = createRoot(domNodeSendVerificationEmailsButton);
  root.render(<SendVerificationEmailsButton csrfToken={getCsrfToken()} />);
}
