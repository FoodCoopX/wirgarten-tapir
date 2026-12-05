import React from "react";
import { Col, Form, Modal, Row } from "react-bootstrap";

import { GrowingPeriodOption } from "../../api-client/models/GrowingPeriodOption.ts";
import { ProductTypeOption } from "../../api-client/models/ProductTypeOption.ts";
import TapirButton from "../../components/TapirButton.tsx";
import { PriceDraft, RoundFormState } from "../types.ts";
import RoundPricesTable from "./RoundPricesTable.tsx";

interface RoundConfigModalProps {
  show: boolean;
  editing: boolean;
  form: RoundFormState;
  periods: GrowingPeriodOption[];
  productTypes: ProductTypeOption[];
  selectedProductType?: ProductTypeOption;
  canEditProductType: boolean;
  hasInvalidSize: boolean;
  onHide: () => void;
  onSave: () => void;
  onFormChange: (field: keyof RoundFormState, value: string | boolean) => void;
  onPriceChange: (
    productId: string,
    field: keyof PriceDraft,
    value: string,
  ) => void;
}

const RoundConfigModal: React.FC<RoundConfigModalProps> = ({
  show,
  editing,
  form,
  periods,
  productTypes,
  selectedProductType,
  canEditProductType,
  hasInvalidSize,
  onHide,
  onSave,
  onFormChange,
  onPriceChange,
}) => {
  const saveDisabled =
    !form.name ||
    !form.endAt ||
    !form.growingPeriodId ||
    !form.productTypeId ||
    (editing && !form.startAt) ||
    hasInvalidSize;

  return (
    <Modal show={show} onHide={onHide} size={"lg"}>
      <Modal.Header closeButton>
        <Modal.Title>
          {editing ? "Beitragsrunde bearbeiten" : "Neue Beitragsrunde"}
        </Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <Row className={"g-3"}>
          <Col md={6}>
            <Form.Group>
              <Form.Label>Name</Form.Label>
              <Form.Control
                value={form.name}
                onChange={(event) => onFormChange("name", event.target.value)}
              />
            </Form.Group>
          </Col>
        </Row>
        <Row className={"g-3"}>
          <Col md={6}>
            <Form.Group>
              <Form.Label>Vertragsperiode</Form.Label>
              <Form.Select
                value={form.growingPeriodId}
                disabled={editing}
                onChange={(event) =>
                  onFormChange("growingPeriodId", event.target.value)
                }
              >
                <option value={""}>Bitte wählen</option>
                {periods.map((period) => (
                  <option key={period.id} value={period.id}>
                    {new Date(period.startDate).toLocaleDateString("de-DE")} –{" "}
                    {new Date(period.endDate).toLocaleDateString("de-DE")}
                  </option>
                ))}
              </Form.Select>
            </Form.Group>
          </Col>
        </Row>
        <Row className={"g-3"}>
          <Col md={5}>
            <Form.Group>
              <Form.Label>Rundenstart</Form.Label>
              <Form.Control
                type={"datetime-local"}
                value={form.startAt}
                onChange={(event) =>
                  onFormChange("startAt", event.target.value)
                }
              />
            </Form.Group>
          </Col>
          <Col md={5}>
            <Form.Group>
              <Form.Label>Rundenende</Form.Label>
              <Form.Control
                type={"datetime-local"}
                value={form.endAt}
                onChange={(event) => onFormChange("endAt", event.target.value)}
              />
            </Form.Group>
          </Col>
        </Row>
        <Row className={"g-3"}>
          <Col md={4}>
            <Form.Group>
              <Form.Label>zu deckendes Jahresbudget (€)</Form.Label>
              <Form.Control
                value={form.targetAmountPerYear}
                onChange={(event) =>
                  onFormChange("targetAmountPerYear", event.target.value)
                }
              />
            </Form.Group>
          </Col>
        </Row>
        <Row className={"g-3"}>
          <Col md={3}>
            <Form.Group>
              <Form.Label>Produktanteil</Form.Label>
              <Form.Select
                value={form.productTypeId}
                disabled={!canEditProductType}
                onChange={(event) =>
                  onFormChange("productTypeId", event.target.value)
                }
              >
                <option value={""}>Bitte wählen</option>
                {productTypes.map((type) => (
                  <option key={type.id} value={type.id}>
                    {type.name}
                  </option>
                ))}
              </Form.Select>
            </Form.Group>
          </Col>
        </Row>
        <Row className={"g-3"}>
          <Col md={4}>
            <Form.Group>
              <Form.Label>Verfahren</Form.Label>
              <Form.Select
                value={form.biddingProcedure}
                onChange={(event) =>
                  onFormChange("biddingProcedure", event.target.value)
                }
              >
                <option value="simple">Einfaches Verfahren</option>
                <option value="bid_range">Gebotsspanne</option>
              </Form.Select>
            </Form.Group>
          </Col>
          <Col md={3}>
            <Form.Group>
              <Form.Label>Gebotsstufen</Form.Label>
              <Form.Select
                value={form.bidLevels}
                disabled={form.biddingProcedure === "bid_range"}
                onChange={(event) =>
                  onFormChange("bidLevels", event.target.value)
                }
              >
                <option value="1">1</option>
                <option value="2">2</option>
                <option value="3">3</option>
              </Form.Select>
            </Form.Group>
          </Col>
        </Row>
        <Row className={"g-3"}>
          <Col md={4}>
            <Form.Group>
              <Form.Check
                type={"checkbox"}
                label={"Auto-Verlängerte einbeziehen"}
                checked={form.includeAutoRenewed}
                disabled={!canEditProductType}
                onChange={(event) =>
                  onFormChange("includeAutoRenewed", event.target.checked)
                }
              />
            </Form.Group>
          </Col>
          <Col md={12}>
            <Form.Group>
              <Form.Label>Kommentar</Form.Label>
              <Form.Control
                as={"textarea"}
                rows={2}
                value={form.comment}
                onChange={(event) =>
                  onFormChange("comment", event.target.value)
                }
              />
            </Form.Group>
          </Col>
        </Row>

        {selectedProductType && (
          <RoundPricesTable
            productType={selectedProductType}
            form={form}
            onPriceChange={onPriceChange}
          />
        )}
      </Modal.Body>
      <Modal.Footer>
        <TapirButton
          variant={"outline-secondary"}
          icon={"close"}
          text={"Abbrechen"}
          onClick={onHide}
        />
        <TapirButton
          variant={"primary"}
          icon={"save"}
          text={"Speichern"}
          onClick={onSave}
          disabled={saveDisabled}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default RoundConfigModal;
