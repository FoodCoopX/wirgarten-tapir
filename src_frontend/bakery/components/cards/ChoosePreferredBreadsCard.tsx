import React, { useEffect, useState } from "react";
import { Star, StarFill } from "react-bootstrap-icons";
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
import { PreferredBreadsModal } from "../modals/PreferredBreadsModal";
import { CompactBreadCard } from "./CompactBreadCard";

interface ChoosePreferredBreadsCardProps {
  memberId: string;
}

export const ChoosePreferredBreadsCard: React.FC<
  ChoosePreferredBreadsCardProps
> = ({ memberId }) => {
  const bakeryApi = useApi(BakeryApi);

  const [allBreads, setAllBreads] = useState<BreadList[]>([]);
  const [preferredBreadIds, setPreferredBreadIds] = useState<Set<string>>(
    new Set(),
  );
  const [contentsMap, setContentsMap] = useState<ContentsByBreadId>({});
  const [labelsMap, setLabelsMap] = useState<LabelsById>({});
  const [loading, setLoading] = useState(true);
  const [isModalOpen, setIsModalOpen] = useState(false);

  useEffect(() => {
    loadData();
  }, [memberId]);

  const loadData = () => {
    setLoading(true);
    bakeryApi
      .bakeryBreadsListList({ isActive: true })
      .then((breadsData) => {
        setAllBreads(breadsData);
        return Promise.all([
          bakeryApi.bakeryLabelsList(),
          bakeryApi.bakeryPreferredBreadsList({ memberId }),
          breadsData,
        ] as const);
      })
      .then(([labels, preferredData, breadsData]) => {
        setLabelsMap(indexLabelsById(labels));
        setContentsMap(indexContentsByBreadId(breadsData));

        if (preferredData.length > 0 && preferredData[0].breads) {
          setPreferredBreadIds(new Set(preferredData[0].breads));
        }
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden der Lieblingsbrote");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  const handleModalClose = () => {
    setIsModalOpen(false);
    loadData();
  };

  const preferredBreads = allBreads.filter((bread) =>
    preferredBreadIds.has(bread.id!),
  );

  return (
    <>
      <div className="card">
        <div
          className="card-header header-darkbrown-on-sahara border-bakery-primary"
          style={{ borderBottom: "1px solid var(--bakery-primary)" }}
        >
          <div className="d-flex justify-content-between align-items-center">
            <h5 className="mb-0 text-bakery-primary-darker">
              <StarFill size={20} className="me-2 icon-bakery-gold" />
              Deine Lieblingsbrote
            </h5>

            <TapirButton
              variant=""
              className="dark-brown-button"
              size="sm"
              icon="star"
              text={preferredBreads.length > 0 ? "Bearbeiten" : "Auswählen"}
              onClick={() => setIsModalOpen(true)}
              disabled={loading}
            />
          </div>
        </div>

        <div className="card-body">
          {loading ? (
            <div className="text-center py-4">
              <BakerySpinner className="spinner-bakery-primary" />
            </div>
          ) : preferredBreads.length === 0 ? (
            <div className="text-center py-4">
              <Star
                size={48}
                className="mb-3 icon-bakery-primary"
                style={{ opacity: 0.3 }}
              />
              <p className="text-muted mb-0">
                Du hast noch keine Lieblingsbrote ausgewählt.
              </p>
              <p className="text-muted small">
                Klicke auf "Auswählen", um deine Favoriten festzulegen.
              </p>
            </div>
          ) : (
            <div className="row g-3">
              {preferredBreads.map((bread) => {
                const breadLabels = getBreadLabels(bread, labelsMap);
                const contents = contentsMap[bread.id!] || [];

                return (
                  <div
                    key={bread.id}
                    className="col-12 col-md-6 col-lg-4 d-flex"
                  >
                    <CompactBreadCard
                      bread={bread}
                      contents={contents}
                      labels={breadLabels}
                      showActions={false}
                    />
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {preferredBreads.length > 0 && (
          <div className="card-footer text-muted card-footer-bakery-cream"></div>
        )}
      </div>

      <PreferredBreadsModal
        isOpen={isModalOpen}
        onClose={handleModalClose}
        memberId={memberId}
      />
    </>
  );
};
