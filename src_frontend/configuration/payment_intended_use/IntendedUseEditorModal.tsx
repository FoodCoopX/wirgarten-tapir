import React, { useEffect, useRef, useState } from "react";
import {
  Alert,
  Container,
  Form,
  Modal,
  ModalTitle,
  Row,
  Spinner,
  Table,
} from "react-bootstrap";
import { Member, Payment, PaymentsApi } from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateNumeric } from "../../utils/formatDateNumeric.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import { IntendedUseType } from "../IntendedUseType.ts";

interface IntendedUseEditorModalProps {
  show: boolean;
  onHide: () => void;
  intendedUseType: IntendedUseType;
  title: string;
  outerPattern: string;
  setOuterPattern: (p: string) => void;
}

function buildPreview(preview: string) {
  return preview.split("\n").map((line, index) => (
    <span key={index}>
      {line}
      <br />
    </span>
  ));
}

const IntendedUseEditorModal: React.FC<IntendedUseEditorModalProps> = ({
  show,
  onHide,
  intendedUseType,
  title,
  outerPattern,
  setOuterPattern,
}) => {
  const paymentsApi = useApi(PaymentsApi);
  const [loading, setLoading] = useState(false);
  const [innerPreviews, setInnerPreviews] = useState<string[]>([]);
  const [outerPreviews, setOuterPreviews] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [warning, setWarning] = useState("");
  const [tokens, setTokens] = useState<string[]>([]);
  const [innerPattern, setInnerPattern] = useState("");
  const [payments, setPayments] = useState<Payment[]>([]);
  const [credits, setCredits] = useState<number[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const innerInputFieldRef = useRef<HTMLTextAreaElement>(null);
  const abortControllerRef = useRef<AbortController>(undefined);

  function onChange(event: React.ChangeEvent<HTMLInputElement>) {
    setInnerPattern(event.target.value);
  }

  useEffect(() => {
    if (!show) {
      return;
    }

    setInnerPattern(outerPattern);
  }, [show]);

  useEffect(() => {
    if (!show) {
      return;
    }
    fetchPreviews();
  }, [innerPattern, show]);

  function fetchPreviews() {
    abortControllerRef.current?.abort();

    const localController = new AbortController();
    abortControllerRef.current = localController;

    setLoading(true);

    const requestData = {
      patternOld: outerPattern,
      patternNew: innerPattern,
    };

    let promise;
    switch (intendedUseType) {
      case "contract":
        promise = paymentsApi.paymentsApiIntendedUsePreviewContractsRetrieve(
          requestData,
          { signal: localController.signal },
        );
        break;
      case "coop_share":
        promise = paymentsApi.paymentsApiIntendedUsePreviewCoopSharesRetrieve(
          requestData,
          { signal: localController.signal },
        );
        break;
      case "coop_share_instalment":
        promise = paymentsApi.paymentsApiIntendedUsePreviewCoopSharesRetrieve(
          { ...requestData, instalments: true },
          { signal: localController.signal },
        );
        break;
      case "joker":
        promise = paymentsApi.paymentsApiIntendedUsePreviewJokerRetrieve(
          requestData,
          { signal: localController.signal },
        );
        break;
      default:
        alert("Unknown intended use type: " + intendedUseType);
        return;
    }

    promise
      .then((response) => {
        setMembers(response.members);
        setInnerPreviews(response.previewsNew);
        setOuterPreviews(response.previewsOld);
        setError(response.error);
        setWarning(response.warning);
        setTokens(response.tokens);
        if ("credits" in response) {
          setCredits(response.credits);
        } else {
          setPayments(response.payments);
        }
      })
      .catch((error) => {
        if (error.cause?.name === "AbortError") return;

        handleRequestError(
          error,
          "Fehler beim Laden der Vorschau für Verwendungszwecke",
        );
      })
      .finally(() => {
        setLoading(false);
      });
  }

  function getPaymentHeader() {
    if (intendedUseType === "joker") {
      return "Gutschrift";
    }
    return "Zahlung";
  }

  function buildPreviews() {
    if (error) {
      return <Alert variant={"warning"}>{error}</Alert>;
    }

    return (
      <Table responsive hover bordered>
        <thead>
          <tr>
            <th>{loading ? <Spinner size={"sm"} /> : getPaymentHeader()}</th>
            <th>Mitglied</th>
            <th>Vorschau Alt</th>
            <th>Vorschau Neu</th>
          </tr>
          <tr>
            <th colSpan={4} className={"text-center"}>
              Beispiel-Daten
            </th>
          </tr>
        </thead>
        <tbody>
          {members.map((member, index) => (
            <React.Fragment key={member.id!}>
              {index === 2 && (
                <tr>
                  <th colSpan={4} className={"text-center"}>
                    Echte Daten
                  </th>
                </tr>
              )}
              <tr>
                <td>
                  {formatCurrency(
                    intendedUseType === "joker"
                      ? credits[index]
                      : payments[index].amount,
                  )}
                  {intendedUseType === "contract" && (
                    <>
                      {", "}
                      {formatDateNumeric(
                        payments[index].subscriptionPaymentRangeStart,
                      )}
                    </>
                  )}
                </td>
                <td>
                  {member.firstName} {member.lastName} #{member.memberNo}
                </td>
                <td>{buildPreview(outerPreviews[index])}</td>
                <td>{buildPreview(innerPreviews[index])}</td>
              </tr>
            </React.Fragment>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td colSpan={4}>
              <TapirButton
                icon={"refresh"}
                text={"Andere Vorschau laden"}
                variant={"outline-secondary"}
                size={"sm"}
                onClick={() => {
                  fetchPreviews();
                }}
              />
            </td>
          </tr>
        </tfoot>
      </Table>
    );
  }

  function onTokenClicked(token: string) {
    if (!innerInputFieldRef.current) {
      return;
    }

    const before = innerPattern.slice(
      0,
      innerInputFieldRef.current.selectionStart,
    );
    const after = innerPattern.slice(
      innerInputFieldRef.current.selectionStart,
      innerPattern.length,
    );

    setInnerPattern(before + "{" + token + "}" + after);
  }

  return (
    <Modal show={show} onHide={onHide} centered={false} size={"xl"}>
      <Modal.Header>
        <span
          className={"d-flex justify-content-between"}
          style={{ width: "100%" }}
        >
          <ModalTitle>{title}</ModalTitle>
          <span className={"d-flex gap-2"}>
            <TapirButton
              icon={"check_circle"}
              text={"Übernehmen"}
              onClick={() => {
                setOuterPattern(innerPattern);
                onHide();
              }}
              variant={"outline-primary"}
            />
            <TapirButton
              icon={"cancel"}
              text={"Nicht übernehmen"}
              onClick={() => {
                onHide();
              }}
              variant={"outline-secondary"}
            />
          </span>
        </span>
      </Modal.Header>
      <Modal.Body>
        <div className={"mb-2"}>
          <Form.Control
            value={innerPattern}
            onChange={onChange}
            as={"textarea"}
            rows={4}
            ref={innerInputFieldRef}
          />
        </div>
        <Container>
          <Row>
            <div className={"d-flex flex-row gap-2 flex-wrap"}>
              {tokens.map((token) => (
                <span key={token}>
                  <TapirButton
                    icon={"new_label"}
                    size={"sm"}
                    variant={"outline-secondary"}
                    text={token}
                    onClick={() => {
                      onTokenClicked(token);
                    }}
                  />
                </span>
              ))}
            </div>
          </Row>
          {warning && (
            <Row className={"mt-4"}>
              <Alert variant={"warning"}>{warning}</Alert>
            </Row>
          )}
          <Row className={"mt-4"}>{buildPreviews()}</Row>
        </Container>
      </Modal.Body>
    </Modal>
  );
};

export default IntendedUseEditorModal;
