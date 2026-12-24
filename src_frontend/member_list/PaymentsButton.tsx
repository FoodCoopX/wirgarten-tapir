import React, { useState } from "react";
import { PaymentsApi, PaymentsHelpTextSettings } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import FuturePaymentsModal from "../member_profile/future_payments/FuturePaymentsModal.tsx";
import { groupTransactionsByDueDate } from "../member_profile/future_payments/groupTransactionsByDueDate.ts";
import { ToastData } from "../types/ToastData.ts";
import { TransactionsByDueDate } from "../types/TransactionsByDueDate.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

interface PaymentsButtonProps {
  memberId: string | undefined;
  deliveryChargeEnabled: boolean;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const PaymentsButton: React.FC<PaymentsButtonProps> = ({
  memberId,
  deliveryChargeEnabled,
  setToastDatas,
}) => {
  const paymentsApi = useApi(PaymentsApi);
  const [showModal, setShowModal] = useState(false);
  const [loading, setLoading] = useState(false);
  const [trialPeriodEnabled, setTrialPeriodEnabled] = useState(false);
  const [helpTextSettings, setHelpTextSettings] =
    useState<PaymentsHelpTextSettings>();
  const [transactionsByDueDate, setTransactionsByDueDate] =
    useState<TransactionsByDueDate>({});

  function openModal() {
    if (!memberId) return;

    setShowModal(true);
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
        variant={"outline-secondary"}
        onClick={openModal}
        disabled={!memberId}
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
          adminVersion={true}
        />
      )}
    </>
  );
};

export default PaymentsButton;
