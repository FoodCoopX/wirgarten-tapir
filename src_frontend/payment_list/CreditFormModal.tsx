import React, { useEffect, useState } from "react";
import { Form, Modal } from "react-bootstrap";
import { PaymentListConfig, PaymentListCredit } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";

export interface CreditFormValues {
  memberId: string;
  dueDate: string;
  amount: number;
  purpose: string;
  comment: string;
}

interface CreditFormModalProps {
  open: boolean;
  onClose: () => void;
  onSave: (values: CreditFormValues) => void;
  config: PaymentListConfig;
  existingCredit?: PaymentListCredit;
  loading: boolean;
}

const CreditFormModal: React.FC<CreditFormModalProps> = ({
  open,
  onClose,
  onSave,
  config,
  existingCredit,
  loading,
}) => {
  const [memberId, setMemberId] = useState("");
  const [dueDate, setDueDate] = useState(config.today);
  const [amount, setAmount] = useState("");
  const [purpose, setPurpose] = useState("");
  const [comment, setComment] = useState("");

  useEffect(() => {
    if (!open) return;

    setMemberId(config.members[0]?.id ?? "");
    setDueDate(existingCredit?.dueDate ?? config.today);
    setAmount(existingCredit ? String(existingCredit.amount) : "");
    setPurpose(existingCredit?.purpose ?? "");
    setComment(existingCredit?.comment ?? "");
  }, [open, existingCredit, config]);

  function submit() {
    onSave({
      memberId: memberId,
      dueDate: dueDate,
      amount: Number(amount),
      purpose: purpose,
      comment: comment,
    });
  }

  return (
    <Modal show={open} onHide={onClose} centered={true}>
      <Modal.Header closeButton>
        <Modal.Title>
          <h5>
            {existingCredit ? "Gutschrift bearbeiten" : "Gutschrift erstellen"}
          </h5>
        </Modal.Title>
      </Modal.Header>
      <Modal.Body>
        {!existingCredit && (
          <Form.Group className={"mb-3"} controlId={"credit_member"}>
            <Form.Label>Mitglied</Form.Label>
            <Form.Select
              value={memberId}
              onChange={(event) => setMemberId(event.target.value)}
            >
              {config.members.map((member) => (
                <option key={member.id} value={member.id}>
                  {member.label}
                </option>
              ))}
            </Form.Select>
          </Form.Group>
        )}
        <Form.Group className={"mb-3"} controlId={"credit_due_date"}>
          <Form.Label>Datum</Form.Label>
          <Form.Control
            type={"date"}
            value={dueDate}
            min={existingCredit ? undefined : config.today}
            onChange={(event) => setDueDate(event.target.value)}
          />
        </Form.Group>
        <Form.Group className={"mb-3"} controlId={"credit_amount"}>
          <Form.Label>Gutschrift</Form.Label>
          <Form.Control
            type={"number"}
            step={"0.01"}
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
          />
        </Form.Group>
        <Form.Group className={"mb-3"} controlId={"credit_purpose"}>
          <Form.Label>Verwendungszweck</Form.Label>
          <Form.Control
            type={"text"}
            value={purpose}
            onChange={(event) => setPurpose(event.target.value)}
          />
        </Form.Group>
        <Form.Group className={"mb-3"} controlId={"credit_comment"}>
          <Form.Label>Kommentar</Form.Label>
          <Form.Control
            as={"textarea"}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
        </Form.Group>
      </Modal.Body>
      <Modal.Footer
        style={{ display: "flex", justifyContent: "space-between" }}
      >
        <TapirButton
          variant={"outline-secondary"}
          icon={"close"}
          text={"Abbrechen"}
          onClick={onClose}
          disabled={loading}
        />
        <TapirButton
          variant={"primary"}
          icon={existingCredit ? "save" : "add"}
          text={existingCredit ? "Speichern" : "Erstellen"}
          onClick={submit}
          loading={loading}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default CreditFormModal;
