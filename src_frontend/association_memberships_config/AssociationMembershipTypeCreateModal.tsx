import React, { useEffect, useRef, useState } from "react";
import { Form, Modal } from "react-bootstrap";
import { AssociationsApi } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

interface AssociationMembershipTypeCreateModalProps {
  csrfToken: string;
  show: boolean;
  onHide: () => void;
  onCreated: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  otherSupportingMembershipTypeName?: string;
}

const AssociationMembershipTypeCreateModal: React.FC<
  AssociationMembershipTypeCreateModalProps
> = ({
  csrfToken,
  onCreated,
  onHide,
  show,
  setToastDatas,
  otherSupportingMembershipTypeName,
}) => {
  const api = useApi(AssociationsApi, csrfToken);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [order, setOrder] = useState(1);
  const [hiddenInBestellWizard, setHiddenInBestellWizard] = useState(false);
  const [isSupportingMembership, setIsSupportingMembership] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    setName("");
    setDescription("");
    setOrder(1);
    setIsSupportingMembership(false);
  }, [show]);

  function onSave() {
    if (!formRef.current) {
      return;
    }

    if (!formRef.current.reportValidity()) {
      return;
    }

    setSaving(true);

    api
      .associationsAssociationMembershipTypesCreate({
        associationMembershipTypeRequest: {
          name: name,
          orderInBestellWizard: order,
          descriptionInBestellWizard: description,
          hiddenInBestellWizard: hiddenInBestellWizard,
          isSupportingMembership: isSupportingMembership,
        },
      })
      .then(onCreated)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Speichern ein neues Mitgliedschafttyp",
          setToastDatas,
        ),
      )
      .finally(() => setSaving(false));
  }

  return (
    <Modal show={show} onHide={onHide} centered={true}>
      <Modal.Header closeButton={true}>
        <Modal.Title>Mitgliedschafttyp erzeugen</Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <Form ref={formRef}>
          <Form.Group>
            <Form.Label>Name</Form.Label>
            <Form.Control
              placeholder={"Name"}
              value={name}
              onChange={(event) => setName(event.target.value)}
              required={true}
            />
            <Form.Text>
              Wird im BestellWizard zusammen mit dem Preis angezeigt, z.B.
              „Einzelperson 2,50 €/Monat“.
            </Form.Text>
          </Form.Group>
          <Form.Group className={"mt-2"}>
            <Form.Label>
              Reihenfolge im BestellWizard (kleiner ist früher)
            </Form.Label>
            <Form.Control
              placeholder={"Reihenfolge"}
              value={order}
              onChange={(event) =>
                setOrder(Number.parseInt(event.target.value))
              }
              type={"number"}
              step={1}
              min={1}
              required={true}
            />
          </Form.Group>
          <Form.Group className={"mt-2"}>
            <Form.Label>Beschreibung im BestellWizard</Form.Label>
            <Form.Control
              placeholder={"Beschreibung"}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              as={"textarea"}
              required={true}
            />
            <Form.Text>
              Pflichtfeld. Wird im BestellWizard angezeigt, wenn der
              Mitgliedschafttyp aufgeklappt wird. HTML ist erlaubt.
            </Form.Text>
          </Form.Group>
          <Form.Group className={"mt-2"}>
            <Form.Check
              checked={hiddenInBestellWizard}
              onChange={(e) => setHiddenInBestellWizard(e.target.checked)}
              id={"hidden_in_bw"}
              label={"Wird in BestellWizard versteckt"}
            />
            <Form.Text>
              Mitgliedschafttypen können im BestellWizard versteckt werden, so
              das normale Mitglieder die nicht mehr bestellen können. Diese
              Mitgliedschafttypen können nur von Betrieb-Admins durch die
              Mitgliederliste verteilt werden .
            </Form.Text>
          </Form.Group>
          <Form.Group className={"mt-2"}>
            <Form.Check
              checked={isSupportingMembership}
              onChange={(e) => setIsSupportingMembership(e.target.checked)}
              id={"is_supporting_membership"}
              label={"Ist Fördermitgliedschaft"}
              disabled={
                !isSupportingMembership &&
                otherSupportingMembershipTypeName !== undefined
              }
            />
            <Form.Text>
              Dieser Typ wird im Bestell-Wizard auf Seite 3 als
              Fördermitgliedschaft angezeigt und beim Vereinsbeitritt
              vorausgewählt. Der Typ muss im Bestell-Wizard sichtbar sein (nicht
              versteckt). Es kann nur ein Mitgliedschaftstyp als
              Fördermitgliedschaft markiert werden. Ohne markierten Typ greift
              der Text unter „Seite 3: Produktauswahl - Name für
              Fördermitgliedschaften“. Mindestens ein Mitgliedschaftstyp muss
              sichtbar und nicht als Fördermitgliedschaft markiert bleiben.
              {otherSupportingMembershipTypeName && (
                <>
                  {" "}
                  Aktuell ist „{otherSupportingMembershipTypeName}“ markiert.
                </>
              )}
            </Form.Text>
          </Form.Group>
          <Form.Text className={"d-block mt-2"}>
            Der Preis wird nach dem Erzeugen über das €-Symbol in der Liste
            festgelegt. Ohne Preis kostet die Mitgliedschaft 0,00 €.
          </Form.Text>
        </Form>
      </Modal.Body>
      <Modal.Footer>
        <TapirButton
          variant={"outline-secondary"}
          text={"Abbrechen"}
          icon={"cancel"}
          onClick={onHide}
        />
        <TapirButton
          variant={"primary"}
          text={"Erzeugen"}
          icon={"save"}
          loading={saving}
          onClick={onSave}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default AssociationMembershipTypeCreateModal;
