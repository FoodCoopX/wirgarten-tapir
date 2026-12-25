import React, { useEffect, useState } from "react";
import { Form } from "react-bootstrap";
import { BakeryApi } from "../../../api-client";
import type { SolverSettings } from "../../../api-client/models";
import TapirButton from "../../../components/TapirButton";
import { useApi } from "../../../hooks/useApi";
import { handleRequestError } from "../../../utils/handleRequestError";
import { BakerySpinner } from "../BakerySpinner";

interface SolverSettingsCardProps {
  settings: SolverSettings | null;
  onSaved: (settings: SolverSettings) => void;
}

// How the solver shares the breads out over the pickup locations. Saved for
// every following run, see SolverSettingsService.
export const SolverSettingsCard: React.FC<SolverSettingsCardProps> = ({
  settings,
  onSaved,
}) => {
  const bakeryApi = useApi(BakeryApi);
  const [extrapolate, setExtrapolate] = useState(false);
  const [thresholdPercent, setThresholdPercent] = useState(33);
  const [evenWeight, setEvenWeight] = useState(0);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!settings) return;
    setExtrapolate(settings.extrapolatePreferences);
    setThresholdPercent(settings.extrapolationThresholdPercent);
    setEvenWeight(settings.evenDistributionWeight);
  }, [settings]);

  const changed =
    settings !== null &&
    (extrapolate !== settings.extrapolatePreferences ||
      thresholdPercent !== settings.extrapolationThresholdPercent ||
      evenWeight !== settings.evenDistributionWeight);
  const thresholdValid =
    Number.isInteger(thresholdPercent) &&
    thresholdPercent >= 0 &&
    thresholdPercent <= 100;

  const save = () => {
    setSaving(true);
    setSaved(false);
    bakeryApi
      .bakeryApiBakerySolverSettingsUpdate({
        solverSettingsRequest: {
          extrapolatePreferences: extrapolate,
          extrapolationThresholdPercent: thresholdPercent,
          evenDistributionWeight: evenWeight,
        },
      })
      .then((result) => {
        onSaved(result);
        setSaved(true);
      })
      .catch((error) =>
        handleRequestError(error, "Fehler beim Speichern der Einstellungen"),
      )
      .finally(() => setSaving(false));
  };

  return (
    <div className="card shadow-sm">
      <div className="card-header header-darkbrown-on-sahara">
        <h5 className="mb-0">Verteilung beim Berechnen des Backplans</h5>
      </div>
      <div className="card-body small">
        {settings === null ? (
          <BakerySpinner className="spinner-border-sm spinner-bakery-primary" />
        ) : (
          <div className="row g-4 align-items-start">
            <div className="col-md-5">
              <Form.Check
                type="switch"
                id="solver-extrapolate-preferences"
                label="Präferenzen extrapolieren"
                checked={extrapolate}
                onChange={(e) => setExtrapolate(e.target.checked)}
              />
              <div className="text-muted mb-2">
                Mitglieder ohne Lieblingsbrote bekommen angenommene, im
                Verhältnis der Lieblingsbrote an ihrem Abholort. Echte
                Lieblingsbrote haben Vorrang.
              </div>
              <Form.Group
                controlId="solver-extrapolation-threshold"
                className="d-flex align-items-center gap-2"
              >
                <Form.Label className="mb-0">
                  Nur an Abholorten, an denen mindestens
                </Form.Label>
                <Form.Control
                  type="number"
                  min={0}
                  max={100}
                  step={1}
                  style={{ width: "5em" }}
                  value={thresholdPercent}
                  disabled={!extrapolate}
                  isInvalid={!thresholdValid}
                  onChange={(e) => setThresholdPercent(Number(e.target.value))}
                />
                <span>% der Mitglieder Lieblingsbrote angegeben haben</span>
              </Form.Group>
            </div>
            <div className="col-md-5">
              <Form.Label htmlFor="solver-even-distribution-weight">
                Gleichmäßige Verteilung bevorzugen:{" "}
                <strong>{evenWeight}</strong>
              </Form.Label>
              <Form.Range
                id="solver-even-distribution-weight"
                min={0}
                max={100}
                step={1}
                value={evenWeight}
                onChange={(e) => setEvenWeight(Number(e.target.value))}
              />
              <div className="d-flex justify-content-between text-muted">
                <span>0: nur nach Lieblingsbroten</span>
                <span>100: im Verhältnis der Gesamtmengen</span>
              </div>
              <div className="text-muted mt-1">
                Bei 100 bekommt jeder Abholort die Brote möglichst im Verhältnis
                der Gesamtmengen (60, 40 und 20 Stück: überall 3 : 2 : 1);
                Lieblingsbrote verschieben das nur leicht. Welche Brote gebacken
                werden, ändert die Einstellung nicht.
              </div>
            </div>
            <div className="col-md-2 d-flex flex-column align-items-start gap-1">
              <TapirButton
                variant=""
                className="dark-brown-button"
                text="Speichern"
                icon="save"
                onClick={save}
                disabled={!changed || !thresholdValid || saving}
                loading={saving}
                size="sm"
              />
              {changed && (
                <span className="text-danger">
                  Noch nicht gespeichert, gilt nicht für die Berechnung.
                </span>
              )}
              {saved && !changed && (
                <span className="text-muted">
                  Gilt ab der nächsten Berechnung.
                </span>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
