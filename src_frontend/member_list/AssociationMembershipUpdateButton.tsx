import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import { ToastData } from "../types/ToastData.ts";
import AssociationMembershipUpdateModal from "./AssociationMembershipUpdateModal.tsx";

interface AssociationMembershipUpdateButtonProps {
  memberId: string | undefined;
  onChanged: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const AssociationMembershipUpdateButton: React.FC<
  AssociationMembershipUpdateButtonProps
> = ({ memberId, onChanged, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"contract_edit"}
        variant={"outline-primary"}
        onClick={() => setShowModal(true)}
        disabled={!memberId}
        tooltip={"Vereinsmitgliedschaft anpassen"}
        tootlipPosition={"bottom"}
      />
      {memberId && (
        <AssociationMembershipUpdateModal
          memberId={memberId}
          show={showModal}
          onHide={() => setShowModal(false)}
          onChanged={onChanged}
          setToastDatas={setToastDatas}
        />
      )}
    </>
  );
};

export default AssociationMembershipUpdateButton;
