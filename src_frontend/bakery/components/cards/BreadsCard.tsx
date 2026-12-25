import React, { useEffect, useRef, useState } from "react";
import {
  Camera,
  EggFried,
  ListUl,
  Pencil,
  Search,
  Tag,
  XLg,
} from "react-bootstrap-icons";
import { BakeryApi } from "../../../api-client";
import type { BreadList, BreadListRequest } from "../../../api-client/models";
import ConfirmModal from "../../../components/ConfirmModal";
import TapirButton from "../../../components/TapirButton";
import { useApi } from "../../../hooks/useApi";
import { handleRequestError } from "../../../utils/handleRequestError";
import "../../styles/bakery_styles.css";
import { shrinkBreadPicture } from "../../utils/shrinkBreadPicture";
import { BakerySpinner } from "../BakerySpinner";
import { BreadContentsModal } from "../modals/BreadContentsModal";
import { BreadModal } from "../modals/BreadModal";
import { LabelsModal } from "../modals/LabelsModal";

interface BreadsCardProps {
  groupsVersion: number;
  onBreadsChanged: () => void;
}

export const BreadsCard: React.FC<BreadsCardProps> = ({
  groupsVersion,
  onBreadsChanged,
}) => {
  const bakeryApi = useApi(BakeryApi);
  const [breads, setBreads] = useState<BreadList[]>([]);
  const [loading, setLoading] = useState(true);
  const [showBreadModal, setShowBreadModal] = useState(false);
  const [showContentsModal, setShowContentsModal] = useState(false);
  const [showLabelsModal, setShowLabelsModal] = useState(false);
  const [editingBread, setEditingBread] = useState<BreadList | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const fileInputRefs = useRef<{ [key: string]: HTMLInputElement | null }>({});
  const [showOnlyActive, setShowOnlyActive] = useState(true);
  // Waits for a confirmation because it would clear members' choices.
  const [deactivation, setDeactivation] = useState<{
    bread: BreadListRequest;
    choiceCount: number;
  } | null>(null);

  useEffect(() => {
    loadBreads();
  }, [groupsVersion]);

  const loadBreads = () => {
    setLoading(true);
    bakeryApi
      .bakeryBreadsListList({})
      .then((data) => {
        setBreads(data);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden der Brote");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  const filteredBreads = breads.filter((bread) => {
    const matchesSearch = bread.name
      .toLowerCase()
      .includes(searchTerm.toLowerCase());
    const matchesActive = showOnlyActive ? bread.isActive !== false : true;
    return matchesSearch && matchesActive;
  });

  const handleCreate = () => {
    setEditingBread(null);
    setShowBreadModal(true);
  };

  const handleEdit = (bread: BreadList) => {
    setEditingBread(bread);
    setShowBreadModal(true);
  };

  const handleManageContents = (bread: BreadList) => {
    setEditingBread(bread);
    setShowContentsModal(true);
  };

  const handleManageLabels = (bread: BreadList) => {
    setEditingBread(bread);
    setShowLabelsModal(true);
  };

  const handleImageClick = (breadId: string) => {
    fileInputRefs.current[breadId]?.click();
  };

  const handleImageUpload = async (breadId: string, file: File) => {
    const picture = await shrinkBreadPicture(file);
    const formData = new FormData();
    formData.append("picture", picture);

    bakeryApi
      .bakeryBreadsListPartialUpdateRaw(
        {
          id: breadId,
          patchedBreadListRequest: {},
        },
        // Drops the generated JSON Content-Type so the browser sets the multipart boundary.
        { body: formData, headers: {} },
      )
      .then(() => {
        loadBreads();
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Hochladen des Bildes");
      });
  };

  const handleSaveBread = (bread: BreadListRequest) => {
    const isDeactivated =
      editingBread && editingBread.isActive !== false && !bread.isActive;
    if (!isDeactivated) {
      saveBread(bread);
      return;
    }

    bakeryApi
      .bakeryBreadsListUpcomingChoicesRetrieve({ id: editingBread.id! })
      .then(({ count }) => {
        if (count > 0) {
          setDeactivation({ bread, choiceCount: count });
        } else {
          saveBread(bread);
        }
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Prüfen der Bestellungen");
      });
  };

  const saveBread = (bread: BreadListRequest) => {
    const promise = editingBread
      ? bakeryApi.bakeryBreadsListPartialUpdate({
          id: editingBread.id!,
          patchedBreadListRequest: bread,
        })
      : bakeryApi.bakeryBreadsListCreate({
          breadListRequest: bread,
        });

    promise
      .then(() => {
        loadBreads();
        onBreadsChanged();
        setShowBreadModal(false);
        setEditingBread(null);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Speichern des Brots");
      });
  };

  return (
    <>
      <div className="card h-100 shadow-sm">
        <div className="card-header border-0 header-darkbrown-on-sahara">
          <div className="d-flex justify-content-between align-items-center gap-2">
            <h5 className="mb-0">Brote</h5>
            <div
              className="input-group input-group-sm mx-3"
              style={{ maxWidth: "300px" }}
            >
              <span className="input-group-text bg-white border-end-0">
                <Search size={14} className="icon-bakery-primary-darker" />
              </span>
              <input
                type="text"
                className="form-control border-start-0"
                placeholder="Brot suchen..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
              {searchTerm && (
                <button
                  className="btn btn-sm icon-bakery-primary-darker"
                  type="button"
                  onClick={() => setSearchTerm("")}
                >
                  <XLg size={14} />
                </button>
              )}
            </div>
            <div className="form-check form-check-sm mb-0">
              <input
                className="form-check-input checkbox-bakery"
                type="checkbox"
                id="showOnlyActive"
                checked={showOnlyActive}
                onChange={(e) => setShowOnlyActive(e.target.checked)}
              />
              <label
                className="form-check-label"
                htmlFor="showOnlyActive"
                style={{ fontSize: "0.875rem", whiteSpace: "nowrap" }}
              >
                nur aktive
              </label>
            </div>
            <TapirButton
              variant=""
              className="dark-brown-button"
              size="sm"
              icon="add"
              text="neu"
              onClick={handleCreate}
              style={{ paddingTop: 0, paddingBottom: 0 }}
            />
          </div>
        </div>

        <div className="card-body card-body-bakery">
          {loading ? (
            <div className="text-center py-4">
              <BakerySpinner className="spinner-bakery" />
            </div>
          ) : filteredBreads.length === 0 ? (
            <div className="text-center py-4 text-muted">
              {searchTerm ? (
                <>
                  <p>Keine Brote gefunden für "{searchTerm}".</p>
                  <TapirButton
                    variant="outline-secondary"
                    size="sm"
                    text="Filter zurücksetzen"
                    onClick={() => setSearchTerm("")}
                  />
                </>
              ) : (
                <>
                  <p>Noch keine Brote vorhanden.</p>
                  <TapirButton
                    variant="outline-secondary"
                    size="sm"
                    text="Erstes Brot hinzufügen"
                    onClick={handleCreate}
                  />
                </>
              )}
            </div>
          ) : (
            <div className="list-group list-group-flush">
              {filteredBreads.map((bread) => (
                <div
                  key={bread.id}
                  className="list-group-item px-0 d-flex justify-content-between align-items-start border-0 list-item-transparent"
                >
                  <div className="d-flex gap-3 flex-grow-1">
                    <button
                      type="button"
                      className="bread-list-image"
                      onClick={() => handleImageClick(bread.id!)}
                      title="Bild ändern"
                      aria-label="Bild ändern"
                    >
                      {bread.picture ? (
                        <img src={bread.picture} alt={bread.name} />
                      ) : (
                        <span className="bread-list-placeholder">
                          <EggFried
                            size={28}
                            className="icon-bakery-primary-darker"
                          />
                        </span>
                      )}
                      <span
                        className="bread-image-overlay"
                        style={{
                          position: "absolute",
                          top: 0,
                          left: 0,
                          right: 0,
                          bottom: 0,
                          backgroundColor: "rgba(0,0,0,0)",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          transition: "background-color 0.2s",
                        }}
                        onMouseEnter={(e) => {
                          e.currentTarget.style.backgroundColor =
                            "rgba(0,0,0,0.5)";
                          const icon = e.currentTarget.querySelector(
                            ".camera-icon",
                          ) as HTMLElement;
                          if (icon) icon.style.opacity = "1";
                        }}
                        onMouseLeave={(e) => {
                          e.currentTarget.style.backgroundColor =
                            "rgba(0,0,0,0)";
                          const icon = e.currentTarget.querySelector(
                            ".camera-icon",
                          ) as HTMLElement;
                          if (icon) icon.style.opacity = "0";
                        }}
                      >
                        <Camera
                          size={22}
                          className="camera-icon"
                          style={{
                            color: "white",
                            opacity: 0,
                            transition: "opacity 0.2s",
                          }}
                        />
                      </span>
                    </button>
                    <input
                      type="file"
                      accept="image/*"
                      style={{ display: "none" }}
                      ref={(el) => {
                        if (el) {
                          fileInputRefs.current[bread.id!] = el;
                        }
                      }}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) {
                          void handleImageUpload(bread.id!, file);
                        }
                      }}
                    />

                    <div className="flex-grow-1">
                      <div className="d-flex align-items-center gap-2 mb-1">
                        <h6 className="mb-0">{bread.name}</h6>
                        {!bread.isActive && (
                          <span className="badge bg-secondary">inaktiv</span>
                        )}
                        {bread.groupName && (
                          <span
                            className="badge badge-bakery-brown"
                            title="Gruppe"
                          >
                            {bread.groupName}
                          </span>
                        )}
                      </div>
                      <small className="text-muted d-block mb-1">
                        {Number(bread.weight).toFixed(0)} g
                      </small>

                      {bread.description && (
                        <p className="mb-0 small text-muted">
                          {bread.description}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="btn-group btn-group-sm ms-2">
                    <button
                      className="btn btn-outline-secondary border-0 icon-bakery-muted"
                      title="Bearbeiten"
                      onClick={() => handleEdit(bread)}
                    >
                      <Pencil size={16} />
                    </button>
                    <button
                      className="btn border-0 icon-bakery-primary-darker"
                      title="Inhaltsstoffe verwalten"
                      onClick={() => handleManageContents(bread)}
                    >
                      <ListUl size={16} />
                    </button>
                    <button
                      className="btn border-0 icon-bakery-ingredients"
                      title="Labels verwalten"
                      onClick={() => handleManageLabels(bread)}
                    >
                      <Tag size={16} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card-footer border-0 text-muted card-footer-bakery">
          <small>
            {searchTerm
              ? `${filteredBreads.length} von ${breads.length} Brot${breads.length !== 1 ? "en" : ""}`
              : `${breads.length} Brot${breads.length !== 1 ? "e" : ""}`}
          </small>
        </div>
      </div>

      {showBreadModal && (
        <BreadModal
          bread={editingBread}
          onSave={handleSaveBread}
          onClose={() => {
            setShowBreadModal(false);
            setEditingBread(null);
          }}
        />
      )}

      <ConfirmModal
        open={deactivation !== null}
        title="Brot deaktivieren?"
        message={
          deactivation && (
            <>
              <p>
                {deactivation.choiceCount === 1
                  ? "Eine kommende Bestellung"
                  : `${deactivation.choiceCount} kommende Bestellungen`}{" "}
                von „{deactivation.bread.name}“{" "}
                {deactivation.choiceCount === 1 ? "wird" : "werden"}{" "}
                zurückgesetzt.
              </p>
              <p className="mb-0">
                Vor Ablauf der Frist können die Mitglieder ein anderes Brot
                wählen. Sonst bekommen sie ein Brot aus der Verteilung.
              </p>
            </>
          )
        }
        confirmButtonText="Deaktivieren"
        confirmButtonVariant="primary"
        confirmButtonIcon="block"
        onConfirm={() => {
          if (deactivation) saveBread(deactivation.bread);
          setDeactivation(null);
        }}
        onCancel={() => setDeactivation(null)}
      />

      {showContentsModal && editingBread && (
        <BreadContentsModal
          bread={editingBread}
          onClose={() => {
            setShowContentsModal(false);
            setEditingBread(null);
          }}
        />
      )}

      {showLabelsModal && editingBread && (
        <LabelsModal
          bread={editingBread}
          onClose={() => {
            setShowLabelsModal(false);
            setEditingBread(null);
          }}
          onUpdate={() => loadBreads()}
        />
      )}
    </>
  );
};
