import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Badge, Form, Modal, Table } from "react-bootstrap";

import dayjs from "dayjs";
import RelativeTime from "dayjs/plugin/relativeTime";
import {
  MemberCredit,
  PaymentsApi,
  PaymentsHelpTextSettings,
} from "../../api-client";
import PlaceholderTableRows from "../../components/PlaceholderTableRows.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import "../../fixed_header.css";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { TransactionsByDueDate } from "../../types/TransactionsByDueDate.ts";
import { fromApiDate } from "../../utils/apiDate.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateText } from "../../utils/formatDateText.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import CalculationExplanation from "./CalculationExplanation.tsx";
import { groupTransactionsByDueDate } from "./groupTransactionsByDueDate.ts";
import PaymentComponent from "./PaymentComponent.tsx";
import PaymentsHelpText from "./PaymentsHelpText.tsx";

interface FuturePaymentsModalProps {
  transactionsByDueDate: TransactionsByDueDate;
  show: boolean;
  onHide: () => void;
  loading: boolean;
  memberId: string;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  trialPeriodEnabled: boolean;
  deliveryChargeEnabled: boolean;
  helpTextSettings: PaymentsHelpTextSettings | undefined;
  adminVersion: boolean;
}

const FuturePaymentsModal: React.FC<FuturePaymentsModalProps> = ({
  onHide,
  show,
  transactionsByDueDate,
  loading,
  memberId,
  setToastDatas,
  trialPeriodEnabled,
  deliveryChargeEnabled,
  helpTextSettings,
  adminVersion,
}) => {
  dayjs.extend(RelativeTime);
  const api = useApi(PaymentsApi);

  const [showPastPayments, setShowPastPayments] = useState(false);
  const [pastTransactionsByDueDate, setPastTransactionsByDueDate] =
    useState<TransactionsByDueDate>({});

  useEffect(() => {
    if (!show) {
      return;
    }

    api
      .paymentsApiMemberPastPaymentsRetrieve({ memberId: memberId })
      .then((response) => {
        setPastTransactionsByDueDate(
          groupTransactionsByDueDate(response.payments, response.credits),
        );
      })
      .catch((error) => {
        handleRequestError(
          error,
          "Fehler beim Laden der vergangenen Zahlungen",
          setToastDatas,
        );
      });
  }, [show]);

  function buildCredit(credit: MemberCredit) {
    return (
      <div key={credit.id}>
        <div className={"d-flex flex-column align-items-center"}>
          <strong>{formatCurrency(credit.amount)}</strong>
          <Badge bg={"success"}>Gutschrift</Badge>
          <CalculationExplanation text={credit.comment} />
        </div>
      </div>
    );
  }

  function buildTableContent() {
    if (loading) {
      return <PlaceholderTableRows nbColumns={2} nbRows={12} size={"lg"} />;
    }

    if (showPastPayments) {
      return buildTableContentPastPayments();
    }

    return buildTableContentFuturePayments();
  }

  function buildRow(
    dueDateAsString: string,
    objects: TransactionsByDueDate[string],
  ) {
    return (
      <tr key={dueDateAsString}>
        <td className={"text-wrap text-center"}>
          <div className={"d-flex flex-column"}>
            <strong>{formatDateText(dueDateAsString)}</strong>
            <span>{dayjs().to(fromApiDate(dueDateAsString))}</span>
          </div>
        </td>
        <td className={"text-wrap text-center"}>
          <div className={"d-flex flex-column"}>
            {objects.map((object) =>
              "payment" in object ? (
                <PaymentComponent
                  key={object.payment.id}
                  extendedPayment={object}
                  trialPeriodEnabled={trialPeriodEnabled}
                />
              ) : (
                buildCredit(object)
              ),
            )}
          </div>
        </td>
      </tr>
    );
  }

  function buildTableContentPastPayments() {
    return Object.entries(pastTransactionsByDueDate)
      .toSorted(([dueDateA], [dueDateB]) => dueDateB.localeCompare(dueDateA))
      .map(([dueDateAsString, objects]) => buildRow(dueDateAsString, objects));
  }

  function buildTableContentFuturePayments() {
    return Object.entries(transactionsByDueDate).map(
      ([dueDateAsString, objects]) => buildRow(dueDateAsString, objects),
    );
  }

  return (
    <Modal onHide={onHide} show={show} centered={true} size={"lg"}>
      <Modal.Header closeButton>
        <span className={"d-flex align-items-center gap-2"}>
          <Modal.Title>
            <h4 className={"mb-0"}>Zahlungen</h4>
          </Modal.Title>
          {helpTextSettings && (
            <TapirHelpButton
              text={
                <PaymentsHelpText
                  settings={helpTextSettings}
                  trialPeriodEnabled={trialPeriodEnabled}
                  deliveryChargeEnabled={deliveryChargeEnabled}
                  adminVersion={adminVersion}
                />
              }
              width={"700px"}
            />
          )}
        </span>
      </Modal.Header>
      <Modal.Body>
        <Form.Check
          id={"statute"}
          checked={showPastPayments}
          onChange={(event) => setShowPastPayments(event.target.checked)}
          label={"Vergangene Zahlungen anzeigen"}
        />
        <Form.Text>
          Es werden vorerst nur die vorgesehenen Zahlungen für die nächsten 12
          Monate angezeigt.
        </Form.Text>
        <Table striped hover responsive>
          <thead style={{ textAlign: "center" }}>
            <tr>
              <th>Datum</th>
              <th>Zahlungen</th>
            </tr>
          </thead>
          <tbody>{buildTableContent()}</tbody>
        </Table>
      </Modal.Body>
    </Modal>
  );
};

export default FuturePaymentsModal;
