import React, { useState } from "react";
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
  confirmStep: boolean;
  onNext: () => void;
  onBack: () => void;
  onRun: () => void;
}

function getMemberCountLabel(target: ResetTarget): string {
  if (target.memberIds === null) {
    return "alle von dieser Beitragsrunde verarbeiteten";
  }
  if (target.memberNames.length === 1) {
    return "1";
  }
  return `${target.memberNames.length}`;
}

const ResetMembersModal: React.FC<ResetMembersModalProps> = ({
  show,
  onHide,
  target,
  reason,
  onReasonChange,
  error,
  loading,
  confirmStep,
  onNext,
  onBack,
  onRun,
}) => {
  const [acknowledged, setAcknowledged] = useState(false);

  React.useEffect(() => {
    if (show) {
      setAcknowledged(false);
    }
  }, [show]);

  if (!target) {
    return null;
  }

  const count = getMemberCountLabel(target);
  const memberLabel =
    target.memberIds === null || target.memberNames.length !== 1
      ? "Mitglieder"
      : "Mitglied";

  return (
    <Modal show={show} onHide={onHide} centered={true} size="lg">
      <Modal.Header closeButton>
        <h5 className="mb-0">{"Mitglieder zurücksetzen"}</h5>
      </Modal.Header>

      {!confirmStep ? (
        <>
          <Modal.Body>
            <Alert variant="warning">
              <div className="fw-bold mb-1">{"Achtung, unwiderruflich"}</div>
              {target.memberIds === null ? (
                <span className="mb-0">
                  {
                    "Alle von dieser Beitragsrunde verarbeiteten Mitglieder werden zurückgesetzt. Die erzeugten Verträge für die nächste Saison werden gelöscht und müssen danach manuell neu erstellt werden. Änderungen an Solidaritätsbeiträgen werden auf den Stand vor der Runde zurückgesetzt."
                  }
                </span>
              ) : (
                <span className="mb-0">
                  {
                    "Die ausgewählten Mitglieder werden zurückgesetzt. Die erzeugten Verträge für die nächste Saison werden gelöscht und müssen danach manuell neu erstellt werden. Änderungen an Solidaritätsbeiträgen werden auf den Stand vor der Runde zurückgesetzt."
                  }
                </span>
              )}
            </Alert>
            {target.memberNames.length > 0 && (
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
              variant="primary"
              icon="arrow_forward"
              text="Weiter"
              onClick={onNext}
              disabled={loading}
            />
          </Modal.Footer>
        </>
      ) : (
        <>
          <Modal.Body>
            <Alert variant="danger">
              <div className="fw-bold mb-1">
                {"Letzte Bestätigung – dieser Schritt ist endgültig"}
              </div>
              <p className="mb-0">
                <strong>{count}</strong> {memberLabel}{" "}
                {target.memberIds === null ? "werden" : "wird"} zurückgesetzt.
                Die folgenden Daten werden unwiderruflich gelöscht:
              </p>
              <ul className="mb-0 mt-2">
                <li>
                  {
                    "Verträge für die nächste Saison: Die erzeugten Abos werden gelöscht."
                  }
                </li>
                <li>
                  {
                    "Solidaritätsbeiträge: Änderungen werden auf den Stand vor der Runde zurückgesetzt."
                  }
                </li>
                <li>{"Nicht mehr benötigte SEPA-Mandate werden entfernt."}</li>
              </ul>
            </Alert>
            {target.memberNames.length > 0 && (
              <p className="mb-2">
                <strong>{target.memberNames.join(", ")}</strong>
              </p>
            )}
            {error && (
              <Alert variant="danger" className="py-2">
                {error}
              </Alert>
            )}
            <Form.Group>
              <Form.Check
                type="checkbox"
                id="reset-acknowledge"
                label={
                  "Ich verstehe, dass dieser Schritt unwiderruflich ist und die Verträge für die nächste Saison gelöscht werden."
                }
                checked={acknowledged}
                onChange={(event) => setAcknowledged(event.target.checked)}
              />
            </Form.Group>
          </Modal.Body>
          <Modal.Footer>
            <TapirButton
              variant="outline-secondary"
              icon="arrow_back"
              text="Zurück"
              onClick={onBack}
              disabled={loading}
            />
            <TapirButton
              variant="danger"
              icon="restart_alt"
              text="Zurücksetzen"
              loading={loading}
              onClick={onRun}
              disabled={!acknowledged}
            />
          </Modal.Footer>
        </>
      )}
    </Modal>
  );
};

export default ResetMembersModal;
