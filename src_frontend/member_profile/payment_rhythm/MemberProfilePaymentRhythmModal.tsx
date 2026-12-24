import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Form, Modal, Spinner } from "react-bootstrap";
import { MemberPaymentRhythm, PaymentsApi } from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { formatDateNumeric } from "../../utils/formatDateNumeric.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";

interface MemberProfilePaymentRhythmModalProps {
  memberId: string;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  show: boolean;
  onHide: () => void;
  allowedRhythms: {
    [key: string]: string;
  };
}

const MemberProfilePaymentRhythmModal: React.FC<
  MemberProfilePaymentRhythmModalProps
> = ({ memberId, setToastDatas, show, onHide, allowedRhythms }) => {
  const api = useApi(PaymentsApi);
  const [dateOfNextChange, setDateOfNextChange] = useState<string>();
  const [loading, setLoading] = useState(true);
  const [currentRhythm, setCurrentRhythm] = useState("monthly");
  const [newRhythm, setNewRhythm] = useState("monthly");
  const [saving, setSaving] = useState(false);
  const [history, setHistory] = useState<MemberPaymentRhythm[]>([]);

  useEffect(() => {
    if (!show) return;

    setLoading(true);

    api
      .paymentsApiMemberPaymentRhythmDataRetrieve({ memberId: memberId })
      .then((response) => {
        setDateOfNextChange(response.dateOfNextRhythmChange);
        setCurrentRhythm(response.currentRhythm);
        setHistory(response.rhythmHistory);

        let found = false;
        for (const rhythm of Object.keys(response.allowedRhythms)) {
          if (rhythm === response.currentRhythm) {
            setNewRhythm(rhythm);
            found = true;
            break;
          }
        }
        if (!found) {
          setNewRhythm(Object.keys(response.allowedRhythms)[0]);
        }
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Zahlungsintervall-Daten",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }, [show]);

  function getDisplayName(rhythm: string) {
    if (Object.keys(allowedRhythms).includes(rhythm)) {
      return allowedRhythms[rhythm];
    }
    return rhythm;
  }

  function onSave() {
    if (newRhythm === currentRhythm) {
      return;
    }

    setSaving(true);

    api
      .paymentsApiSetMemberPaymentRhythmCreate({
        paymentRhythmSerializerRequest: {
          memberId: memberId,
          rhythm: newRhythm,
        },
      })
      .then(() => {
        onHide();
        globalThis.location.reload();
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Speichern des Zahlungsintervalls",
          setToastDatas,
        ),
      )
      .finally(() => setSaving(false));
  }

  return (
    <Modal show={show} onHide={onHide} centered>
      <Modal.Header closeButton>
        <div
          className={
            "d-flex flex-row gap-2 align-items-center justify-content-between"
          }
          style={{ width: "100%" }}
        >
          <h5 className={"mb-0"}>Zahlungsintervall bearbeiten</h5>
          <TapirHelpButton
            text={
              <>
                <p>
                  Hier kannst nur du als Admin das Zahlungsintervall ändern. Das
                  Mitglied wählt es selbst, z. B. bei der ersten Bestellung. Das
                  Datum, zu dem die Änderung gilt, wird dir angezeigt.
                </p>
                <ul>
                  <li>
                    Wenn das Mitglied noch keine regelmäßige Zahlung hat (kein
                    Vertrag, kein Solibeitrag), dann wird das Intervall ab
                    sofort gesetzt. Neue Mitglieder oder Fördermitglieder, die
                    einen Vertrag abschließen, nutzen dann sofort das neue
                    Intervall.
                  </li>
                  <li>
                    Wenn das Mitglied schon regelmäßige Zahlungen hat, dann
                    passiert der Wechsel am Ende des aktuellen Intervalls (z. B.
                    nach Ablauf des Halbjahres, welches schon bezahlt wurde).
                  </li>
                </ul>
              </>
            }
          />
        </div>
      </Modal.Header>
      <Modal.Body>
        {loading ? (
          <Spinner />
        ) : (
          <div className={"d-flex flex-column gap-2"}>
            <div>
              Das aktuelle Intervall ist: {getDisplayName(currentRhythm)}
            </div>
            <div>
              <Form.Group>
                <Form.Label>Intervall ändern</Form.Label>
                <Form.Select
                  value={newRhythm}
                  onChange={(event) => setNewRhythm(event.target.value)}
                >
                  {Object.entries(allowedRhythms).map(([rhythm, name]) => (
                    <option key={rhythm} value={rhythm}>
                      {name}
                    </option>
                  ))}
                </Form.Select>
                <Form.Text>
                  Das neue Intervall wird gültig ab dem{" "}
                  {formatDateNumeric(dateOfNextChange)}.
                </Form.Text>
              </Form.Group>
            </div>
            <div>
              Historie der Zahlungsintervalle für dieses Mitglied:
              {history.length > 0 ? (
                <ul>
                  {history.map((memberRhythm) => (
                    <li key={memberRhythm.id}>
                      {getDisplayName(memberRhythm.rhythm)} ab dem{" "}
                      {formatDateNumeric(memberRhythm.validFrom)}
                    </li>
                  ))}
                </ul>
              ) : (
                <ul>
                  <li>
                    Keine Historie bekannt, dieses Mitglied nutzt das
                    Standard-Intervall aus der Konfiguration.
                  </li>
                </ul>
              )}
            </div>
          </div>
        )}
      </Modal.Body>
      <Modal.Footer>
        <TapirButton
          variant={"primary"}
          icon={"save"}
          text={"Zahlungsintervall speichern"}
          loading={saving}
          onClick={onSave}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default MemberProfilePaymentRhythmModal;
