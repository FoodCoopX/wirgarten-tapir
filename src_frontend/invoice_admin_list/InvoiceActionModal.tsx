import React, { useEffect, useState } from "react";
import { Alert, Form, Modal } from "react-bootstrap";
import TapirButton from "../components/TapirButton.tsx";
import { INVOICE_ACTION_MODAL_HELP } from "./helpTexts.ts";

export type InvoiceAction = "delete" | "cancel" | "reissue";

interface InvoiceActionModalProps {
  open: boolean;
  selectedCount: number;
  canDelete: boolean;
  canCancel: boolean;
  canReissue: boolean;
  errorMessage: string | undefined;
  loading: boolean;
  onClose: () => void;
  onAction: (action: InvoiceAction, createCreditNote: boolean) => void;
}

const InvoiceActionModal: React.FC<InvoiceActionModalProps> = ({
  open,
  selectedCount,
  canDelete,
  canCancel,
  canReissue,
  errorMessage,
  loading,
  onClose,
  onAction,
}) => {
  const [createCreditNote, setCreateCreditNote] = useState(true);

  useEffect(() => {
    if (open) setCreateCreditNote(true);
  }, [open]);

  return (
    <Modal show={open} onHide={onClose} centered={true}>
      <Modal.Header closeButton>
        <Modal.Title>
          <h5>Ausgewählte Rechnungen bearbeiten</h5>
        </Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <p>
          <strong>{selectedCount} Beleg(e) ausgewählt.</strong>
        </p>
        <p className={"mb-2"}>{INVOICE_ACTION_MODAL_HELP}</p>
        <Form.Check
          type={"checkbox"}
          id={"invoice_action_create_credit_note"}
          className={"mb-2"}
          checked={createCreditNote}
          onChange={(event) => setCreateCreditNote(event.target.checked)}
          label={"Storno-Gutschrift erzeugen"}
        />
        {errorMessage && <Alert variant={"danger"}>{errorMessage}</Alert>}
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
        <div className={"d-flex gap-2"}>
          <TapirButton
            variant={"danger"}
            icon={"delete"}
            text={"Löschen"}
            onClick={() => onAction("delete", createCreditNote)}
            disabled={!canDelete || loading}
          />
          <TapirButton
            variant={"warning"}
            icon={"cancel"}
            text={"Stornieren"}
            onClick={() => onAction("cancel", createCreditNote)}
            disabled={!canCancel || loading}
          />
          <TapirButton
            variant={"primary"}
            icon={"refresh"}
            text={"Stornieren und neu erzeugen"}
            onClick={() => onAction("reissue", createCreditNote)}
            disabled={!canReissue || loading}
          />
        </div>
      </Modal.Footer>
    </Modal>
  );
};

export default InvoiceActionModal;
