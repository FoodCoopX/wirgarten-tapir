import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Spinner } from "react-bootstrap";
import {
  PublicProductType,
  PublicSubscription,
  SubscriptionsApi,
} from "../../api-client";
import { sortProductTypes } from "../../bestell_wizard/utils/sortProductTypes.ts";
import TapirToastContainer from "../../components/TapirToastContainer.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import SubscriptionCard from "./SubscriptionCard.tsx";

interface SubscriptionCardsProps {
  memberId: string;
  showContractEdit: boolean;
  contactEmail: string;
  adminVersion: boolean;
}

const SubscriptionCards: React.FC<SubscriptionCardsProps> = ({
  memberId,
  showContractEdit,
  contactEmail,
  adminVersion,
}) => {
  const api = useApi(SubscriptionsApi);
  const [subscriptions, setSubscriptions] = useState<PublicSubscription[]>([]);
  const [productTypes, setProductTypes] = useState<PublicProductType[]>([]);
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [bestellWizardUrlTemplate, setBestellWizardUrlTemplate] = useState("");
  const [membersCanReduceSize, setMembersCanReduceSize] = useState(false);
  const [
    isSupportingMemberAtNextContractStart,
    setIsSupportingMemberAtNextContractStart,
  ] = useState(false);
  const [nextContractStartDate, setNextContractStartDate] = useState<string>();
  const [
    nextNonSupportingMembershipStartDate,
    setNextNonSupportingMembershipStartDate,
  ] = useState<string>();
  useEffect(() => {
    loadSubscriptions();
  }, []);

  function loadSubscriptions() {
    setLoading(true);
    api
      .subscriptionsApiMemberSubscriptionDataRetrieve({ memberId: memberId })
      .then((response) => {
        setProductTypes(sortProductTypes(response.productTypes));
        setSubscriptions(response.subscriptions);
        setBestellWizardUrlTemplate(response.bestellWizardUrlTemplate);
        setMembersCanReduceSize(response.membersCanReduceSize);
        setIsSupportingMemberAtNextContractStart(
          response.isSupportingMemberAtNextContractStart,
        );
        setNextContractStartDate(response.nextContractStartDate ?? undefined);
        setNextNonSupportingMembershipStartDate(
          response.nextNonSupportingMembershipStartDate ?? undefined,
        );
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Verträge",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  return (
    <>
      {loading ? (
        <Spinner />
      ) : (
        productTypes.map((productType) => (
          <SubscriptionCard
            key={productType.id}
            subscriptions={subscriptions.filter(
              (subscription) => subscription.productType.id === productType.id,
            )}
            productType={productType}
            bestellWizardUrl={bestellWizardUrlTemplate.replace(
              "product_type_id",
              productType.id!,
            )}
            membersCanReduceSize={membersCanReduceSize}
            showContractEdit={showContractEdit}
            contactEmail={contactEmail}
            adminVersion={adminVersion}
            isSupportingMemberAtNextContractStart={
              isSupportingMemberAtNextContractStart
            }
            nextContractStartDate={nextContractStartDate}
            nextNonSupportingMembershipStartDate={
              nextNonSupportingMembershipStartDate
            }
          />
        ))
      )}
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default SubscriptionCards;
