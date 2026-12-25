import React, { useEffect, useState } from "react";
import { Modal, Table } from "react-bootstrap";
import { ArrowRepeat, InfoCircle } from "react-bootstrap-icons";
import { BakeryApi } from "../../../api-client";
import type { BreadList } from "../../../api-client/models";
import TapirButton from "../../../components/TapirButton";
import { useApi } from "../../../hooks/useApi";
import { handleRequestError } from "../../../utils/handleRequestError";
import "../../styles/bakery_styles.css";
import { BakerySpinner } from "../BakerySpinner";

interface DailySettingsModalProps {
  year: number;
  week: number;
  day: number;
  dayLabel: string;
  activeBreads: BreadList[];
  // While the breads of the week are loading or being replaced.
  disabled: boolean;
}

interface SpecificsData {
  [breadId: string]: {
    minPieces: string;
    maxPieces: string;
    minRemainingPieces: string;
    fixedPieces: string;
  };
}

const NO_VALUES: SpecificsData[string] = {
  minPieces: "",
  maxPieces: "",
  minRemainingPieces: "",
  fixedPieces: "",
};

const FIELDS = [
  {
    key: "minPieces" as const,
    label: "Min. Stück",
    help: "Mindestanzahl die gesamt gebacken werden soll (in einer Gruppe: nur dieses Brot)",
  },
  {
    key: "maxPieces" as const,
    label: "Max. Stück",
    help: "Maximale Anzahl die gesamt gebacken werden kann (in einer Gruppe: nur dieses Brot)",
  },
  {
    key: "minRemainingPieces" as const,
    label: "Min. Rest",
    help: "Direkte Bestellungen von Cafés etc. (wird immer gebacken, auch wenn kein Mitglied das Brot bekommt)",
  },
  {
    key: "fixedPieces" as const,
    label: "Fixe Stück",
    help: "exakte Anzahl für diesen Tag (wird im Backplan direkt so übernommen; in einer Gruppe zählt sie zur Gruppe)",
  },
];

