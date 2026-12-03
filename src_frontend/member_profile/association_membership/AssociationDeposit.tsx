import { type Dispatch, type SetStateAction, useEffect, useState } from "react";
import {
  type AssociationDepositDetails,
  AssociationsApi,
} from "../../api-client";
import TapirButton from "../../components/TapirButton";
import { useApi } from "../../hooks/useApi";
import { ToastData } from "../../types/ToastData";
import { formatCurrency } from "../../utils/formatCurrency";
import { handleRequestError } from "../../utils/handleRequestError";
import AssociationDepositPaymentModal from "./AssociationDepositPaymentModal";

interface AssociationDepositProps {
  memberId: string;
  setToastDatas: Dispatch<SetStateAction<ToastData[]>>;
}

export function AssociationDeposit({
  memberId,
  setToastDatas,
}: Readonly<AssociationDepositProps>) {
  const api = useApi(AssociationsApi);
  const [details, setDetails] = useState<AssociationDepositDetails>();
  const [paymentAction, setPaymentAction] = useState<"change" | "collect">();
  const [message, setMessage] = useState("");
  useEffect(() => {
    setPaymentAction(undefined);
    setMessage("");
    loadDetails();
  }, [memberId]);

  function loadDetails() {
    setDetails(undefined);
    api
      .associationsApiMemberAssociationDepositRetrieve({ memberId })
      .then(setDetails)
      .catch((error) =>
        handleRequestError(
          error,
          "Die Vereinseinlage konnte nicht geladen werden.",
          setToastDatas,
        ),
      );
  }
  if (!details) return null;
  return (
    <section className="mt-3">
      <h3 className="h6">{details.name}</h3>
      <p>{formatCurrency(details.amount)}</p>
      {details.agreementRequested && <p>Individuelle Vereinbarung erbeten</p>}
      {details.canIncrease && (
        <TapirButton
          variant="outline-primary"
          text={
            details.amount === 0 ? "Einlage vereinbaren" : "Einlage erhöhen"
          }
          onClick={() => setPaymentAction("change")}
        />
      )}
      {details.collectableAmount > 0 && (
        <p>Ausstehender Einzug: {formatCurrency(details.collectableAmount)}</p>
      )}
      {details.canCollect && (
        <TapirButton
          variant="outline-primary"
          text="Offenen Betrag einziehen"
          onClick={() => setPaymentAction("collect")}
        />
      )}
      {paymentAction && (
        <AssociationDepositPaymentModal
          memberId={memberId}
          details={details}
          collecting={paymentAction === "collect"}
          setToastDatas={setToastDatas}
          onHide={() => setPaymentAction(undefined)}
          onReload={() => {
            setPaymentAction(undefined);
            loadDetails();
          }}
          onSaved={(updated) => {
            setDetails(updated);
            setPaymentAction(undefined);
            setMessage(
              "Die Lastschrift wurde für den nächsten Einzug vorgemerkt.",
            );
          }}
        />
      )}
      {message && <output className="d-block">{message}</output>}
    </section>
  );
}
