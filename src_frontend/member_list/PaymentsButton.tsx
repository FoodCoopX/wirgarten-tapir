import React, { useEffect, useState } from "react";
import { PaymentsApi, PaymentsHelpTextSettings } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import FuturePaymentsModal from "../member_profile/future_payments/FuturePaymentsModal.tsx";
import { groupTransactionsByDueDate } from "../member_profile/future_payments/groupTransactionsByDueDate.ts";
import { getParameterFromUrl } from "../product_config/get_parameter_from_url.ts";
import { ToastData } from "../types/ToastData.ts";
import { TransactionsByDueDate } from "../types/TransactionsByDueDate.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

interface PaymentsButtonProps {
  deliveryChargeEnabled: boolean;
}

const PaymentsButton: React.FC<PaymentsButtonProps> = ({
  deliveryChargeEnabled,
}) => {
  const paymentsApi = useApi(PaymentsApi);
  const [showModal, setShowModal] = useState(false);
  const [memberId, setMemberId] = useState();
  const [loading, setLoading] = useState(false);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [trialPeriodEnabled, setTrialPeriodEnabled] = useState(false);
  const [helpTextSettings, setHelpTextSettings] =
    useState<PaymentsHelpTextSettings>();
  const [transactionsByDueDate, setTransactionsByDueDate] =
    useState<TransactionsByDueDate>({});

  useEffect(() => {
    if (memberId === undefined) return;

    setLoading(true);

    loadData();
  }, [memberId]);

  function loadData() {
    setLoading(true);

    paymentsApi
      .paymentsApiMemberFuturePaymentsRetrieve({ memberId: memberId })
      .then((response) => {
        setTrialPeriodEnabled(response.trialPeriodEnabled);
        setHelpTextSettings(response.helpTextSettings);

        const extendedPayments = response.payments.toSorted((a, b) =>
          a.payment.dueDate.localeCompare(b.payment.dueDate),
        );
        setTransactionsByDueDate(
          groupTransactionsByDueDate(extendedPayments, response.credits),
        );
      })
      .catch((error) => {
        handleRequestError(
          error,
          "Fehler beim Laden der Zahlungen",
          setToastDatas,
        );
      })
      .finally(() => setLoading(false));
  }

  return (
    <>
      <TapirButton
        icon={"payments"}
        variant={"outline-info"}
        onClick={() => {
          const memberId = getParameterFromUrl("member");
          if (!memberId) {
            alert("Du musst erst das Mitglied auswählen.");
            return;
          }
          setMemberId(memberId);
          setShowModal(true);
        }}
        tooltip={"Zahlungsreihe anzeigen"}
        tootlipPosition={"bottom"}
        loading={loading}
      />
      {memberId && (
        <FuturePaymentsModal
          show={showModal}
          onHide={() => setShowModal(false)}
          loading={loading}
          memberId={memberId}
          setToastDatas={setToastDatas}
          trialPeriodEnabled={trialPeriodEnabled}
          transactionsByDueDate={transactionsByDueDate}
          deliveryChargeEnabled={deliveryChargeEnabled}
          helpTextSettings={helpTextSettings}
        />
      )}
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default PaymentsButton;
