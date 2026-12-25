import dayjs from "dayjs";
import isoWeek from "dayjs/plugin/isoWeek";
import React, { useEffect, useRef, useState } from "react";
import { v4 as uuidv4 } from "uuid";
import { BakeryApi, ResponseError } from "../../../api-client";
import type { BreadDelivery, BreadList } from "../../../api-client/models";
import TapirButton from "../../../components/TapirButton";
import TapirToastContainer from "../../../components/TapirToastContainer";
import { useApi } from "../../../hooks/useApi";
import { JokerWording } from "../../../types/JokerWording";
import { ToastData } from "../../../types/ToastData";
import { addToast } from "../../../utils/addToast";
import { handleRequestError } from "../../../utils/handleRequestError";
import "../../styles/bakery_styles.css";
import {
  ContentsByBreadId,
  getBreadLabels,
  indexContentsByBreadId,
  indexLabelsById,
  LabelsById,
} from "../../utils/breadDetails";
import { currentIsoWeek, currentIsoYear } from "../../utils/weekdays";
import { BakerySpinner } from "../BakerySpinner";
import { BreadSelectionModal } from "../modals/BreadSelectionModal";
import { CompactBreadCard } from "./CompactBreadCard";
import { YearWeekSelectorCard } from "./YearWeekSelectorCard";

dayjs.extend(isoWeek);

interface ChooseBreadsCardProps {
  memberId: string;
  chooseStationPerBread: boolean;
  membersCanChooseBreadSorts: boolean;
  jokerWording: JokerWording;
}

const currentWeek = currentIsoWeek();
const currentYear = currentIsoYear();

