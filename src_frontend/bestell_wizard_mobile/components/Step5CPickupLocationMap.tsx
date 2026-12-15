import L from "leaflet";
import "leaflet/dist/leaflet.css";
import React, { useEffect } from "react";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import { MapRef } from "react-leaflet/MapContainer";
import { PublicPickupLocation, PublicProductType } from "../../api-client";
import { BestellWizardSettings } from "../../bestell_wizard/types/BestellWizardSettings.ts";
import { ShoppingCart } from "../../bestell_wizard/types/ShoppingCart.ts";
import { buildFilteredShoppingCart } from "../../bestell_wizard/utils/buildFilteredShoppingCart.ts";
import { formatOpeningTimes } from "../../bestell_wizard/utils/formatOpeningTimes.ts";
import { isAtLeastOneProductOrdered } from "../../bestell_wizard/utils/isAtLeastOneProductOrdered.ts";
import TapirButton from "../../components/TapirButton.tsx";
import formatAddress from "../../utils/formatAddress.ts";
import { getPickupLocationLatLng } from "../../utils/getPickupLocationLatLng.ts";
import { buildDeliveryChargeBadge } from "../utils/buildDeliveryChargeBadge.tsx";
import { BUTTON_VARIANT } from "../../components/mobile_wizard/utils/BUTTON_VARIANT.ts";
import { getFirstDelivery } from "../utils/getFirstDelivery.ts";
import { wouldTheOrderFitTheProductCapacities } from "../utils/wouldTheOrderFitTheProductCapacities.ts";
import "./map.css";

interface Step5CPickupLocationMapProps {
  pickupLocations: PublicPickupLocation[];
  selectedPickupLocations: PublicPickupLocation[];
  setSelectedPickupLocations: (locations: PublicPickupLocation[]) => void;
  stepIsActive: boolean;
  tabIsActive: boolean;
  mapRef: MapRef;
  setMapRef: (mr: MapRef) => void;
  pickupLocationsWithCapacityFull: Set<PublicPickupLocation>;
  firstDeliveryDatesByPickupLocationAndProductType: {
    [key: string]: { [key: string]: string };
  };
  shoppingCart: ShoppingCart;
  productTypesInWaitingList: Set<PublicProductType>;
  productTypeIdsOverCapacity: string[];
  productIdsOverCapacity: string[];
  settings: BestellWizardSettings;
  changesDisabled: boolean;
}

