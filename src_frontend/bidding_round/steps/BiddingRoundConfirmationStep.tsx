import React from "react";

import TapirButton from "../../components/TapirButton.tsx";

interface BiddingRoundConfirmationStepProps {
  contentHtml: string;
  editLabel: string;
  onEdit: () => void;
}

const BiddingRoundConfirmationStep: React.FC<
  BiddingRoundConfirmationStepProps
> = ({ contentHtml, editLabel, onEdit }) => {
  return (
    <>
      <div
        className={"text-center"}
        dangerouslySetInnerHTML={{ __html: contentHtml }}
      />
      <div className={"d-flex justify-content-center"}>
        <TapirButton
          variant="outline-primary"
          icon="edit"
          text={editLabel || "Gebot ändern"}
          onClick={onEdit}
        />
      </div>
    </>
  );
};

export default BiddingRoundConfirmationStep;
