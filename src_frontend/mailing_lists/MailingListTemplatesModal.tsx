import React from "react";
import { Modal } from "react-bootstrap";
import { ToastData } from "../types/ToastData.ts";
import MailingListTemplateEditor from "./MailingListTemplateEditor.tsx";

interface MailingListTemplatesModalProps {
  show: boolean;
  onHide: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  // Without a list name, the modal edits the texts for all lists.
  listName?: string;
}

const MailingListTemplatesModal: React.FC<MailingListTemplatesModalProps> = ({
  show,
  onHide,
  setToastDatas,
  listName,
}) => {
  return (
    <Modal show={show} onHide={onHide} centered={true} size={"lg"}>
      <Modal.Header closeButton={true}>
        <Modal.Title className={"mb-0"}>
          {listName === undefined
            ? "Vorlagen für alle Listen"
            : `Vorlagen für ${listName}`}
        </Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <p>
          {listName === undefined
            ? "Diese Texte verschickt die Mailing-Liste an Empfänger:innen. Sie gelten für alle Listen, außer eine Liste hat einen eigenen Text."
            : "Texte, die nur für diese Liste gelten. Wird kein eigener Text gespeichert, gilt der Text für alle Listen."}
        </p>
        <MailingListTemplateEditor
          listName={listName}
          setToastDatas={setToastDatas}
        />
      </Modal.Body>
    </Modal>
  );
};

export default MailingListTemplatesModal;
