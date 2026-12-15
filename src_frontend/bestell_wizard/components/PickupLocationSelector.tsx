import L from "leaflet";
import "leaflet/dist/leaflet.css";
import React, { useEffect, useState } from "react";
import { Col, ListGroup, ListGroupItem, Row, Spinner } from "react-bootstrap";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import { MapRef } from "react-leaflet/MapContainer";
import { PublicPickupLocation } from "../../api-client";
import formatAddress from "../../utils/formatAddress.ts";
import { getPickupLocationLatLng } from "../../utils/getPickupLocationLatLng.ts";
import "../map.css";
import { formatOpeningTimes } from "../utils/formatOpeningTimes.ts";

interface PickupLocationSelectorProps {
  pickupLocations: PublicPickupLocation[];
  selectedPickupLocations: PublicPickupLocation[];
  setSelectedPickupLocations: (locations: PublicPickupLocation[]) => void;
  pickupLocationsCapacityCheckLoading: boolean;
  pickupLocationsWithCapacityFull: Set<PublicPickupLocation>;
  waitingListLinkConfirmationModeEnabled: boolean;
  disabledLocationIds?: string[];
}

const PickupLocationSelector: React.FC<PickupLocationSelectorProps> = ({
  pickupLocations,
  selectedPickupLocations,
  setSelectedPickupLocations,
  pickupLocationsCapacityCheckLoading,
  pickupLocationsWithCapacityFull,
  waitingListLinkConfirmationModeEnabled,
  disabledLocationIds,
}) => {
  const [map, setMap] = useState<MapRef>(null);
  const pickupLocationsOnMap = pickupLocations.filter(
    (pickupLocation) => getPickupLocationLatLng(pickupLocation) !== null,
  );

  useEffect(() => {
    if (selectedPickupLocations.length === 0 || map === null) {
      return;
    }

    const latLng = getPickupLocationLatLng(selectedPickupLocations[0]);
    if (latLng === null) {
      return;
    }

    map.setView(latLng, 12, { animate: true });
  }, [selectedPickupLocations]);

  function getClassForPickupLocationListItem(
    pickupLocation: PublicPickupLocation,
  ) {
    let result = "";
    if (selectedPickupLocations.includes(pickupLocation)) {
      result += "active";
    }

    if (!areListGroupItemsClickable()) {
      result += " disabled";
    }

    return result;
  }

  function buildCapacityIndicator(pickupLocation: PublicPickupLocation) {
    if (waitingListLinkConfirmationModeEnabled) {
      return;
    }

    if (pickupLocationsCapacityCheckLoading) {
      return <Spinner size={"sm"} />;
    }

    if (pickupLocationsWithCapacityFull.has(pickupLocation)) {
      return <span className={"text-danger"}>Voll - nur Warteliste</span>;
    }

    return <span className={"text-success"}>Kapazität frei</span>;
  }

  function areListGroupItemsClickable() {
    return !waitingListLinkConfirmationModeEnabled;
  }

  return (
    <Row>
      <Col xs={12} md>
        <ListGroup className={"pickup-location-list"}>
          {pickupLocations.map((pickupLocation) => (
            <ListGroupItem
              key={pickupLocation.id}
              style={areListGroupItemsClickable() ? { cursor: "pointer" } : {}}
              onClick={() => {
                if (!areListGroupItemsClickable()) return;
                setSelectedPickupLocations([pickupLocation]);
              }}
              className={getClassForPickupLocationListItem(pickupLocation)}
              disabled={disabledLocationIds?.includes(pickupLocation.id)}
            >
              <strong>{pickupLocation.name}</strong>{" "}
              {buildCapacityIndicator(pickupLocation)}
              {!pickupLocation.isHomeDelivery && (
                <>
                  <br />
                  <small>
                    {formatAddress(
                      pickupLocation.street,
                      pickupLocation.street2,
                      pickupLocation.postcode,
                      pickupLocation.city,
                    )}
                  </small>
                </>
              )}
              <br />
              <small>
                {pickupLocation.isHomeDelivery && "Lieferfenster: "}
                {formatOpeningTimes(pickupLocation)}
              </small>
            </ListGroupItem>
          ))}
        </ListGroup>
      </Col>
      {pickupLocationsOnMap.length > 0 && (
        <Col xs={12} md className={"mt-3 mt-md-0"}>
          <MapContainer
            className={"pickup-location-map"}
            center={getPickupLocationLatLng(pickupLocationsOnMap[0])!}
            zoom={13}
            scrollWheelZoom={true}
            ref={setMap}
          >
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              referrerPolicy={"no-referrer-when-downgrade"}
            />
            {pickupLocationsOnMap.map((pickupLocation) => (
              <Marker
                position={getPickupLocationLatLng(pickupLocation)!}
                icon={L.icon({
                  iconUrl: "/static/subscriptions/marker-icon.png",
                  shadowUrl: "/static/subscriptions/marker-shadow.png",
                  iconAnchor: [13, 35],
                  popupAnchor: [0, -33],
                })}
                key={pickupLocation.id}
              >
                <Popup>
                  <div
                    className={"d-flex flex-column gap-2 align-items-center"}
                  >
                    <strong>{pickupLocation.name}</strong>
                    <div>
                      {formatAddress(
                        pickupLocation.street,
                        pickupLocation.street2,
                        pickupLocation.postcode,
                        pickupLocation.city,
                      )}
                    </div>
                    <div>{formatOpeningTimes(pickupLocation)}</div>
                  </div>
                </Popup>
              </Marker>
            ))}
          </MapContainer>
        </Col>
      )}
    </Row>
  );
};

export default PickupLocationSelector;
