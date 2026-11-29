import { type Dispatch, type SetStateAction, useState } from "react";
import { Alert, Form, Modal } from "react-bootstrap";
import {
  type AssociationDepositDetails,
  AssociationsApi,
  ResponseError,
} from "../../api-client";
import TapirButton from "../../components/TapirButton";
import { useApi } from "../../hooks/useApi";
import { ToastData } from "../../types/ToastData";
import { formatCurrency } from "../../utils/formatCurrency";
import { handleRequestError } from "../../utils/handleRequestError";
import { isValidDepositAmount } from "../../utils/isValidDepositAmount";

interface Props {
  memberId: string;
  details: AssociationDepositDetails;
  onHide: () => void;
  onReload: () => void;
  onSaved: (details: AssociationDepositDetails) => void;
  setToastDatas: Dispatch<SetStateAction<ToastData[]>>;
}

export default function AssociationDepositIncreaseModal({
  memberId,
  details,
  onHide,
  onReload,
  onSaved,
  setToastDatas,
}: Readonly<Props>) {
  const api = useApi(AssociationsApi);
  const [total, setTotal] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const firstAgreement = details.amount === 0 && details.agreementRequested;
  const newTotal = Number(total);
  const difference = newTotal - details.amount;
  const valid =
    difference > 0 &&
    isValidDepositAmount(
      newTotal,
      firstAgreement ? 0.01 : details.minimum,
      firstAgreement ? 0.01 : details.increment,
    );

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !valid || !confirmed) return;
    setErrorMessage("");
    setBusy(true);
    api
      .associationsApiMemberAssociationDepositCreate({
        memberId,
        increaseAssociationDepositRequestRequest: {
          totalAmount: total,
          confirmation: confirmed,
        },
      })
      .then(onSaved)
      .catch(async (error: unknown) => {
        if (
          !(error instanceof ResponseError) ||
          error.response.status !== 400
        ) {
          throw error;
        }
        const messages: string[] | Record<string, string[]> =
          await error.response.clone().json();
        setErrorMessage(Object.values(messages).flat().join(" "));
        setConfirmed(false);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Die Einlage konnte nicht gespeichert werden.",
          setToastDatas,
        ),
      )
      .finally(() => setBusy(false));
  }

  return (
    <Modal show onHide={busy ? undefined : onHide} centered>
      <Modal.Header closeButton={!busy}>
        <Modal.Title>
          {details.name} {firstAgreement ? "vereinbaren" : "erhöhen"}
        </Modal.Title>
      </Modal.Header>
      <Form onSubmit={submit}>
        <Modal.Body>
          {errorMessage && (
            <Alert variant="danger">
              <p>{errorMessage}</p>
              <TapirButton
                variant="outline-secondary"
                text="Angaben aktualisieren"
                onClick={onReload}
                disabled={busy}
              />
            </Alert>
          )}
          {firstAgreement && (
            <p>
              Trage den mit dem Mitglied vereinbarten Betrag ein. Er wird nach
              deiner Bestätigung einmalig per SEPA-Lastschrift eingezogen.
            </p>
          )}
          {!firstAgreement && (
            <p>
              Die Einlage beträgt aktuell {formatCurrency(details.amount)}. Gib
              den gewünschten neuen Gesamtbetrag an. Die Differenz wird einmalig
              per SEPA-Lastschrift eingezogen.
            </p>
          )}
          <Form.Group controlId="association-deposit-total" className="mb-3">
            <Form.Label>
              {firstAgreement
                ? "Vereinbarter Betrag (€)"
                : "Neuer Gesamtbetrag (€)"}
            </Form.Label>
            <Form.Control
              type="number"
              inputMode="decimal"
              value={total}
              min={firstAgreement ? 0.01 : details.minimum}
              step={firstAgreement ? 0.01 : details.increment}
              isInvalid={total !== "" && !valid}
              disabled={busy}
              onChange={(event) => {
                setTotal(event.target.value);
                setConfirmed(false);
                setErrorMessage("");
              }}
            />
            <Form.Text>
              {firstAgreement
                ? "Bitte den vereinbarten Betrag eingeben."
                : `Gesamtbetrag ab ${formatCurrency(details.minimum)}, in Schritten von ${formatCurrency(details.increment)}.`}
            </Form.Text>
            <Form.Control.Feedback type="invalid">
              {firstAgreement
                ? "Bitte einen positiven Betrag mit höchstens zwei Nachkommastellen eingeben."
                : "Bitte einen höheren Gesamtbetrag in den angegebenen Schritten wählen."}
            </Form.Control.Feedback>
          </Form.Group>
          {valid && (
            <Form.Check
              id="association-deposit-confirmation"
              label={`Einmalige Lastschrift über ${formatCurrency(difference)} bestätigen`}
              checked={confirmed}
              disabled={busy}
              onChange={(event) => setConfirmed(event.target.checked)}
            />
          )}
        </Modal.Body>
        <Modal.Footer>
          <TapirButton
            variant="outline-secondary"
            text="Abbrechen"
            onClick={onHide}
            disabled={busy}
          />
          <TapirButton
            variant="primary"
            type="submit"
            text={firstAgreement ? "Einlage vereinbaren" : "Einlage erhöhen"}
            disabled={busy || !valid || !confirmed}
            loading={busy}
          />
        </Modal.Footer>
      </Form>
    </Modal>
  );
}