export const DailySettingsModal: React.FC<DailySettingsModalProps> = ({
  year,
  week,
  day,
  dayLabel,
  activeBreads,
  disabled,
}) => {
  const bakeryApi = useApi(BakeryApi);

  const [show, setShow] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [specifics, setSpecifics] = useState<SpecificsData>({});
  const [initialSpecifics, setInitialSpecifics] = useState<SpecificsData>({});

  useEffect(() => {
    if (show) {
      loadData();
    }
  }, [show, year, week, day]);

  const cannotSave = loading || loadFailed || saving;

  const handleKeyDown = (e: React.KeyboardEvent) => {
    // Only in a field: on a button, Enter presses that button.
    if (
      e.key === "Enter" &&
      e.target instanceof HTMLInputElement &&
      !cannotSave
    ) {
      e.preventDefault();
      handleSaveAndClose();
    }
  };

  const loadData = () => {
    setLoading(true);
    setLoadFailed(false);
    setSpecifics({});
    setInitialSpecifics({});
    bakeryApi
      .bakeryBreadSpecificsList({
        year,
        deliveryWeek: week,
        deliveryDay: day,
      })
      .then((existing) => {
        const initial: SpecificsData = {};
        // Every saved row, not only those of the breads shown now: a bread
        // that appears later must not be saved without its values.
        existing.forEach((entry) => {
          initial[entry.bread] = {
            minPieces: String(entry.minPieces ?? ""),
            maxPieces: String(entry.maxPieces ?? ""),
            minRemainingPieces: String(entry.minRemainingPieces ?? ""),
            fixedPieces: String(entry.fixedPieces ?? ""),
          };
        });

        setSpecifics(initial);
        setInitialSpecifics(structuredClone(initial));
      })
      .catch((error) => {
        setLoadFailed(true);
        handleRequestError(error, "Fehler beim Laden der Tageseinstellungen");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  // A group's limits on this day, from the own values of its breads that are
  // available: the largest minimum and the smallest maximum, as the solver
  // does. A bread alone in its group that day keeps its own values.
  const getGroupLimits = (bread: BreadList) => {
    if (!bread.group) return null;
    const members = activeBreads.filter((b) => b.group === bread.group);
    if (members.length < 2) return null;
    const mins = members
      .map((b) => b.minPieces)
      .filter((v): v is number => v != null);
    const maxes = members
      .map((b) => b.maxPieces)
      .filter((v): v is number => v != null);
    return {
      min: mins.length > 0 ? Math.max(...mins) : null,
      max: maxes.length > 0 ? Math.min(...maxes) : null,
    };
  };

  const describeGroupLimits = (limits: {
    min: number | null;
    max: number | null;
  }): string => {
    const parts = [
      limits.min != null ? `Min. ${limits.min}` : null,
      limits.max != null ? `Max. ${limits.max}` : null,
    ].filter(Boolean);
    return parts.length > 0
      ? `zusammen ${parts.join(" · ")}`
      : "ohne Min./Max.";
  };

  const getPlaceholder = (
    bread: BreadList,
    field: keyof SpecificsData[string],
  ): string => {
    // A grouped bread's own min/max bound its group, not the bread on this day.
    if (
      (field === "minPieces" || field === "maxPieces") &&
      getGroupLimits(bread)
    ) {
      return "-";
    }
    const fieldMap = {
      minPieces: bread.minPieces,
      maxPieces: bread.maxPieces,
      minRemainingPieces: bread.minRemainingPieces,
      fixedPieces: undefined, // fixed_pieces has no default in Bread model
    };

    const defaultValue = fieldMap[field];
    return defaultValue != null ? `${defaultValue}` : "-";
  };

  const handleCellChange = (
    breadId: string,
    field: keyof SpecificsData[string],
    value: string,
  ) => {
    const sanitized = value.trim();
    // Whole numbers only, as the API expects.
    if (!/^\d*$/.test(sanitized)) return;

    setSpecifics((prev) => ({
      ...prev,
      [breadId]: {
        ...(prev[breadId] ?? NO_VALUES),
        [field]: sanitized,
      },
    }));
  };

  const handleSaveAndClose = () => {
    setSaving(true);

    const updates: Array<{
      bread: string;
      minPieces: number | null;
      maxPieces: number | null;
      minRemainingPieces: number | null;
      fixedPieces: number | null;
    }> = [];

    Object.entries(specifics).forEach(([breadId, values]) => {
      const initial = initialSpecifics[breadId] ?? NO_VALUES;
      const changed =
        values.minPieces !== initial.minPieces ||
        values.maxPieces !== initial.maxPieces ||
        values.minRemainingPieces !== initial.minRemainingPieces ||
        values.fixedPieces !== initial.fixedPieces;

      if (changed) {
        updates.push({
          bread: breadId,
          minPieces: values.minPieces === "" ? null : Number(values.minPieces),
          maxPieces: values.maxPieces === "" ? null : Number(values.maxPieces),
          minRemainingPieces:
            values.minRemainingPieces === ""
              ? null
              : Number(values.minRemainingPieces),
          fixedPieces:
            values.fixedPieces === "" ? null : Number(values.fixedPieces),
        });
      }
    });

    if (updates.length === 0) {
      setShow(false);
      setSaving(false);
      return;
    }

    bakeryApi
      .bakeryBreadSpecificsBulkUpdateCreate({
        breadSpecificsPerDeliveryDayBulkUpdateRequest: {
          year,
          deliveryWeek: week,
          deliveryDay: day,
          updates,
        },
      })
      .then(() => {
        setShow(false);
      })
      .catch((error) => {
        handleRequestError(
          error,
          "Fehler beim Speichern der Tageseinstellungen",
        );
      })
      .finally(() => {
        setSaving(false);
      });
  };

  return (
    <>
      <TapirButton
        variant=""
        className="btn-bakery-primary w-100 mt-2"
        size="sm"
        icon="settings"
        text="Tageseinstellungen"
        onClick={() => setShow(true)}
        disabled={disabled}
        style={{ border: "1px solid rgba(255,255,255,0.4)" }}
      />

      <Modal
        show={show}
        onHide={() => {
          if (!saving) setShow(false);
        }}
        onKeyDown={handleKeyDown}
        size={activeBreads.length > 6 ? undefined : "xl"}
        centered
        scrollable
        style={activeBreads.length > 6 ? { maxWidth: "95vw" } : {}}
      >
        <Modal.Header closeButton className="header-white-on-middle-brown">
          <Modal.Title>
            <h5 className="mb-0">
              <span
                className="material-icons me-2"
                style={{ fontSize: "20px", verticalAlign: "middle" }}
              >
                settings
              </span>
              Tageseinstellungen — {dayLabel}, KW {week}/{year}
            </h5>
          </Modal.Title>
          {saving && (
            <span className="badge bg-warning ms-2">
              <ArrowRepeat size={14} className="me-1 spinner-grow-sm" />
              Speichert...
            </span>
          )}
        </Modal.Header>

        <Modal.Body className="p-3">
          {loading ? (
            <div className="text-center py-5">
              <BakerySpinner className="spinner-bakery-primary" />
              <p className="mt-2 text-muted">Lade Daten...</p>
            </div>
          ) : loadFailed ? (
            <div className="alert alert-danger mb-0" role="alert">
              Die Tageseinstellungen konnten nicht geladen werden. Bitte
              schließe das Fenster und versuche es erneut.
            </div>
          ) : activeBreads.length === 0 ? (
            <div
              className="alert alert-info d-flex align-items-center"
              role="alert"
            >
              <InfoCircle size={20} className="me-2" />
              Keine Brote für diesen Tag verfügbar. Aktiviere zuerst Brote im
              Wochenplan.
            </div>
          ) : (
            <div className="card">
              <div className="card-body p-0">
                <Table responsive bordered hover className="mb-0">
                  <thead
                    className="table-header-bakery"
                    style={{
                      position: "sticky",
                      top: 0,
                      zIndex: 10,
                    }}
                  >
                    <tr>
                      <th style={{ minWidth: "150px" }}>Brot</th>
                      {FIELDS.map((f) => (
                        <th
                          key={f.key}
                          className="text-center"
                          style={{ minWidth: "120px" }}
                        >
                          <div>{f.label}</div>
                          <small
                            className="text-muted d-block"
                            style={{
                              fontWeight: "normal",
                              fontSize: "0.75rem",
                            }}
                          >
                            {f.help}
                          </small>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {activeBreads.map((bread) => {
                      const groupLimits = getGroupLimits(bread);
                      return (
                        <tr key={bread.id}>
                          <td className="fw-bold align-middle">
                            <div className="d-flex align-items-center">
                              {bread.picture && (
                                <img
                                  src={bread.picture}
                                  alt={bread.name}
                                  className="me-2"
                                  style={{
                                    width: "32px",
                                    height: "32px",
                                    objectFit: "cover",
                                    borderRadius: "6px",
                                  }}
                                />
                              )}
                              <div>
                                {bread.name}
                                {groupLimits && (
                                  <small className="text-muted d-block fw-normal">
                                    Gruppe {bread.groupName}:{" "}
                                    {describeGroupLimits(groupLimits)}
                                  </small>
                                )}
                              </div>
                            </div>
                          </td>
                          {FIELDS.map((f) => (
                            <td key={f.key} className="p-1">
                              <input
                                type="text"
                                className={`form-control form-control-sm text-center ${specifics[bread.id!]?.[f.key] ? "text-bakery-highlight fw-bold" : "text-bakery-muted"}`}
                                value={specifics[bread.id!]?.[f.key] || ""}
                                onChange={(e) =>
                                  handleCellChange(
                                    bread.id!,
                                    f.key,
                                    e.target.value,
                                  )
                                }
                                placeholder={getPlaceholder(bread, f.key)}
                                style={{
                                  minWidth: "60px",
                                  fontSize: "14px",
                                }}
                              />
                            </td>
                          ))}
                        </tr>
                      );
                    })}
                  </tbody>
                </Table>
              </div>
            </div>
          )}
        </Modal.Body>

        <Modal.Footer>
          <TapirButton
            variant="secondary"
            text="Abbrechen"
            onClick={() => setShow(false)}
            disabled={saving}
          />
          <TapirButton
            variant=""
            className="dark-brown-button"
            text="Speichern & Schließen"
            icon="save"
            onClick={handleSaveAndClose}
            loading={saving}
            disabled={loading || loadFailed}
          />
        </Modal.Footer>
      </Modal>
    </>
  );
};
