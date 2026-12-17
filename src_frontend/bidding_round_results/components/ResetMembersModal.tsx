import React from "react";
import { Alert, Form, Modal } from "react-bootstrap";

import TapirButton from "../../components/TapirButton.tsx";
import type { ResetTarget } from "../types.ts";

interface ResetMembersModalProps {
  show: boolean;
  onHide: () => void;
  target: ResetTarget | null;
  reason: string;
  onReasonChange: (value: string) => void;
  error: string | null;
  loading: boolean;
  onRun: () => void;
}

const ResetMembersModal: React.FC<ResetMembersModalProps> = ({
  show,
  onHide,
  target,
  reason,
  onReasonChange,
  error,
  loading,
  onRun,
}) => {
  return (
    <Modal show={show} onHide={onHide} centered={true} size="lg">
      <Modal.Header closeButton>
        <h5 className="mb-0">{"Mitglieder zurücksetzen"}</h5>
      </Modal.Header>
      <Modal.Body>
        <Alert variant="warning">
          <div className="fw-bold mb-1">{"Achtung, unwiderruflich"}</div>
          {target?.memberIds === null ? (
            <span className="mb-0">
              {
                "Alle von dieser Beitragsrunde verarbeiteten Mitglieder werden zurücksetzt. Die erzeugten Verträge für die nächste Saison werden gelöscht und müssen danach manuell neu erstellt werden; Änderungen an Solidaritätsbeiträgen werden auf den Stand vor der Runde zurückgesetzt."
              }
            </span>
          ) : (
            <span className="mb-0">
              {
                "Das Mitglied wird zurückgesetzt. Der erzeugte Vertrag für die nächste Saison wird gelöscht und muss danach manuell neu erstellt werden; Änderungen am Solidaritätsbeitrag werden auf den Stand vor der Runde zurückgesetzt."
              }
            </span>
          )}
        </Alert>
        {target && target.memberNames.length > 0 && (
          <p className="mb-2">
            <strong>{target.memberNames.join(", ")}</strong>
          </p>
        )}
        {error && (
          <Alert variant="danger" className="py-2">
            {error}
          </Alert>
        )}
        <Form.Group className="mt-3">
          <Form.Label>{"Begründung (Pflicht)"}</Form.Label>
          <Form.Control
            as="textarea"
            rows={2}
            value={reason}
            onChange={(event) => onReasonChange(event.target.value)}
          />
        </Form.Group>
      </Modal.Body>
      <Modal.Footer>
        <TapirButton
          variant="outline-secondary"
          icon="close"
          text="Abbrechen"
          onClick={onHide}
          disabled={loading}
        />
        <TapirButton
          variant="danger"
          icon="restart_alt"
          text="Zurücksetzen"
          loading={loading}
          onClick={onRun}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default ResetMembersModal;
