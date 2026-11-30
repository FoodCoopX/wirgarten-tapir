import React from "react";
import { Modal } from "react-bootstrap";
import { ToastData } from "../types/ToastData.ts";
import MailingListTemplateEditor from "./MailingListTemplateEditor.tsx";

interface MailingListTemplatesModalProps {
  show: boolean;
  onHide: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const MailingListTemplatesModal: React.FC<MailingListTemplatesModalProps> = ({
  show,
  onHide,
  setToastDatas,
}) => {
  return (
    <Modal show={show} onHide={onHide} centered={true} size={"lg"}>
      <Modal.Header closeButton={true}>
        <Modal.Title className={"mb-0"}>Vorlagen für alle Listen</Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <p>
          Diese Texte verschickt die Mailing-Liste an Empfänger:innen. Sie
          gelten für alle Listen, außer eine Liste hat einen eigenen Text.
        </p>
        <MailingListTemplateEditor setToastDatas={setToastDatas} />
      </Modal.Body>
    </Modal>
  );
};

export default MailingListTemplatesModal;
