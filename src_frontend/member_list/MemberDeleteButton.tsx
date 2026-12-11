import React, { useState } from "react";
import { CoopApi, Member } from "../api-client";
import ConfirmDeleteModal from "../components/ConfirmDeleteModal.tsx";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

interface MemberDeleteButtonProps {
  memberId: string | undefined;
  onDeleted: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const MemberDeleteButton: React.FC<MemberDeleteButtonProps> = ({
  memberId,
  onDeleted,
  setToastDatas,
}) => {
  const coopApi = useApi(CoopApi);
  const [showModal, setShowModal] = useState(false);
  const [loading, setLoading] = useState(false);
  const [member, setMember] = useState<Member>();

  function openModal() {
    if (!memberId) return;

    setShowModal(true);
    setMember(undefined);
    setLoading(true);
    coopApi
      .coopMembersRetrieve({ id: memberId })
      .then(setMember)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Mitgliedsdaten",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  function buildMemberName() {
    if (member === undefined) return "Keine Member-Daten";
    let name = member.firstName + " " + member.lastName;
    if (member.memberNo) {
      name += " #" + member.memberNo;
    }
    return name;
  }

  function onConfirm() {
    setLoading(true);

    coopApi
      .coopApiDeleteMemberDestroy({ memberId: memberId })
      .then(() => {
        setShowModal(false);
        onDeleted();
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Löschen des Mitglieds",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  return (
    <>
      <TapirButton
        icon={"person_remove"}
        variant={"outline-danger"}
        onClick={openModal}
        disabled={!memberId}
        tooltip={"Mitglied löschen"}
        tootlipPosition={"bottom"}
      />
      {memberId && (
        <ConfirmDeleteModal
          open={showModal}
          message={
            loading
              ? "Laden..."
              : "Willst du wirklich dieses Mitglied (" +
                buildMemberName() +
                ") löschen? Die verbundene Verträge, Zahlungen und Historie werden damit auch gelöscht. Das sollst du nur machen um Fehler zu korrigieren."
          }
          onConfirm={onConfirm}
          onCancel={() => setShowModal(false)}
          loading={loading}
        />
      )}
    </>
  );
};

export default MemberDeleteButton;
