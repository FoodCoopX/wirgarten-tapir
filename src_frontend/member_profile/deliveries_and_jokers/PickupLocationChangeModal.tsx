import React, { useEffect, useState } from "react";
import {
  Alert,
  ButtonGroup,
  Form,
  Modal,
  Spinner,
  ToggleButton,
} from "react-bootstrap";
import { v4 as uuidv4 } from "uuid";
import {
  DeliveryAddressRequest,
  MemberPickupLocationChangeDate,
  PickupLocationsApi,
  PublicPickupLocation,
  type PublicSubscription,
  SubscriptionsApi,
  WaitingListApi,
} from "../../api-client";
import PickupLocationSelector from "../../bestell_wizard/components/PickupLocationSelector.tsx";
import PickupLocationWaitingListSelector from "../../bestell_wizard/components/PickupLocationWaitingListSelector.tsx";
import { ShoppingCart } from "../../bestell_wizard/types/ShoppingCart.ts";
import { checkPickupLocationCapacities } from "../../bestell_wizard/utils/checkPickupLocationCapacities.ts";
import { DeliveryMode } from "../../bestell_wizard_mobile/types/DeliveryMode.ts";
import { getPickupLocationsForDeliveryMode } from "../../bestell_wizard_mobile/utils/getPickupLocationsForDeliveryMode.ts";
import { isDeliveryAddressValid } from "../../bestell_wizard_mobile/utils/isDeliveryAddressValid.ts";
import ConfirmModal from "../../components/ConfirmModal.tsx";
import DeliveryAddressFields from "../../components/DeliveryAddressFields.tsx";
import DeliveryDayTabs from "../../components/DeliveryDayTabs.tsx";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { addToast } from "../../utils/addToast.ts";
import { formatDateText } from "../../utils/formatDateText.ts";
import { getUniqueDeliveryDays } from "../../utils/getUniqueDeliveryDays.ts";
import { getWeekdayDisplay } from "../../utils/getWeekdayDisplay.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";

interface PickupLocationChangeModalProps {
  show: boolean;
  onHide: () => void;
  memberId: string;
  reloadDeliveries: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  membersCanChangePickupLocationThemselves: boolean;
  pickupLocationLabel?: string;
  adminVersion: boolean;
}