export const ChooseBreadsCard: React.FC<ChooseBreadsCardProps> = ({
  chooseStationPerBread,
  membersCanChooseBreadSorts,
  memberId,
  jokerWording,
}) => {
  const bakeryApi = useApi(BakeryApi);

  const [breads, setBreads] = useState<BreadList[]>([]);
  const [contentsMap, setContentsMap] = useState<ContentsByBreadId>({});
  const [deliveries, setDeliveries] = useState<BreadDelivery[]>([]);
  const [labelsMap, setLabelsMap] = useState<LabelsById>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<string | null>(null);
  const [selectedWeek, setSelectedWeek] = useState(currentWeek);
  const [selectedYear, setSelectedYear] = useState(currentYear);
  const [modalOpen, setModalOpen] = useState<string | null>(null);
  const [modalRefreshKey, setModalRefreshKey] = useState(0);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  const selectionRef = useRef(`${memberId}/${selectedYear}/${selectedWeek}`);

  useEffect(() => {
    selectionRef.current = `${memberId}/${selectedYear}/${selectedWeek}`;
    loadData();
  }, [memberId, selectedWeek, selectedYear]);

  const firstDelivery = deliveries[0];
  const choosingDeadline = firstDelivery?.choosingDeadline ?? null;
  const isAfterBreadDeadline = firstDelivery
    ? !firstDelivery.canStillChoose
    : false;
  // Staff can choose for a member until the delivery day.
  const isStaffChoosingLate =
    !isAfterBreadDeadline &&
    choosingDeadline !== null &&
    dayjs().isAfter(dayjs(choosingDeadline), "day");
  const getDeadlineMessage = () => {
    if (!choosingDeadline) return "";
    const deadline = dayjs(choosingDeadline).format("DD.MM.YYYY");
    if (isAfterBreadDeadline) {
      return `Frist zur Auswahl für diese Woche abgelaufen (${deadline})`;
    }
    if (isStaffChoosingLate) {
      return `Die Frist für das Mitglied ist abgelaufen (${deadline}), die Verwaltung kann die Auswahl noch ändern.`;
    }
    return `Auswahl für diese Woche möglich bis ${deadline}`;
  };
  const breadDeadlineMessage = getDeadlineMessage();

  const loadData = () => {
    const requestedFor = `${memberId}/${selectedYear}/${selectedWeek}`;
    setDeliveries([]);
    setLoading(true);
    bakeryApi
      .bakeryBreadsListList({ isActive: true })
      .then((allBreads) => {
        setBreads(allBreads);
        return Promise.all([
          bakeryApi.bakeryLabelsList(),
          bakeryApi.bakeryBreadDeliveriesList({
            memberId,
            year: selectedYear,
            deliveryWeek: selectedWeek,
          }),
          allBreads,
        ] as const);
      })
      .then(([labels, breadDeliveries, allBreads]) => {
        if (selectionRef.current !== requestedFor) return;

        setLabelsMap(indexLabelsById(labels));
        setContentsMap(indexContentsByBreadId(allBreads));

        const sortedDeliveries = [...breadDeliveries].sort(
          (a, b) => (a.slotNumber || 0) - (b.slotNumber || 0),
        );
        setDeliveries(sortedDeliveries);
      })
      .catch((error) => {
        if (selectionRef.current !== requestedFor) return;
        handleRequestError(error, "Fehler beim Laden der Brotanteile");
      })
      .finally(() => {
        if (selectionRef.current !== requestedFor) return;
        setLoading(false);
      });
  };

  const showChoiceRefused = (message?: string) => {
    addToast(
      {
        title: "Brot konnte nicht gespeichert werden",
        message:
          message ||
          "Dieses Brot ist leider nicht mehr verfügbar. Bitte wähle ein anderes Brot.",
        variant: "danger",
        id: uuidv4(),
      },
      setToastDatas,
    );
  };

  const handleBreadSelected = (deliveryId: string, breadId: string) => {
    const delivery = deliveries.find((d) => d.id === deliveryId);
    if (!delivery?.pickupLocation) return;

    setSaving(deliveryId);
    bakeryApi
      .bakeryBreadDeliveriesPartialUpdate({
        id: deliveryId,
        patchedBreadDeliveryRequest: {
          bread: breadId,
        },
      })
      .then(() => {
        setModalOpen(null);
        loadData();
      })
      .catch((error) => {
        // The 400 body carries a member-facing message from the server.
        if (error instanceof ResponseError && error.response.status === 400) {
          error.response
            .json()
            .then((body: { error?: string }) => showChoiceRefused(body.error))
            .catch(() => showChoiceRefused());
          setModalRefreshKey((prev) => prev + 1);
        } else {
          handleRequestError(
            error,
            "Speichern des Brotes fehlgeschlagen",
            setToastDatas,
          );
        }
      })
      .finally(() => {
        setSaving(null);
      });
  };

  const handleRemoveBread = (deliveryId: string) => {
    setSaving(deliveryId);
    bakeryApi
      .bakeryBreadDeliveriesPartialUpdate({
        id: deliveryId,
        patchedBreadDeliveryRequest: {
          bread: null,
        },
      })
      .then(() => {
        loadData();
      })
      .catch((error) => {
        handleRequestError(error, "Löschen des Brotes fehlgeschlagen");
      })
      .finally(() => {
        setSaving(null);
      });
  };

  const getBreadDetails = (breadId: string | null) => {
    if (!breadId) return null;
    return breads.find((b) => b.id === breadId);
  };

  return (
    <div>
      <YearWeekSelectorCard
        selectedYear={selectedYear}
        selectedWeek={selectedWeek}
        onYearChange={setSelectedYear}
        onWeekChange={setSelectedWeek}
      />

      {loading ? (
        <div className="text-center py-4">
          <BakerySpinner className="spinner-bakery-primary" />
        </div>
      ) : deliveries.length === 0 ? (
        <p className="text-muted text-center py-4 mb-0">
          Für diese Woche sind keine Brotanteile eingetragen.
        </p>
      ) : (
        <div className="row g-3" style={{ marginTop: "0.5rem" }}>
          {deliveries.map((delivery, index) => {
            const isFirstSlot = index === 0;
            const activeBread = getBreadDetails(delivery.bread || null);
            // A bread deactivated since is no longer in the list.
            const selectedBread =
              activeBread ??
              (delivery.bread
                ? { name: delivery.breadName || "Unbekanntes Brot" }
                : null);
            const breadLabels = activeBread
              ? getBreadLabels(activeBread, labelsMap)
              : [];
            const contents = activeBread
              ? contentsMap[activeBread.id!] || []
              : [];

            return (
              <div key={delivery.id} className="col-12 col-md-6 col-lg-4">
                <div className="card h-100">
                  <div className="card-header header-white-on-middle-brown">
                    <h6 className="mb-0">Brotanteil {index + 1}</h6>
                  </div>
                  <div className="card-body">
                    {delivery.jokerTaken ? (
                      <div className="d-flex align-items-center justify-content-center p-4">
                        <span className="badge bg-secondary fs-6">
                          {jokerWording.singular} genommen
                        </span>
                      </div>
                    ) : (
                      <>
                        <hr />

                        {membersCanChooseBreadSorts && (
                          <div>
                            <strong className="mb-2 d-block">
                              Gewählte Brotsorte:
                            </strong>

                            {!delivery.pickupLocation ? (
                              <div className="alert alert-warning mt-2 mb-0 py-2">
                                <small>
                                  {isFirstSlot || chooseStationPerBread
                                    ? "⚠️ Bitte zuerst eine Abholstation auswählen"
                                    : "⚠️ Bitte eine Station bei Brotanteil 1 auswählen"}
                                </small>
                              </div>
                            ) : selectedBread ? (
                              <>
                                <CompactBreadCard
                                  bread={selectedBread}
                                  contents={contents}
                                  labels={breadLabels}
                                  onEdit={
                                    !isAfterBreadDeadline
                                      ? () => setModalOpen(delivery.id!)
                                      : undefined
                                  }
                                  onRemove={
                                    !isAfterBreadDeadline
                                      ? () => handleRemoveBread(delivery.id!)
                                      : undefined
                                  }
                                  disabled={
                                    saving === delivery.id ||
                                    isAfterBreadDeadline
                                  }
                                />
                                {isAfterBreadDeadline && (
                                  <div className="alert alert-danger mt-2 mb-0 py-1 px-2">
                                    <small>{breadDeadlineMessage}</small>
                                  </div>
                                )}
                                {!isAfterBreadDeadline &&
                                  breadDeadlineMessage && (
                                    <div className="alert alert-info mt-2 mb-0 py-1 px-2">
                                      <small>{breadDeadlineMessage}</small>
                                    </div>
                                  )}
                              </>
                            ) : (
                              <>
                                <div className="d-flex align-items-center justify-content-between p-3 border rounded bg-bakery-gray-light">
                                  <span className="text-muted">
                                    Noch nicht gewählt
                                  </span>
                                  <TapirButton
                                    variant=""
                                    className="dark-brown-button"
                                    size="sm"
                                    text="Auswählen"
                                    onClick={() => setModalOpen(delivery.id!)}
                                    disabled={
                                      !delivery.pickupLocation ||
                                      saving === delivery.id ||
                                      isAfterBreadDeadline
                                    }
                                  />
                                </div>
                                {isAfterBreadDeadline && (
                                  <div className="alert alert-danger mt-2 mb-0 py-1 px-2">
                                    <small>⚠️ {breadDeadlineMessage}</small>
                                  </div>
                                )}
                                {!isAfterBreadDeadline &&
                                  breadDeadlineMessage && (
                                    <div className="alert alert-info mt-2 mb-0 py-1 px-2">
                                      <small>ℹ️ {breadDeadlineMessage}</small>
                                    </div>
                                  )}
                              </>
                            )}
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </div>

                {modalOpen === delivery.id &&
                  delivery.pickupLocation &&
                  !isAfterBreadDeadline && (
                    <BreadSelectionModal
                      key={modalRefreshKey}
                      contentsMap={contentsMap}
                      pickupLocationId={delivery.pickupLocation}
                      pickupLocationName={delivery.pickupLocationName || ""}
                      selectedWeek={selectedWeek}
                      selectedYear={selectedYear}
                      deliveryId={delivery.id!}
                      currentBreadId={delivery.bread || null}
                      onSelect={(breadId) =>
                        handleBreadSelected(delivery.id!, breadId)
                      }
                      onClose={() => setModalOpen(null)}
                    />
                  )}
              </div>
            );
          })}
        </div>
      )}

      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </div>
  );
};
