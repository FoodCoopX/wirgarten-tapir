import React, { useEffect, useState } from "react";
import { Modal } from "react-bootstrap";
import { InfoCircle, StarFill } from "react-bootstrap-icons";
import { BakeryApi } from "../../../api-client";
import type { BreadList } from "../../../api-client/models";
import TapirButton from "../../../components/TapirButton";
import { useApi } from "../../../hooks/useApi";
import { handleRequestError } from "../../../utils/handleRequestError";
import "../../styles/bakery_styles.css";
import {
  ContentsByBreadId,
  getBreadLabels,
  indexContentsByBreadId,
  indexLabelsById,
  LabelsById,
} from "../../utils/breadDetails";
import { BakerySpinner } from "../BakerySpinner";
import { SingleBreadCard } from "../cards";

interface PreferredBreadsModalProps {
  isOpen: boolean;
  onClose: () => void;
  memberId: string;
}

// Mirrors MAX_PREFERRED_BREADS in tapir/bakery/utils.py; the API answers 400
// above its own limit.
const MAX_PREFERRED_BREADS = 3;

export const PreferredBreadsModal: React.FC<PreferredBreadsModalProps> = ({
  isOpen,
  onClose,
  memberId,
}) => {
  const bakeryApi = useApi(BakeryApi);

  const [breads, setBreads] = useState<BreadList[]>([]);
  const [labelsMap, setLabelsMap] = useState<LabelsById>({});
  const [contentsMap, setContentsMap] = useState<ContentsByBreadId>({});
  const [selectedBreadIds, setSelectedBreadIds] = useState<Set<string>>(
    new Set(),
  );
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [limitReached, setLimitReached] = useState(false);

  useEffect(() => {
    if (isOpen) {
      loadData();
    }
  }, [isOpen, memberId]);

  const loadData = () => {
    setLimitReached(false);
    setSelectedBreadIds(new Set());
    setLoadFailed(false);
    setLoading(true);
    Promise.all([
      bakeryApi.bakeryBreadsListList({}),
      bakeryApi.bakeryPreferredBreadsList({ memberId }),
      bakeryApi.bakeryLabelsList(),
    ])
      .then(([breadsData, preferredData, labels]) => {
        setBreads(breadsData.filter((b) => b.isActive !== false));

        setLabelsMap(indexLabelsById(labels));
        setContentsMap(indexContentsByBreadId(breadsData));

        setSelectedBreadIds(new Set(preferredData[0]?.breads ?? []));
      })
      .catch((error) => {
        setLoadFailed(true);
        handleRequestError(error, "Fehler beim Laden der Brote");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  const toggleBread = (breadId: string) => {
    const newSelected = new Set(selectedBreadIds);

    if (newSelected.has(breadId)) {
      newSelected.delete(breadId);
      setLimitReached(false);
      setSelectedBreadIds(newSelected);
      return;
    }

    if (newSelected.size >= MAX_PREFERRED_BREADS) {
      setLimitReached(true);
      return;
    }

    newSelected.add(breadId);
    setLimitReached(false);
    setSelectedBreadIds(newSelected);
  };
  const handleSave = () => {
    setSaving(true);
    bakeryApi
      .bakeryPreferredBreadsBulkUpdateCreate({
        id: memberId,
        preferredBreadsBulkUpdateRequest: {
          breads: Array.from(selectedBreadIds),
        },
      })
      .then(() => {
        onClose();
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Speichern der Lieblingsbrote");
      })
      .finally(() => {
        setSaving(false);
      });
  };

  return (
    <Modal show={isOpen} onHide={onClose} size="xl" scrollable>
      <Modal.Header closeButton className="header-white-on-middle-brown">
        <Modal.Title>
          <h5 className="mb-0">
            <StarFill size={20} className="me-2" />
            Lieblingsbrote auswählen
          </h5>
        </Modal.Title>
      </Modal.Header>

      <Modal.Body className="p-4">
        {loading ? (
          <div className="text-center py-5">
            <BakerySpinner className="spinner-bakery-primary" />
            <p className="mt-2 text-muted">Lade Brote...</p>
          </div>
        ) : loadFailed ? (
          <div className="alert alert-danger mb-0" role="alert">
            Die Lieblingsbrote konnten nicht geladen werden. Bitte schließe das
            Fenster und versuche es erneut.
          </div>
        ) : breads.length === 0 ? (
          <div
            className="alert alert-info d-flex align-items-center"
            role="alert"
          >
            <InfoCircle size={20} className="me-2" />
            Keine Brote verfügbar.
          </div>
        ) : (
          <>
            <div
              className="alert alert-light d-flex align-items-start mb-4"
              role="alert"
            >
              <InfoCircle
                size={20}
                className="me-2 mt-1 icon-bakery-primary-darker"
                style={{ color: "var(--bakery-brown-medium)" }}
              />
              <div>
                <strong>
                  Wähle bis zu {MAX_PREFERRED_BREADS} Lieblingsbrote aus
                </strong>
                <p className="mb-0 small text-muted">
                  Wir versuchen die Abhol-Orte so mit möglichst vielen
                  Lieblingsbroten zu bestücken.
                </p>
              </div>
            </div>

            <div className="d-flex flex-wrap gap-3">
              {breads.map((bread) => {
                const isSelected = selectedBreadIds.has(bread.id!);
                const breadLabels = getBreadLabels(bread, labelsMap);

                const breadContents = contentsMap[bread.id!] || [];

                return (
                  <SingleBreadCard
                    key={bread.id}
                    bread={bread}
                    contents={breadContents}
                    labels={breadLabels}
                    isPreferred={isSelected}
                    onClick={() => toggleBread(bread.id!)}
                    footerText={isSelected ? "Lieblingsbrot" : "Auswählen"}
                  />
                );
              })}
            </div>
          </>
        )}
      </Modal.Body>

      <Modal.Footer>
        <div className="me-auto small">
          <span className="text-muted">
            {selectedBreadIds.size} / {MAX_PREFERRED_BREADS}{" "}
            {selectedBreadIds.size === 1 ? "Brot" : "Brote"} ausgewählt
          </span>
          {limitReached && (
            <div className="text-danger">
              Entferne zuerst ein Brot, um ein anderes auszuwählen.
            </div>
          )}
        </div>
        <TapirButton
          variant="secondary"
          text="Abbrechen"
          onClick={onClose}
          disabled={saving}
        />
        <TapirButton
          variant=""
          className="dark-brown-button"
          text="Speichern"
          icon="save"
          onClick={handleSave}
          loading={saving}
          disabled={loading || loadFailed}
        />
      </Modal.Footer>
    </Modal>
  );
};
