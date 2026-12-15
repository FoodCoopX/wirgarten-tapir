import React, { useEffect, useState } from "react";
import { Modal } from "react-bootstrap";
import { PlusLg, Trash, XLg } from "react-bootstrap-icons";
import { BakeryApi } from "../../../api-client";
import type {
  BreadGroup,
  BreadLabel,
  BreadList,
  BreadListRequest,
} from "../../../api-client/models";
import TapirButton from "../../../components/TapirButton";
import { useApi } from "../../../hooks/useApi";
import { handleRequestError } from "../../../utils/handleRequestError";
import "../../styles/bakery_styles.css";

interface BreadModalProps {
  bread: BreadList | null;
  onSave: (bread: BreadListRequest) => void;
  onClose: () => void;
}

export const BreadModal: React.FC<BreadModalProps> = ({
  bread,
  onSave,
  onClose,
}) => {
  const bakeryApi = useApi(BakeryApi);

  const [formData, setFormData] = useState<BreadListRequest>({
    name: "",
    description: "",
    ingredientsText: "",
    weight: 500,
    isActive: true,
    labels: [] as string[],
    piecesPerStoveLayer: [],
    oneBatchCanBeBakedInMoreThanOneStove: false,
    minPieces: undefined,
    maxPieces: undefined,
    minRemainingPieces: undefined,
    maxDirectOrderPercent: 100,
    group: null,
  });
  const [availableLabels, setAvailableLabels] = useState<BreadLabel[]>([]);
  const [availableGroups, setAvailableGroups] = useState<BreadGroup[]>([]);
  const [loading, setLoading] = useState(true);

  const [piecesInput, setPiecesInput] = useState("");

  useEffect(() => {
    loadLabels();
    loadGroups();
    if (bread) {
      const labelIds = (bread.labels || []).map((label) =>
        typeof label === "object" ? (label as any).id : label,
      );

      setFormData({
        name: bread.name,
        description: bread.description || "",
        ingredientsText: bread.ingredientsText || "",
        weight: Number(bread.weight),
        isActive: bread.isActive,
        labels: labelIds,
        piecesPerStoveLayer: bread.piecesPerStoveLayer || [],
        oneBatchCanBeBakedInMoreThanOneStove:
          bread.oneBatchCanBeBakedInMoreThanOneStove || false,
        minPieces: bread.minPieces,
        maxPieces: bread.maxPieces,
        minRemainingPieces: bread.minRemainingPieces,
        maxDirectOrderPercent: bread.maxDirectOrderPercent ?? 100,
        group: bread.group ?? null,
      });
    }
  }, [bread]);

  const loadGroups = () => {
    bakeryApi
      .bakeryBreadGroupsList()
      .then((data) => {
        setAvailableGroups(data);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden der Gruppen");
      });
  };

  const loadLabels = () => {
    setLoading(true);
    bakeryApi
      .bakeryLabelsList()
      .then((data) => {
        setAvailableLabels(data);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden der Labels");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSave(formData);
  };

  const toggleLabel = (labelId: string) => {
    setFormData((prev) => ({
      ...prev,
      labels: prev.labels!.includes(labelId)
        ? prev.labels!.filter((id) => id !== labelId)
        : [...prev.labels!, labelId],
    }));
  };

  const addPiecesPerLayer = () => {
    const value = Number.parseInt(piecesInput);
    if (
      !Number.isNaN(value) &&
      value > 0 &&
      !formData.piecesPerStoveLayer?.includes(value)
    ) {
      setFormData((prev) => ({
        ...prev,
        piecesPerStoveLayer: [...(prev.piecesPerStoveLayer || []), value].sort(
          (a, b) => a - b,
        ),
      }));
      setPiecesInput("");
    }
  };

  const removePiecesPerLayer = (value: number) => {
    setFormData((prev) => ({
      ...prev,
      piecesPerStoveLayer: (prev.piecesPerStoveLayer || []).filter(
        (v: number) => v !== value,
      ),
    }));
  };

  const assignedLabels = availableLabels.filter((label) =>
    formData.labels!.includes(label.id!),
  );
  const unassignedLabels = availableLabels.filter(
    (label) => !formData.labels!.includes(label.id!),
  );

  return (
    <Modal show onHide={onClose} size="lg" centered>
      <Modal.Header closeButton className="header-darkbrown-on-sahara">
        <Modal.Title>
          <h5 className="mb-0">{bread ? "Brot bearbeiten" : "Neues Brot"}</h5>
        </Modal.Title>
      </Modal.Header>

      <form onSubmit={handleSubmit}>
        <Modal.Body>
          <div className="row">
            <div className="col-md-8">
              <div className="mb-3">
                <label htmlFor="name" className="form-label fw-bold">
                  Name <span className="text-danger">*</span>
                </label>
                <input
                  type="text"
                  className="form-control"
                  id="name"
                  value={formData.name}
                  onChange={(e) =>
                    setFormData({ ...formData, name: e.target.value })
                  }
                  required
                  placeholder="z.B. Vollkornbrot"
                />
              </div>
            </div>

            <div className="col-md-4">
              <div className="mb-3">
                <label htmlFor="weight" className="form-label fw-bold">
                  Gewicht (g) <span className="text-danger">*</span>
                </label>
                <input
                  type="number"
                  className="form-control"
                  id="weight"
                  value={formData.weight}
                  onChange={(e) =>
                    setFormData({ ...formData, weight: Number(e.target.value) })
                  }
                  required
                  min="0"
                  step="10"
                />
              </div>
            </div>
          </div>

          <div className="mb-3">
            <label htmlFor="description" className="form-label fw-bold">
              Beschreibung
            </label>
            <textarea
              className="form-control"
              id="description"
              rows={3}
              value={formData.description}
              onChange={(e) =>
                setFormData({ ...formData, description: e.target.value })
              }
              placeholder="Beschreibung des Brots..."
            />
          </div>

          <div className="mb-3">
            <label htmlFor="ingredientsText" className="form-label fw-bold">
              Zutaten für E-Mails
            </label>
            <textarea
              className="form-control"
              id="ingredientsText"
              rows={3}
              value={formData.ingredientsText}
              onChange={(e) =>
                setFormData({ ...formData, ingredientsText: e.target.value })
              }
              placeholder="z.B. WEIZENmehl 550 87%, Wasser, ROGGENmehl 1150 13%, Salz"
            />
            <small className="text-muted">
              Wird nur in den E-Mail-Platzhaltern „Brote der Woche“ und „Brote
              der nächsten Woche“ angezeigt.
            </small>
          </div>

          <div className="mb-3">
            <label className="form-label fw-bold">
              Labels
              {formData.labels!.length > 0 && (
                <span className="badge badge-bakery-success ms-2">
                  {formData.labels!.length}
                </span>
              )}
            </label>

            {loading ? (
              <div className="text-center py-3">
                <div
                  className="spinner-border spinner-border-sm spinner-bakery"
                  role="status"
                >
                  <span className="visually-hidden">Lädt...</span>
                </div>
              </div>
            ) : (
              <>
                {assignedLabels.length > 0 && (
                  <div className="mb-2">
                    <small className="text-muted d-block mb-1">
                      Zugewiesen:
                    </small>
                    <div className="d-flex flex-wrap gap-2">
                      {assignedLabels.map((label) => (
                        <button
                          type="button"
                          key={label.id}
                          className="badge badge-bakery-success border-0"
                          style={{
                            cursor: "pointer",
                            fontSize: "0.75rem",
                            padding: "0.25rem 0.5rem",
                          }}
                          onClick={() => toggleLabel(label.id!)}
                          title="Klicken zum Entfernen"
                        >
                          {label.name} <XLg size={10} />
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {unassignedLabels.length > 0 && (
                  <div>
                    <small className="text-muted d-block mb-1">
                      Verfügbar:
                    </small>
                    <div className="d-flex flex-wrap gap-2">
                      {unassignedLabels.map((label) => (
                        <button
                          type="button"
                          key={label.id}
                          className="badge badge-bakery-muted border-0"
                          style={{
                            cursor: "pointer",
                            fontSize: "0.75rem",
                            padding: "0.25rem 0.5rem",
                          }}
                          onClick={() => toggleLabel(label.id!)}
                          title="Klicken zum Hinzufügen"
                        >
                          {label.name} <PlusLg size={10} />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {availableLabels.length === 0 && (
                  <div className="text-muted small">
                    Keine Labels verfügbar.
                  </div>
                )}
              </>
            )}
          </div>

          <div className="form-check form-switch mb-3">
            <input
              className="form-check-input form-switch-bakery"
              type="checkbox"
              id="isActive"
              checked={formData.isActive}
              onChange={(e) =>
                setFormData({ ...formData, isActive: e.target.checked })
              }
            />
            <label className="form-check-label" htmlFor="isActive">
              aktiv
            </label>
          </div>

          <div className="border rounded p-3 bg-bakery-gray-light">
            <h6 className="mb-0 text-bakery-primary-darker">Back-Details</h6>

            <div className="mt-3">
              <div className="mb-3">
                <label className="form-label fw-bold small">
                  Stücke pro Etage
                </label>
                <span
                  className="text-muted d-block"
                  style={{ fontSize: "0.75rem", marginBottom: "0.5rem" }}
                >
                  Mögliche Anzahl Brote, die pro Etage gebacken werden können.{" "}
                  <br />
                  Um mehrere Zahlen einzugeben bzw. um zu speichern, bitte auf
                  "+" klicken oder "Enter" drücken.
                </span>
                <div className="input-group input-group-sm mb-2">
                  <input
                    type="number"
                    className="form-control"
                    value={piecesInput}
                    onChange={(e) => setPiecesInput(e.target.value)}
                    onKeyPress={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        addPiecesPerLayer();
                      }
                    }}
                    placeholder="Anzahl eingeben..."
                    min="1"
                  />
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={addPiecesPerLayer}
                  >
                    <PlusLg size={14} />
                  </button>
                </div>
                <div className="d-flex flex-wrap gap-2">
                  {(formData.piecesPerStoveLayer || []).map((value: number) => (
                    <button
                      type="button"
                      key={value}
                      className="badge bg-secondary border-0"
                      style={{ fontSize: "0.85rem", cursor: "pointer" }}
                      onClick={() => removePiecesPerLayer(value)}
                      title="Klicken zum Entfernen"
                      aria-label={`${value} entfernen`}
                    >
                      {value} <Trash size={12} className="ms-1" />
                    </button>
                  ))}
                </div>
              </div>

              <div className="form-check form-switch mb-3">
                <input
                  className="form-check-input form-switch-bakery"
                  type="checkbox"
                  id="oneBatchCanBeBakedInMoreThanOneStove"
                  checked={formData.oneBatchCanBeBakedInMoreThanOneStove}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      oneBatchCanBeBakedInMoreThanOneStove: e.target.checked,
                    })
                  }
                />
                <label
                  className="form-check-label small"
                  htmlFor="oneBatchCanBeBakedInMoreThanOneStove"
                >
                  Ein Teig kann in mehreren Ofengängen gebacken werden{" "}
                  <span
                    className="text-muted d-block"
                    style={{ fontSize: "0.75rem" }}
                  >
                    (z.B. wenn der Teig zwischendurch gekühlt werden kann)
                  </span>
                </label>
              </div>

              <div className="mb-3">
                <label htmlFor="group" className="form-label fw-bold small">
                  Gruppe
                </label>
                <span
                  className="text-muted d-block"
                  style={{ fontSize: "0.75rem", marginBottom: "0.5rem" }}
                >
                  Brote einer Gruppe (z.B. aus einem Teig) können zusammen auf
                  einer Etage gebacken werden. Min. und Max. Stück gelten dann
                  für alle am Backtag verfügbaren Brote der Gruppe zusammen.
                  Tageseinstellungen gelten dagegen nur für das einzelne Brot.
                </span>
                <select
                  id="group"
                  className="form-select form-select-sm"
                  value={formData.group ?? ""}
                  onChange={(e) =>
                    setFormData({ ...formData, group: e.target.value || null })
                  }
                >
                  <option value="">keine Gruppe</option>
                  {availableGroups.map((group) => (
                    <option key={group.id} value={group.id}>
                      {group.name}
                    </option>
                  ))}
                </select>
                {availableGroups.length === 0 && (
                  <small className="text-muted">
                    Gruppen werden in der Karte „Gruppen“ angelegt.
                  </small>
                )}
              </div>

              <div className="row">
                <div className="col-md-4">
                  <div className="mb-3">
                    <label
                      htmlFor="minPieces"
                      className="form-label fw-bold small"
                    >
                      Min. Stück
                    </label>
                    <input
                      type="number"
                      className="form-control form-control-sm"
                      id="minPieces"
                      value={formData.minPieces || ""}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          minPieces: e.target.value
                            ? Number.parseInt(e.target.value)
                            : undefined,
                        })
                      }
                      min="0"
                      placeholder="z.B. 10"
                    />
                    <small className="text-muted">
                      {formData.group
                        ? "Mindestanzahl der Gruppe pro Backtag"
                        : "Mindestanzahl pro Backtag"}
                    </small>
                  </div>
                </div>

                <div className="col-md-4">
                  <div className="mb-3">
                    <label
                      htmlFor="maxPieces"
                      className="form-label fw-bold small"
                    >
                      Max. Stück
                    </label>
                    <input
                      type="number"
                      className="form-control form-control-sm"
                      id="maxPieces"
                      value={formData.maxPieces || ""}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          maxPieces: e.target.value
                            ? Number.parseInt(e.target.value)
                            : undefined,
                        })
                      }
                      min="0"
                      placeholder="z.B. 50"
                    />
                    <small className="text-muted">
                      {formData.group
                        ? "Maximalanzahl der Gruppe pro Backtag"
                        : "Maximalanzahl pro Backtag"}
                    </small>
                  </div>
                </div>

                <div className="col-md-4">
                  <div className="mb-3">
                    <label
                      htmlFor="minRemainingPieces"
                      className="form-label fw-bold small"
                    >
                      Min. Rest
                    </label>
                    <input
                      type="number"
                      className="form-control form-control-sm"
                      id="minRemainingPieces"
                      value={formData.minRemainingPieces || ""}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          minRemainingPieces: e.target.value
                            ? Number.parseInt(e.target.value)
                            : undefined,
                        })
                      }
                      min="0"
                      placeholder="z.B. 5"
                    />
                    <small className="text-muted">Für Laufkundschaft</small>
                  </div>
                </div>
              </div>

              <div className="row">
                <div className="col-md-4">
                  <div className="mb-3">
                    <label
                      htmlFor="maxDirectOrderPercent"
                      className="form-label fw-bold small"
                    >
                      Max. direkt bestellbar (%)
                    </label>
                    <input
                      type="number"
                      className="form-control form-control-sm"
                      id="maxDirectOrderPercent"
                      value={formData.maxDirectOrderPercent ?? ""}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          maxDirectOrderPercent: e.target.value
                            ? Number.parseInt(e.target.value)
                            : undefined,
                        })
                      }
                      min="0"
                      max="100"
                      required
                    />
                    <small className="text-muted">
                      Anteil der Gesamtkapazität des Tages abzüglich Min. Rest,
                      den Mitglieder direkt bestellen können. Die
                      Gesamtkapazität ist meist Max. Stück; Tageseinstellungen
                      und Gruppen können sie ändern. Gilt für alle Wochen, wenn
                      der Wochenplan nichts anderes sagt.
                    </small>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </Modal.Body>

        <div className="modal-footer">
          <TapirButton variant="secondary" text="Abbrechen" onClick={onClose} />
          <TapirButton
            variant=""
            className="dark-brown-button"
            text="Speichern & Schließen"
            icon="save"
            type="submit"
          />
        </div>
      </form>
    </Modal>
  );
};
