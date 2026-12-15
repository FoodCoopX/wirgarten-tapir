import React, { useState } from "react";
import TapirButton from "../components/TapirButton.tsx";
import { ToastData } from "../types/ToastData.ts";
import AssociationMembershipCancelModal from "./AssociationMembershipCancelModal.tsx";

interface AssociationMembershipCancelButtonProps {
  memberId: string | undefined;
  onChanged: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const AssociationMembershipCancelButton: React.FC<
  AssociationMembershipCancelButtonProps
> = ({ memberId, onChanged, setToastDatas }) => {
  const [showModal, setShowModal] = useState(false);

  return (
    <>
      <TapirButton
        icon={"contract_delete"}
        variant={"outline-primary"}
        onClick={() => setShowModal(true)}
        disabled={!memberId}
        tooltip={"Vereinsmitgliedschaft kündigen"}
        tootlipPosition={"bottom"}
      />
      {memberId && (
        <AssociationMembershipCancelModal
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

export default AssociationMembershipCancelButton;
