import React, { useEffect, useState } from "react";
import {
  Alert,
  Card,
  Col,
  Form,
  ListGroup,
  Modal,
  Row,
  Spinner,
  Table,
} from "react-bootstrap";
import {
  PickingModeEnum,
  ProductBasketSizeEquivalence,
  SubscriptionsApi,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import { HTML_ALLOWED_TEXT } from "../utils/HTML_ALLOWED_TEXT.ts";
import {
  getPeriodIdFromUrl,
  getProductIdFromUrl,
} from "./get_parameter_from_url.ts";

interface ProductModalProps {
  show: boolean;
  onHide: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const ProductModal: React.FC<ProductModalProps> = ({
  show,
  onHide,
  setToastDatas,
}) => {
  const api = useApi(SubscriptionsApi);
  const [productName, setProductName] = useState<string>("");
  const [isBaseProduct, setIsBaseProduct] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [price, setPrice] = useState(0);
  const [size, setSize] = useState(0);
  const [capacity, setCapacity] = useState<number | null>(null);
  const [descriptionInBestellWizard, setDescriptionInBestellWizard] =
    useState("");
  const [urlOfImageInBestellWizard, setUrlOfImageInBestellWizard] =
    useState("");
  const [equivalences, setEquivalences] = useState<
    ProductBasketSizeEquivalence[]
  >([]);
  const [pickingMode, setPickingMode] = useState<PickingModeEnum>(
    PickingModeEnum.Share,
  );
  const [minCoopShares, setMinCoopShares] = useState(0);
  const [showMinCoopShares, setShowMinCoopShares] = useState(false);
  const [dataLoading, setDataLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [priceIsPerDelivery, setPriceIsPerDelivery] = useState(false);
  const [hiddenInBestellWizard, setHiddenInBestellWizard] = useState(false);
  const [solidarityChoices, setSolidarityChoices] = useState("");
  const [priceLocked, setPriceLocked] = useState(false);

  useEffect(() => {
    if (!show) return;

    setDataLoading(true);

    if (!getProductIdFromUrl()) return;

    api
      .subscriptionsApiExtendedProductRetrieve({
        productId: getProductIdFromUrl(),
        growingPeriodId: getPeriodIdFromUrl(),
      })
      .then((extendedProduct) => {
        setProductName(extendedProduct.name);
        setIsBaseProduct(extendedProduct.base);
        setDeleted(extendedProduct.deleted);
        setPrice(extendedProduct.price);
        setSize(extendedProduct.size);
        setEquivalences(extendedProduct.basketSizeEquivalences);
        setPickingMode(extendedProduct.pickingMode);
        setDescriptionInBestellWizard(
          extendedProduct.descriptionInBestellwizard,
        );
        setUrlOfImageInBestellWizard(extendedProduct.urlOfImageInBestellwizard);
        setCapacity(extendedProduct.capacity);
        setMinCoopShares(extendedProduct.minCoopShares);
        setShowMinCoopShares(extendedProduct.showMinCoopShares);
        setPriceIsPerDelivery(extendedProduct.pricePerDelivery);
        setHiddenInBestellWizard(extendedProduct.hiddenInBestellWizard);
        setSolidarityChoices(extendedProduct.solidarityChoices);
        setPriceLocked(extendedProduct.priceLocked);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Daten der Anteilsgröße",
          setToastDatas,
        ),
      )
      .finally(() => setDataLoading(false));
  }, [show]);

  function onSave() {
    const form = document.getElementById("productForm") as HTMLFormElement;
    if (!form.reportValidity()) return;

    setSaving(true);

    api
      .subscriptionsApiExtendedProductPartialUpdate({
        patchedExtendedProductRequest: {
          id: getProductIdFromUrl(),
          name: productName,
          base: isBaseProduct,
          size: size,
          price: price,
          basketSizeEquivalences: equivalences,
          deleted: deleted,
          growingPeriodId: getPeriodIdFromUrl(),
          descriptionInBestellwizard: descriptionInBestellWizard,
          urlOfImageInBestellwizard: urlOfImageInBestellWizard,
          capacity: capacity,
          minCoopShares: minCoopShares,
          hiddenInBestellWizard: hiddenInBestellWizard,
          solidarityChoices: solidarityChoices,
        },
      })
      .then(() => location.reload())
      .catch((error) =>
        handleRequestError(error, "Fehler beim Speichern", setToastDatas),
      )
      .finally(() => setSaving(false));
  }

  function onEquivalenceChanged(index: number, value: number) {
    const newEquivalences = [...equivalences];
    newEquivalences[index].quantity = value;
    setEquivalences(newEquivalences);
  }

  function getModalBody() {
    if (dataLoading) {
      return (
        <Modal.Body>
          <Spinner />
        </Modal.Body>
      );
    }

    return (
      <ListGroup variant={"flush"}>
        <Form id={"productForm"}>
          {priceLocked && (
            <ListGroup.Item>
              <Alert variant={"warning"}>
                Für diese Vertragsperiode läuft eine Beitragsrunde. Der Preis
                ist gesperrt, weil er den Richtwert der Runde bildet. Änderungen
                am Preis sind erst nach dem Ende der Bietrunde wieder möglich.
                Die Anteilsgröße bleibt änderbar; sie zählt nur für die
                Kapazität.
              </Alert>
            </ListGroup.Item>
          )}
          <ListGroup.Item>
            <Row>
              <Col>
                <Card.Title>Allgemein</Card.Title>
              </Col>
            </Row>
            <Row>
              <Col>
                <Form.Group>
                  <Form.Label>Name der Anteilsgröße</Form.Label>
                  <Form.Control
                    value={productName}
                    onChange={(e) => setProductName(e.target.value)}
                    placeholder={"Name der Anteilsgröße"}
                  />
                  <Form.Text>
                    Wird ohne den Produktanteil angezeigt (z.B. in Mails), daher
                    eindeutig und selbsterklärend benennen, z.B.
                    "S-Gemüseanteil" statt "S".
                  </Form.Text>
                </Form.Group>
              </Col>
              <Col>
                <Form.Group>
                  <Form.Label htmlFor={"is_baseproduct"}>
                    Ist Basis-Anteilsgröße
                  </Form.Label>
                  <Form.Check
                    checked={isBaseProduct}
                    onChange={(e) => setIsBaseProduct(e.target.checked)}
                    id={"is_baseproduct"}
                  />
                </Form.Group>
              </Col>
            </Row>
            <Row className={"mt-2"}>
              <Col>
                <Form.Group>
                  <Form.Label>
                    Preis ({priceIsPerDelivery ? "pro Lieferung" : "monatlich"},
                    €)
                  </Form.Label>
                  <Form.Control
                    value={price}
                    type={"number"}
                    min={0}
                    step={0.01}
                    disabled={priceLocked}
                    onChange={(e) =>
                      setPrice(Number.parseFloat(e.target.value))
                    }
                  />
                </Form.Group>
              </Col>
              {showMinCoopShares && (
                <Col>
                  <Form.Group>
                    <Form.Label>Pflicht-Genossenschaftsanteile</Form.Label>
                    <Form.Control
                      value={minCoopShares}
                      type={"number"}
                      min={0}
                      step={1}
                      onChange={(e) =>
                        setMinCoopShares(Number.parseFloat(e.target.value))
                      }
                    />
                  </Form.Group>
                  <Form.Text>
                    Anzahl an Genossenschaftsanteilen, die pro bestelltem Anteil
                    dieser Anteilsgröße gezeichnet werden müssen.
                  </Form.Text>
                </Col>
              )}
            </Row>
          </ListGroup.Item>
          <ListGroup.Item>
            <Row>
              <Col>
                <Card.Title>BestellWizard</Card.Title>
              </Col>
            </Row>
            <Row>
              <Col>
                <Form.Group controlId={"photo"}>
                  <Form.Label>Beschreibung im BestellWizard</Form.Label>
                  <Form.Control
                    type={"text"}
                    as={"textarea"}
                    value={descriptionInBestellWizard}
                    onChange={(e) =>
                      setDescriptionInBestellWizard(e.target.value)
                    }
                  />
                  <Form.Text>
                    Beispiel: "für ca. eine Person". <br />
                    {HTML_ALLOWED_TEXT}
                  </Form.Text>
                </Form.Group>
              </Col>
              <Col>
                <Form.Group controlId={"photo"}>
                  <Form.Label>URL zu Bild im BestellWizard</Form.Label>
                  <Form.Control
                    type={"text"}
                    value={urlOfImageInBestellWizard}
                    onChange={(e) =>
                      setUrlOfImageInBestellWizard(e.target.value)
                    }
                  />
                  <Form.Text>
                    Bilder können z.B. im Mail-Modul unter "Medien Verwalten"
                    hochgeladen werden
                  </Form.Text>
                </Form.Group>
              </Col>
            </Row>
            <Row className={"mt-2"}>
              <Col>
                <Form.Group controlId={"hidden_in_bw"}>
                  <Form.Check
                    checked={hiddenInBestellWizard}
                    onChange={(e) => setHiddenInBestellWizard(e.target.checked)}
                    label={"Wird in BestellWizard versteckt"}
                  />
                  <Form.Text>
                    Anteilsgrößen können im BestellWizard versteckt werden,
                    sodass normale Mitglieder sie nicht mehr bestellen können.
                    Diese Anteilsgrößen können nur von Betrieb-Admins verteilt
                    werden, indem sie Warteliste-Einträge erzeugen und erfüllen.
                  </Form.Text>
                </Form.Group>
              </Col>
            </Row>
            <Row className={"mt-2"}>
              <Col>
                <Form.Group controlId={"solidarity_choices"}>
                  <Form.Label>Solidarbeitrag-Stufen</Form.Label>
                  <Form.Control
                    type={"text"}
                    value={solidarityChoices}
                    maxLength={512}
                    pattern={String.raw`[\d\s.,\-]*`}
                    onChange={(e) => setSolidarityChoices(e.target.value)}
                  />
                  <Form.Text>
                    Komma-getrennte Beträge in €, z.B. "-10, 0, 10, 20".
                    Nachkommastellen mit Punkt angeben, z.B. "2.5" für 2,50 €.
                    Wenn ausgefüllt, ersetzen diese Stufen im BestellWizard die
                    allgemeinen Solidarbeitrag-Stufen aus der Konfiguration,
                    sobald diese Anteilsgröße bestellt wird. Der kleinste Wert
                    ist dann der Mindestbeitrag, auch bei manueller Eingabe und
                    bei Änderungen im Mitgliederbereich. Leer lassen, um die
                    allgemeinen Stufen zu verwenden.
                  </Form.Text>
                </Form.Group>
              </Col>
            </Row>
          </ListGroup.Item>
          <ListGroup.Item>
            <Row>
              <Col>
                <Card.Title>Größe & Kapazitäten</Card.Title>
              </Col>
            </Row>
            <Row>
              <Col>
                <Form.Group>
                  <Form.Label>
                    Größe (im Verhältnis zur Basis-Anteilsgröße)
                  </Form.Label>
                  <Form.Control
                    value={size}
                    type={"number"}
                    step={"any"}
                    min={0}
                    onChange={(e) => setSize(Number.parseFloat(e.target.value))}
                  />
                </Form.Group>
              </Col>
              <Col>
                <Form.Group>
                  <Form.Label>Kapazität</Form.Label>
                  <Form.Control
                    value={capacity ?? ""}
                    type={"number"}
                    step={"any"}
                    min={0}
                    onChange={(e) => {
                      setCapacity(
                        e.target.value
                          ? Number.parseFloat(e.target.value)
                          : null,
                      );
                    }}
                  />
                  <Form.Text>
                    Kapazitätsgrenze für diese Anteilsgröße, als Vertragsanzahl.{" "}
                    Leer lassen für keine Grenze.
                  </Form.Text>
                </Form.Group>
              </Col>
            </Row>
            {pickingMode === PickingModeEnum.Basket && (
              <Row>
                <Col>
                  <Table striped hover responsive>
                    <thead>
                      <tr>
                        <th>Kistengröße</th>
                        <th>Menge</th>
                      </tr>
                    </thead>
                    <tbody>
                      {equivalences.map((equivalence, index) => {
                        return (
                          <tr key={equivalence.basketSizeName}>
                            <td>{equivalence.basketSizeName}</td>
                            <td>
                              <Form.Control
                                type={"number"}
                                min={0}
                                step={1}
                                value={equivalence.quantity}
                                onChange={(event) =>
                                  onEquivalenceChanged(
                                    index,
                                    Number.parseInt(event.target.value),
                                  )
                                }
                              />
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </Table>
                </Col>
              </Row>
            )}
          </ListGroup.Item>
        </Form>
      </ListGroup>
    );
  }

  return (
    <Modal show={show} onHide={onHide} centered={true} size={"lg"}>
      <Modal.Header closeButton>
        <h5 className={"mb-0"}>Anteilsgröße bearbeiten</h5>
      </Modal.Header>
      {getModalBody()}
      <Modal.Footer>
        <TapirButton
          text={"Speichern"}
          icon={"save"}
          variant={"primary"}
          loading={saving}
          onClick={onSave}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default ProductModal;