const Step5CPickupLocationMap: React.FC<Step5CPickupLocationMapProps> = ({
  pickupLocations,
  selectedPickupLocations,
  setSelectedPickupLocations,
  stepIsActive,
  tabIsActive,
  mapRef,
  setMapRef,
  pickupLocationsWithCapacityFull,
  firstDeliveryDatesByPickupLocationAndProductType,
  shoppingCart,
  productTypesInWaitingList,
  productIdsOverCapacity,
  productTypeIdsOverCapacity,
  settings,
  changesDisabled,
}) => {
  const pickupLocationsOnMap = pickupLocations.filter(
    (pickupLocation) => getPickupLocationLatLng(pickupLocation) !== null,
  );

  useEffect(() => {
    if (tabIsActive && mapRef) {
      setTimeout(() => {
        mapRef.invalidateSize(true);
      }, 10);
    }
  }, [tabIsActive, mapRef]);

  useEffect(() => {
    if (stepIsActive && mapRef) {
      setTimeout(() => {
        mapRef.invalidateSize(true);
        setTimeout(() => {
          setMapBoundaries();
        }, 10);
      }, 10);
    }
  }, [stepIsActive, mapRef]);

  useEffect(() => {
    if (mapRef) {
      mapRef.closePopup();
    }
  }, [tabIsActive, stepIsActive, mapRef]);

  function setMapBoundaries() {
    if (!mapRef) {
      return;
    }

    const bounds = L.latLngBounds(
      pickupLocationsOnMap.map((pickupLocation) =>
        getPickupLocationLatLng(pickupLocation)!,
      ),
    );
    mapRef.fitBounds(bounds, { padding: [50, 50] });
  }

  function updateSelection(pickupLocation: PublicPickupLocation) {
    if (selectedPickupLocations.includes(pickupLocation)) {
      setSelectedPickupLocations(
        selectedPickupLocations.filter((pl) => pl !== pickupLocation),
      );
      if (mapRef) {
        setMapBoundaries();
        mapRef.closePopup();
      }
      return;
    }

    let newSelection = [...selectedPickupLocations];
    if (!pickupLocationsWithCapacityFull.has(pickupLocation)) {
      newSelection = newSelection.filter((pl) =>
        pickupLocationsWithCapacityFull.has(pl),
      );
    }
    newSelection.push(pickupLocation);
    setSelectedPickupLocations(newSelection);
  }

  function getMarkerIcon(pickupLocation: PublicPickupLocation) {
    if (selectedPickupLocations.includes(pickupLocation)) {
      return "marker-icon-green.png";
    }

    if (changesDisabled) {
      return "marker-icon-gray.png";
    }

    if (pickupLocationsWithCapacityFull.has(pickupLocation)) {
      return "marker-icon-red.png";
    }

    return "marker-icon.png";
  }

  function getPopupButtonText(pickupLocation: PublicPickupLocation) {
    if (
      !wouldTheOrderFitTheProductCapacities(
        shoppingCart,
        productTypeIdsOverCapacity,
        productIdsOverCapacity,
        settings,
      )
    ) {
      return selectedPickupLocations.includes(pickupLocation)
        ? "Als Wunsch eingetragen"
        : "Als Wunsch eintragen";
    }

    if (selectedPickupLocations.length === 0) {
      return "Auswählen";
    }

    if (pickupLocationsWithCapacityFull.has(pickupLocation)) {
      return selectedPickupLocations.includes(pickupLocation)
        ? "Als Wunsch eingetragen"
        : "Als Wunsch eintragen";
    }

    if (selectedPickupLocations.includes(pickupLocation)) {
      return "Ausgewählt";
    }

    if (pickupLocationsWithCapacityFull.has(selectedPickupLocations[0])) {
      return "Zum sofort einsteigen auswählen";
    }

    return "Auswählen";
  }

  if (pickupLocationsOnMap.length === 0) {
    return null;
  }

  return (
    <MapContainer
      center={getPickupLocationLatLng(pickupLocationsOnMap[0])!}
      zoom={13}
      scrollWheelZoom={true}
      ref={setMapRef}
      style={{ position: "absolute", top: 0, bottom: 0, right: 0, left: 0 }}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        referrerPolicy={"no-referrer-when-downgrade"}
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {pickupLocationsOnMap.map((pickupLocation) => (
        <Marker
          position={getPickupLocationLatLng(pickupLocation)!}
          icon={L.icon({
            iconUrl: "/static/subscriptions/" + getMarkerIcon(pickupLocation),
            shadowUrl: "/static/subscriptions/marker-shadow.png",
            iconAnchor: [13, 35],
            popupAnchor: [0, -33],
          })}
          key={pickupLocation.id}
        >
          <Popup>
            <div
              className={
                "d-flex flex-column gap-2 align-items-center text-center"
              }
            >
              <strong>{pickupLocation.name}</strong>
              {buildDeliveryChargeBadge(pickupLocation)}
              {pickupLocationsWithCapacityFull.has(pickupLocation) ? (
                <span className={"text-danger"}>Voll - nur Warteliste</span>
              ) : (
                <span className={"text-success"}>
                  {isAtLeastOneProductOrdered(
                    buildFilteredShoppingCart(
                      shoppingCart,
                      false,
                      productTypesInWaitingList,
                    ),
                  )
                    ? getFirstDelivery(
                        pickupLocation.id,
                        firstDeliveryDatesByPickupLocationAndProductType,
                      )
                    : "Kapazität frei"}
                </span>
              )}
              <div>
                {formatAddress(
                  pickupLocation.street,
                  pickupLocation.street2,
                  pickupLocation.postcode,
                  pickupLocation.city,
                )}
              </div>
              <div>{formatOpeningTimes(pickupLocation)}</div>
              {!changesDisabled && (
                <TapirButton
                  size={"sm"}
                  text={getPopupButtonText(pickupLocation)}
                  icon={
                    selectedPickupLocations.includes(pickupLocation)
                      ? "select_check_box"
                      : "check_box_outline_blank"
                  }
                  variant={BUTTON_VARIANT}
                  onClick={() => updateSelection(pickupLocation)}
                  disabled={changesDisabled}
                />
              )}
            </div>
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
};

export default Step5CPickupLocationMap;
