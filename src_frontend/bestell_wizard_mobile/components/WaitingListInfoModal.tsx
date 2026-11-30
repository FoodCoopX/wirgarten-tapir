import { Modal } from "react-bootstrap";
import TapirButton from "../../components/TapirButton.tsx";

interface WaitingListInfoModalProps {
  show: boolean;
  onHide: () => void;
  title: string;
  text: string;
}

export default function WaitingListInfoModal({
  show,
  onHide,
  title,
  text,
}: Readonly<WaitingListInfoModalProps>) {
  return (
    <Modal
      show={show}
      onHide={onHide}
      aria-label={title || "Hinweise zur Warteliste"}
      centered
      scrollable
    >
      <Modal.Header>{title}</Modal.Header>
      <Modal.Body>
        <div dangerouslySetInnerHTML={{ __html: text }} />
      </Modal.Body>
      <Modal.Footer>
        <TapirButton
          text="Schließen"
          variant="outline-secondary"
          onClick={onHide}
          icon="close"
        />
      </Modal.Footer>
    </Modal>
  );
}
