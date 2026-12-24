import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Card, Spinner } from "react-bootstrap";
import {
  ExtendedPayment,
  MemberCredit,
  PaymentsApi,
  PaymentsHelpTextSettings,
} from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirToastContainer from "../../components/TapirToastContainer.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { TransactionsByDueDate } from "../../types/TransactionsByDueDate.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateText } from "../../utils/formatDateText.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import FuturePaymentsModal from "./FuturePaymentsModal.tsx";
import { groupTransactionsByDueDate } from "./groupTransactionsByDueDate.ts";

interface FuturePaymentsCardProps {
  memberId: string;
  deliveryChargeEnabled: boolean;
  adminVersion: boolean;
}

const FuturePaymentsCard: React.FC<FuturePaymentsCardProps> = ({
  memberId,
  deliveryChargeEnabled,
  adminVersion,
}) => {
  const api = useApi(PaymentsApi);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [transactionsByDueDate, setTransactionsByDueDate] =
    useState<TransactionsByDueDate>({});
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [extendedPayments, setExtendedPayments] = useState<ExtendedPayment[]>(
    [],
  );
  const [trialPeriodEnabled, setTrialPeriodEnabled] = useState(false);
  const [helpTextSettings, setHelpTextSettings] =
    useState<PaymentsHelpTextSettings>();

  useEffect(() => {
    setLoading(true);

    api
      .paymentsApiMemberFuturePaymentsRetrieve({ memberId: memberId })
      .then((response) => {
        setTrialPeriodEnabled(response.trialPeriodEnabled);
        setHelpTextSettings(response.helpTextSettings);

        const extendedPayments = response.payments.toSorted((a, b) =>
          a.payment.dueDate.localeCompare(b.payment.dueDate),
        );
        setExtendedPayments(extendedPayments);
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
  }, []);

  function getEarliestDueDateAsString() {
    return (
      extendedPayments
        .map((payment) => payment.payment.dueDate)
        .toSorted()[0] ?? ""
    );
  }

  function getSumOfNextPayments() {
    const dueDate = getEarliestDueDateAsString();
    if (!(dueDate in transactionsByDueDate)) {
      return 0;
    }
    const nextPayments = transactionsByDueDate[getEarliestDueDateAsString()];
    return nextPayments.reduce(
      (sum, extendedPayment) => sum + getAmountIfPayment(extendedPayment),
      0,
    );
  }

  function getAmountIfPayment(object: ExtendedPayment | MemberCredit) {
    if ("payment" in object) {
      return object.payment.amount;
    }
    return 0;
  }

  function getMandateRefForNextPayments() {
    if (extendedPayments.length === 0) {
      return "Keine Mandatsreferenz";
    }
    return extendedPayments[0].payment.mandateRef;
  }

  return (
    <>
      <Card>
        <Card.Header>
          <span
            className={
              "d-flex flex-row justify-content-between align-items-center"
            }
          >
            <h5 className={"mb-0"}>Nächste Zahlung</h5>
            <TapirButton
              variant={"outline-secondary"}
              text={"Zahlungen"}
              icon={"payment_arrow_down"}
              onClick={() => setShowModal(true)}
            />
          </span>
        </Card.Header>
        <Card.Body style={{ textAlign: "center" }}>
          {loading ? (
            <Spinner />
          ) : (
            <>
              <div className={"contract-tile-number"}>
                <strong>{formatCurrency(getSumOfNextPayments())}</strong>
              </div>
              {extendedPayments.length > 0 && (
                <small>
                  am {formatDateText(getEarliestDueDateAsString())}
                  <br />
                  {getMandateRefForNextPayments()}
                </small>
              )}
            </>
          )}
        </Card.Body>
      </Card>
      <FuturePaymentsModal
        transactionsByDueDate={transactionsByDueDate}
        show={showModal}
        onHide={() => setShowModal(false)}
        loading={loading}
        memberId={memberId}
        setToastDatas={setToastDatas}
        trialPeriodEnabled={trialPeriodEnabled}
        deliveryChargeEnabled={deliveryChargeEnabled}
        helpTextSettings={helpTextSettings}
        adminVersion={adminVersion}
      />
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default FuturePaymentsCard;