const PickupLocationChangeModal: React.FC<PickupLocationChangeModalProps> = ({
  show,
  onHide,
  memberId,
  reloadDeliveries,
  setToastDatas,
  membersCanChangePickupLocationThemselves,
  pickupLocationLabel = "Abholort",
  adminVersion,
}) => {
  const pickupLocationsApi = useApi(PickupLocationsApi);
  const subscriptionsApi = useApi(SubscriptionsApi);
  const waitingListApi = useApi(WaitingListApi);

  const [pickupLocations, setPickupLocations] = useState<
    PublicPickupLocation[]
  >([]);
  const [selectedPickupLocations, setSelectedPickupLocations] = useState<
    PublicPickupLocation[]
  >([]);
  const [selectedDeliveryDay, setSelectedDeliveryDay] = useState<number | null>(
    null,
  );
  const [
    pickupLocationsCapacityCheckLoading,
    setPickupLocationsCapacityCheckLoading,
  ] = useState(false);
  const [pickupLocationsWithCapacityFull, setPickupLocationsWithCapacityFull] =
    useState<Set<PublicPickupLocation>>(new Set<PublicPickupLocation>());
  const [subscriptions, setSubscriptions] = useState<PublicSubscription[]>([]);
  const [waitingListModeEnabled, setWaitingListModeEnabled] = useState(false);
  const [confirmLoading, setConfirmLoading] = useState(false);
  const [
    showWaitingListConfirmationModal,
    setShowWaitingListConfirmationModal,
  ] = useState(false);
  const [hasWaitingListEntry, setHasWaitingListEntry] = useState(false);
  const [currentPickupLocationId, setCurrentPickupLocationId] = useState("");
  const [deliveryMode, setDeliveryMode] = useState<DeliveryMode>("pickup");
  const [deliveryAddress, setDeliveryAddress] =
    useState<DeliveryAddressRequest>({ sameAsBillingAddress: true });
  const [changeDate, setChangeDate] =
    useState<MemberPickupLocationChangeDate>();

  const homeDeliveryAvailable = pickupLocations.some(
    (pickupLocation) => pickupLocation.isHomeDelivery,
  );

  const pickupLocationsForDeliveryMode = React.useMemo(
    () => getPickupLocationsForDeliveryMode(pickupLocations, deliveryMode),
    [pickupLocations, deliveryMode],
  );

  const availableDeliveryDays = React.useMemo(
    () => getUniqueDeliveryDays(pickupLocationsForDeliveryMode),
    [pickupLocationsForDeliveryMode],
  );

  const filteredPickupLocations = React.useMemo(() => {
    if (selectedDeliveryDay === null) {
      return pickupLocationsForDeliveryMode;
    }
    return pickupLocationsForDeliveryMode.filter(
      (loc) => loc.deliveryDay === selectedDeliveryDay,
    );
  }, [pickupLocationsForDeliveryMode, selectedDeliveryDay]);

  const homeDeliverySelected =
    selectedPickupLocations.length === 1 &&
    selectedPickupLocations[0].isHomeDelivery &&
    !waitingListModeEnabled;

  useEffect(() => {
    pickupLocationsApi
      .pickupLocationsMemberPickupLocationsList()
      .then((responsePickupLocations) => {
        responsePickupLocations.sort((a, b) => {
          return a.name.localeCompare(b.name);
        });
        setPickupLocations(responsePickupLocations);
        if (responsePickupLocations.length === 1) {
          setSelectedPickupLocations([responsePickupLocations[0]]);
        }
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Auswahl",
          setToastDatas,
        ),
      );

    pickupLocationsApi
      .pickupLocationsApiGetMemberPickupLocationRetrieve({ memberId: memberId })
      .then((result) => {
        setCurrentPickupLocationId(result.location?.id ?? "");
        if (result.location?.isHomeDelivery) {
          setDeliveryMode("home_delivery");
        }
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der aktuellen Auswahl",
          setToastDatas,
        ),
      );

    pickupLocationsApi
      .pickupLocationsApiMemberDeliveryAddressRetrieve({ memberId: memberId })
      .then((result) =>
        setDeliveryAddress({
          sameAsBillingAddress: result.sameAsBillingAddress,
          street: result.street,
          street2: result.street2,
          postcode: result.postcode,
          city: result.city,
          country: result.country || "DE",
          dropOffLocation: result.dropOffLocation,
        }),
      )
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Lieferadresse",
          setToastDatas,
        ),
      );

    subscriptionsApi
      .subscriptionsApiMemberSubscriptionDataRetrieve({ memberId: memberId })
      .then((response) => setSubscriptions(response.subscriptions))
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Verträge",
          setToastDatas,
        ),
      );

    waitingListApi
      .waitingListApiMemberWaitingListEntryDetailsRetrieve({
        memberId: memberId,
      })
      .then((result) => setHasWaitingListEntry(result.entry !== undefined))
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden des Wartelisteneintrags",
          setToastDatas,
        ),
      );
  }, []);

  useEffect(() => {
    if (!show) {
      return;
    }

    pickupLocationsApi
      .pickupLocationsApiChangeMemberPickupLocationRetrieve()
      .then(setChangeDate)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden des Wechseldatums",
          setToastDatas,
        ),
      );
  }, [show]);

  useEffect(() => {
    if (filteredPickupLocations.length === 0 || !show) {
      return;
    }

    const shoppingCart: ShoppingCart = Object.fromEntries(
      subscriptions.map((subscription) => [
        subscription.productId,
        subscription.quantity,
      ]),
    );

    let ignore = false;
    checkPickupLocationCapacities(
      pickupLocationsApi,
      filteredPickupLocations,
      shoppingCart,
      setPickupLocationsCapacityCheckLoading,
      setPickupLocationsWithCapacityFull,
      setToastDatas,
      () => ignore,
    );

    return () => {
      ignore = true;
    };
  }, [filteredPickupLocations, subscriptions, show]);

  useEffect(() => {
    if (selectedPickupLocations.length === 0) {
      setWaitingListModeEnabled(false);
    }

    if (
      selectedPickupLocations.length === 1 &&
      !pickupLocationsWithCapacityFull.has(selectedPickupLocations[0]) &&
      !pickupLocationsCapacityCheckLoading
    ) {
      setWaitingListModeEnabled(false);
    }

    if (
      !waitingListModeEnabled &&
      selectedPickupLocations.length === 1 &&
      pickupLocationsWithCapacityFull.has(selectedPickupLocations[0]) &&
      !pickupLocationsCapacityCheckLoading
    ) {
      if (hasWaitingListEntry) {
        alert(
          `${adminVersion ? "Das Mitglied steht" : "Du stehst"} schon auf der Warteliste. Deshalb kannst du hier nur wählen, wo noch Platz ist.`,
        );
        setSelectedPickupLocations([]);
      } else {
        setShowWaitingListConfirmationModal(true);
      }
    }
  }, [
    selectedPickupLocations,
    pickupLocationsWithCapacityFull,
    pickupLocationsCapacityCheckLoading,
  ]);

  function onDeliveryModeChange(newDeliveryMode: DeliveryMode) {
    setDeliveryMode(newDeliveryMode);
    setSelectedDeliveryDay(null);
    setSelectedPickupLocations([]);
  }

  function onConfirm() {
    setConfirmLoading(true);
    if (waitingListModeEnabled) {
      waitingListApi
        .waitingListApiWaitingListCreateEntryExistingMemberCreate({
          publicWaitingListEntryExistingMemberCreateRequest: {
            memberId: memberId,
            pickupLocationIds: selectedPickupLocations.map(
              (pickupLocations) => pickupLocations.id,
            ),
            shoppingCart: {},
          },
        })
        .then((result) => {
          if (result.orderConfirmed) {
            const message = selectedPickupLocations
              .map((pickupLocation) => pickupLocation.name)
              .join(", ");

            addToast(
              {
                id: uuidv4(),
                variant: "success",
                message: message,
                title: "Wartelisteneintrag erzeugt",
              },
              setToastDatas,
            );

            onHide();
          } else {
            addToast(
              {
                id: uuidv4(),
                variant: "danger",
                message: adminVersion
                  ? "Es gibt schon einen Wartelisteneintrag für das Mitglied. Du kannst ihn unter „Mitglieder“ > „Warteliste“ ändern."
                  : "Es gibt schon einen Wartelisteneintrag für dich. Wenn du ihn ändern willst, wende dich bitte an die Verwaltung.",
                title: "Wartelisteneintrag nicht erzeugt",
              },
              setToastDatas,
            );
          }
        })
        .catch((error) =>
          handleRequestError(
            error,
            "Fehler beim Erzeugen des Wartelisteneintrags",
            setToastDatas,
          ),
        )
        .finally(() => {
          setConfirmLoading(false);
        });
    } else {
      pickupLocationsApi
        .pickupLocationsApiChangeMemberPickupLocationCreate({
          changeMemberPickupLocationRequestRequest: {
            memberId: memberId,
            pickupLocationId: selectedPickupLocations[0].id,
            deliveryAddress: homeDeliverySelected ? deliveryAddress : undefined,
          },
        })
        .then((response) => {
          if (response.orderConfirmed) {
            onHide();
            addToast(
              {
                id: uuidv4(),
                variant: "success",
                title: "Wechsel bestätigt",
                message: getChangeDateText(),
              },
              setToastDatas,
            );
          } else {
            addToast(
              {
                id: uuidv4(),
                variant: "danger",
                title: "Fehler",
                message: response.error ?? undefined,
              },
              setToastDatas,
            );
          }
        })
        .catch((error) =>
          handleRequestError(error, "Fehler beim Wechsel", setToastDatas),
        )
        .finally(() => {
          setConfirmLoading(false);
          reloadDeliveries();
        });
    }
  }

  function getChangeDateText() {
    if (!changeDate) {
      return undefined;
    }
    if (changeDate.takesEffectImmediately) {
      return "Der Wechsel gilt ab sofort.";
    }
    return "Der Wechsel gilt ab " + formatDateText(changeDate.validFrom) + ".";
  }

  return (
    <>
      <Modal
        onHide={onHide}
        show={show && !showWaitingListConfirmationModal}
        centered={true}
        size={"lg"}
      >
        <Modal.Header closeButton>
          <div className={"d-flex gap-2 align-items-center"}>
            <Modal.Title>
              <h4 className={"mb-0"}>{pickupLocationLabel} ändern</h4>
            </Modal.Title>
            {changeDate && (
              <TapirHelpButton
                text={
                  <>
                    {!membersCanChangePickupLocationThemselves && (
                      <p>
                        Mitglieder können das nicht selbst ändern, sie müssen
                        sich an die Verwaltung wenden. Sollen sie es selbst
                        können, schalte in der Konfiguration „Mitglieder können
                        deren Abholort selber ändern“ ein.
                      </p>
                    )}
                    <p className={"mb-0"}>
                      Trägst du den Wechsel bis{" "}
                      {getWeekdayDisplay(changeDate.weekdayLimit)}, 23:59 Uhr
                      vor dem Liefertag ein, gilt er schon für diese Lieferung.
                      Trägst du ihn später ein, gilt er erst ab der Woche
                      darauf.
                    </p>
                  </>
                }
              />
            )}
          </div>
        </Modal.Header>
        <Modal.Body>
          {changeDate &&
            !changeDate.takesEffectImmediately &&
            !waitingListModeEnabled && (
              <Alert variant={"warning"}>
                Die Lieferungen für diese Woche sind schon geplant. Der Wechsel
                gilt deshalb erst ab {formatDateText(changeDate.validFrom)}.
              </Alert>
            )}
          {homeDeliveryAvailable && (
            <ButtonGroup className={"mb-3 w-100"}>
              {(["pickup", "home_delivery"] as DeliveryMode[]).map((mode) => (
                <ToggleButton
                  key={mode}
                  id={"delivery_mode_" + mode}
                  value={mode}
                  type={"radio"}
                  variant={"outline-primary"}
                  name={"delivery_mode"}
                  checked={deliveryMode === mode}
                  onChange={() => onDeliveryModeChange(mode)}
                >
                  {mode === "pickup"
                    ? `Abholung (${pickupLocationLabel})`
                    : "Hauslieferung"}
                </ToggleButton>
              ))}
            </ButtonGroup>
          )}
          <DeliveryDayTabs
            availableDays={availableDeliveryDays}
            selectedDay={selectedDeliveryDay}
            onSelectDay={(day) => {
              setSelectedDeliveryDay(day);
              setSelectedPickupLocations([]);
            }}
          />

          {waitingListModeEnabled && (
            <PickupLocationWaitingListSelector
              setSelectedPickupLocations={setSelectedPickupLocations}
              pickupLocations={filteredPickupLocations}
              selectedPickupLocations={selectedPickupLocations}
              pickupLocationsWithCapacityFull={pickupLocationsWithCapacityFull}
            />
          )}
          {pickupLocations.length === 0 ? (
            <Spinner />
          ) : (
            <PickupLocationSelector
              pickupLocations={filteredPickupLocations}
              selectedPickupLocations={selectedPickupLocations}
              setSelectedPickupLocations={setSelectedPickupLocations}
              pickupLocationsCapacityCheckLoading={
                pickupLocationsCapacityCheckLoading
              }
              pickupLocationsWithCapacityFull={pickupLocationsWithCapacityFull}
              waitingListLinkConfirmationModeEnabled={false}
              disabledLocationIds={[currentPickupLocationId]}
            />
          )}
          {homeDeliverySelected && (
            <Form className={"d-flex flex-column gap-2 mt-3"}>
              <h5 className={"mb-0"}>Lieferadresse</h5>
              <DeliveryAddressFields
                deliveryAddress={deliveryAddress}
                setDeliveryAddress={setDeliveryAddress}
              />
            </Form>
          )}
        </Modal.Body>
        <Modal.Footer>
          <TapirButton
            text={
              waitingListModeEnabled
                ? "Wartelisteneintrag bestätigen"
                : "Wechsel bestätigen"
            }
            variant={"primary"}
            icon={waitingListModeEnabled ? "pending_actions" : "check"}
            disabled={
              selectedPickupLocations.length === 0 ||
              (homeDeliverySelected && !isDeliveryAddressValid(deliveryAddress))
            }
            onClick={onConfirm}
            loading={confirmLoading}
          />
        </Modal.Footer>
      </Modal>
      <ConfirmModal
        message={
          "„" +
          (selectedPickupLocations.length > 0
            ? selectedPickupLocations[0].name
            : "") +
          "“ ist derzeit ausgelastet. Du kannst etwas anderes wählen oder " +
          (adminVersion
            ? "das Mitglied auf die Warteliste setzen. "
            : "dich auf die Warteliste setzen lassen. ") +
          "Dort kannst du bis zu drei Wünsche angeben."
        }
        title={`${pickupLocationLabel} ausgelastet`}
        open={showWaitingListConfirmationModal}
        confirmButtonText={"Weiter mit Wartelisteneintrag"}
        confirmButtonVariant={"outline-primary"}
        confirmButtonIcon={"pending_actions"}
        onConfirm={() => {
          setShowWaitingListConfirmationModal(false);
          setWaitingListModeEnabled(true);
        }}
        onCancel={() => {
          setShowWaitingListConfirmationModal(false);
          setSelectedPickupLocations([]);
        }}
      />
    </>
  );
};

export default PickupLocationChangeModal;
