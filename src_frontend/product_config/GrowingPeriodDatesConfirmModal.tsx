import React from "react";
import ConfirmModal from "../components/ConfirmModal.tsx";

interface GrowingPeriodDatesConfirmModalProps {
  open: boolean;
  numberOfSubscriptions: number;
  numberOfSubscribedMembers: number;
  numberOfSolidarityContributions: number;
  onConfirm: () => void;
  onCancel: () => void;
  loading: boolean;
}

const GrowingPeriodDatesConfirmModal: React.FC<
  GrowingPeriodDatesConfirmModalProps
> = ({
  open,
  numberOfSubscriptions,
  numberOfSubscribedMembers,
  numberOfSolidarityContributions,
  onConfirm,
  onCancel,
  loading,
}) => {
  const counts: string[] = [];
  const contractTypes: string[] = [];

  if (numberOfSubscriptions > 0) {
    counts.push(
      `${numberOfSubscriptions} ${numberOfSubscriptions === 1 ? "Vertrag" : "Verträge"} von ` +
        `${numberOfSubscribedMembers} ${numberOfSubscribedMembers === 1 ? "Mitglied" : "Mitgliedern"}`,
    );
    contractTypes.push("Verträge");
  }
  if (numberOfSolidarityContributions > 0) {
    counts.push(
      `${numberOfSolidarityContributions} ${numberOfSolidarityContributions === 1 ? "Solidarbeitrag" : "Solidarbeiträge"}`,
    );
    contractTypes.push("Solidarbeiträge");
  }

  const contractTypesText = contractTypes.join(" und ");

  return (
    <ConfirmModal
      open={open}
      title={"Daten der Vertragsperiode ändern?"}
      message={
        <>
          <p>
            In dieser Vertragsperiode gibt es schon{" "}
            <strong>{counts.join(" und ")}</strong>.
          </p>
          <p>
            Beim Speichern ändern sich nur die Daten der Vertragsperiode.
            Bestehende {contractTypesText} behalten ihr bisheriges Anfangs- und
            Enddatum.
          </p>
          <p className={"mb-0"}>
            Sollen die bestehenden {contractTypesText} an die neuen Daten
            angepasst werden? Dann brich hier ab und wende dich vor dem
            Speichern an FoodCoopX über das Ticketportal.
          </p>
        </>
      }
      confirmButtonText={"Trotzdem speichern"}
      confirmButtonVariant={"primary"}
      confirmButtonIcon={"save"}
      onConfirm={onConfirm}
      onCancel={onCancel}
      loading={loading}
    />
  );
};

export default GrowingPeriodDatesConfirmModal;
