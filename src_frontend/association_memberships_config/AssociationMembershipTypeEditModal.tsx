import React, { useEffect, useRef, useState } from "react";
import { Form, Modal } from "react-bootstrap";
import {
  AssociationMembershipType,
  AssociationMembershipTypeTaxCategoryEnum,
  AssociationsApi,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import AssociationMembershipTypeSupportingMembershipField from "./AssociationMembershipTypeSupportingMembershipField.tsx";

interface AssociationMembershipTypeEditModalProps {
  show: boolean;
  onHide: () => void;
  onEdited: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  membershipType: AssociationMembershipType;
  otherSupportingMembershipTypeName?: string;
}

const AssociationMembershipTypeEditModal: React.FC<
  AssociationMembershipTypeEditModalProps
> = ({
  onEdited,
  onHide,
  show,
  setToastDatas,
  membershipType,
  otherSupportingMembershipTypeName,
}) => {
  const api = useApi(AssociationsApi);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [order, setOrder] = useState(1);
  const [hiddenInBestellWizard, setHiddenInBestellWizard] = useState(false);
  const [isSupportingMembership, setIsSupportingMembership] = useState(false);
  const [taxCategory, setTaxCategory] =
    useState<AssociationMembershipTypeTaxCategoryEnum>(
      AssociationMembershipTypeTaxCategoryEnum.O,
    );
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    setName(membershipType.name);
    setOrder(membershipType.orderInBestellWizard);
    setDescription(membershipType.descriptionInBestellWizard);
    setHiddenInBestellWizard(membershipType.hiddenInBestellWizard!);
    setIsSupportingMembership(membershipType.isSupportingMembership ?? false);
    setTaxCategory(
      membershipType.taxCategory ?? AssociationMembershipTypeTaxCategoryEnum.O,
    );
  }, [membershipType]);

  function onSave() {
    if (!formRef.current) {
      return;
    }

    if (!formRef.current.reportValidity()) {
      return;
    }

    setSaving(true);

    api
      .associationsAssociationMembershipTypesUpdate({
        id: membershipType.id!,
        associationMembershipTypeRequest: {
          name: name,
          descriptionInBestellWizard: description,
          orderInBestellWizard: order,
          hiddenInBestellWizard: hiddenInBestellWizard,
          isSupportingMembership: isSupportingMembership,
          taxCategory: taxCategory,
        },
      })
      .then(onEdited)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim editieren einen bestehenden Mitgliedschafttyp",
          setToastDatas,
        ),
      )
      .finally(() => setSaving(false));
  }

  return (
    <Modal show={show} onHide={onHide} centered={true}>
      <Modal.Header closeButton={true}>
        <Modal.Title>Mitgliedschafttyp anpassen</Modal.Title>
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
            <Form.Label>Steuerkategorie</Form.Label>
            <Form.Select
              value={taxCategory}
              onChange={(event) =>
                setTaxCategory(
                  event.target
                    .value as AssociationMembershipTypeTaxCategoryEnum,
                )
              }
            >
              <option value={"O"}>O – nicht steuerbar</option>
            </Form.Select>
            <Form.Text>
              O = echter Mitgliedsbeitrag ohne individuelle Gegenleistung (UStAE
              1.4; BFH 13.11.2025 – V R 4/23 prüfen). Weitere Kategorien können
              später ergänzt werden.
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
          <AssociationMembershipTypeSupportingMembershipField
            checked={isSupportingMembership}
            onChange={setIsSupportingMembership}
            otherSupportingMembershipTypeName={
              otherSupportingMembershipTypeName
            }
          />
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
          text={"Speichern"}
          icon={"save"}
          loading={saving}
          onClick={onSave}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default AssociationMembershipTypeEditModal;
