import React, { useEffect, useState } from "react";
import { Modal } from "react-bootstrap";
import { BakeryApi } from "../../../api-client";
import type { BreadList } from "../../../api-client/models";
import { useApi } from "../../../hooks/useApi";
import { handleRequestError } from "../../../utils/handleRequestError";
import "../../styles/bakery_styles.css";
import {
  ContentsByBreadId,
  getBreadLabels,
  indexLabelsById,
  LabelsById,
} from "../../utils/breadDetails";
import { BakerySpinner } from "../BakerySpinner";
import { SingleBreadCard } from "../cards";

interface BreadSelectionModalProps {
  contentsMap: ContentsByBreadId;
  pickupLocationId: string;
  pickupLocationName: string;
  selectedWeek: number;
  selectedYear: number;
  // The slot being chosen for: its own choice does not count against the
  // limits, so a switch inside a full group is offered.
  deliveryId: string;
  currentBreadId?: string | null;
  onSelect: (breadId: string) => void;
  onClose: () => void;
}

export const BreadSelectionModal: React.FC<BreadSelectionModalProps> = ({
  contentsMap,
  pickupLocationId,
  pickupLocationName,
  selectedWeek,
  selectedYear,
  deliveryId,
  currentBreadId,
  onSelect,
  onClose,
}) => {
  const bakeryApi = useApi(BakeryApi);
  const [availableBreads, setAvailableBreads] = useState<BreadList[]>([]);
  const [labelsMap, setLabelsMap] = useState<LabelsById>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, [pickupLocationId, selectedWeek, selectedYear, deliveryId]);

  const loadData = () => {
    setLoading(true);
    Promise.all([
      bakeryApi.bakeryBreadsListList({
        isActive: true,
        pickupLocationId,
        year: selectedYear,
        week: selectedWeek,
        deliveryId,
      }),
      bakeryApi.bakeryLabelsList(),
    ])
      .then(([breadsWithCapacity, labels]) => {
        setLabelsMap(indexLabelsById(labels));
        setAvailableBreads(breadsWithCapacity);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden der Brote");
        setAvailableBreads([]);
      })
      .finally(() => {
        setLoading(false);
      });
  };

  return (
    <Modal show onHide={onClose} size="xl" scrollable centered>
      <Modal.Header closeButton className="header-darkbrown-on-sahara">
        <Modal.Title>Brot auswählen für {pickupLocationName}</Modal.Title>
      </Modal.Header>

      <Modal.Body className="modal-body-bakery">
        {loading ? (
          <div className="text-center py-5">
            <BakerySpinner className="spinner-bakery" />
            <p className="mt-2 text-muted">Lade verfügbare Brote...</p>
          </div>
        ) : (
          <>
            <div className="alert alert-info mb-4">
              <strong>
                KW {selectedWeek}/{selectedYear}
              </strong>{" "}
              - Station: {pickupLocationName}
              <br />
              <small>
                {availableBreads.length} Brotsorte
                {availableBreads.length !== 1 ? "n" : ""} verfügbar
              </small>
            </div>

            {availableBreads.length === 0 ? (
              <div className="alert alert-warning">
                <strong>Keine Brote verfügbar</strong>
                <p className="mb-0">
                  Für diese Abholstation und Woche sind noch keine Brote mit
                  verfügbarer Kapazität vorhanden.
                </p>
              </div>
            ) : (
              <div className="d-flex flex-wrap gap-3">
                {availableBreads.map((bread) => {
                  const contents = contentsMap[bread.id!] || [];
                  const breadLabels = getBreadLabels(bread, labelsMap);
                  const isSelected = bread.id === currentBreadId;

                  return (
                    <SingleBreadCard
                      key={bread.id}
                      bread={bread}
                      contents={contents}
                      labels={breadLabels}
                      isSelected={isSelected}
                      onClick={() => onSelect(bread.id!)}
                      showAvailability={true}
                    />
                  );
                })}
              </div>
            )}
          </>
        )}
      </Modal.Body>
    </Modal>
  );
};
