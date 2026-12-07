import React, { useEffect } from "react";
import {
  AssociationMembershipType,
  BestellWizardGrowingPeriodChoice,
  PublicPickupLocation,
  type PublicProductType,
} from "../../api-client";
import { getAssociationMembershipTypeCurrentPrice } from "../../association_memberships_config/getAssociationMembershipTypeCurrentPrice.ts";
import { BestellWizardSettings } from "../../bestell_wizard/types/BestellWizardSettings.ts";
import { ShoppingCart } from "../../bestell_wizard/types/ShoppingCart.ts";
import { doesProductBelongsToProductType } from "../../bestell_wizard/utils/doesProductBelongToProductType.ts";
import { isProductTypeOrdered } from "../../bestell_wizard/utils/isProductTypeOrdered.ts";
import { BUTTON_VARIANT } from "../../components/mobile_wizard/utils/BUTTON_VARIANT.ts";
import TapirButton from "../../components/TapirButton.tsx";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { Step } from "../types/Step.ts";
import { getAssociationMembershipTypeMonthlyPriceFormatted } from "../utils/getAssociationMembershipTypeMonthlyPriceFormatted.ts";
import { getDisplayedAssociationMembershipTypes } from "../utils/getDisplayedAssociationMembershipTypes.ts";
import { getPhase } from "../utils/getPhase.ts";
import { getTotalPriceForProductType } from "../utils/getTotalPriceForProductType.ts";

interface BestellWizardShoppingCartOverlayProps {
  settings: BestellWizardSettings;
  shoppingCart: ShoppingCart;
  showOverlay: boolean;
  onHide: () => void;
  showPickupLocations: boolean;
  selectedPickupLocations: PublicPickupLocation[];
  productTypesInWaitingList: Set<PublicProductType>;
  steps: Step[];
  currentStep: Step;
  selectedNumberOfCoopShares: number;
  solidarityContribution: number;
  goToProductTypeStep: (productType: PublicProductType) => void;
  associationMembershipType?: AssociationMembershipType;
  contractStartDate: Date | undefined;
  selectedGrowingPeriod: BestellWizardGrowingPeriodChoice | undefined;
  setCurrentStep: (step: Step) => void;
  investingMembership?: boolean;
}

const BestellWizardShoppingCartOverlay: React.FC<
  BestellWizardShoppingCartOverlayProps
> = ({
  settings,
  shoppingCart,
  showOverlay,
  onHide,
  showPickupLocations,
  selectedPickupLocations,
  productTypesInWaitingList,
  steps,
  currentStep,
  selectedNumberOfCoopShares,
  solidarityContribution,
  goToProductTypeStep,
  associationMembershipType,
  contractStartDate,
  selectedGrowingPeriod,
  setCurrentStep,
  investingMembership = false,
}) => {
  useEffect(() => {
    if (!showOverlay) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onHide();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [showOverlay, onHide]);

  const isOrderSent = getPhase(currentStep) === "confirmation";

  function canEditProductTypeOrder(productType: PublicProductType) {
    return (
      !isOrderSent &&
      steps.indexOf(`${productType.id!}_intro`) < steps.indexOf(currentStep)
    );
  }

  function canEditCoopShares() {
    return (
      !isOrderSent &&
      steps.indexOf("6b_coop_shares") < steps.indexOf(currentStep)
    );
  }

  function canEditAssociationMembership() {
    if (isOrderSent) {
      return false;
    }
    if (
      getDisplayedAssociationMembershipTypes(
        settings.associationMembershipTypes,
        investingMembership,
      ).length <= 1
    ) {
      return false;
    }
    return (
      steps.indexOf("6b_association_membership") < steps.indexOf(currentStep)
    );
  }

  function getProductTypeList() {
    if (selectedGrowingPeriod) {
      return selectedGrowingPeriod.productTypes;
    }

    return settings.productTypes;
  }

  return (
    <>
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100dvw",
          height: "100dvh",
          backgroundColor: "gray",
          opacity: showOverlay ? "0.5" : 0,
          zIndex: 1000,
          transition: "0.1s",
          pointerEvents: showOverlay ? "all" : "none",
        }}
        role="presentation"
        onClick={onHide}
      />
      <div
        style={{
          height: "100dvh",
          width: "300px",
          boxShadow: "inset 1px 0 0 rgba(0, 0, 0, .1)",
          backgroundColor: "rgba(var(--bs-light-rgb), 1)",
          opacity: showOverlay ? 1 : 0,
          position: "absolute",
          right: showOverlay ? 0 : "-300px",
          transition: "0.1s",
          zIndex: 1001,
          top: 0,
        }}
      >
        <button
          type="button"
          aria-label="Warenkorb schließen"
          style={{
            position: "absolute",
            right: "1vh",
            top: "1vh",
            fontSize: "5vh",
            background: "none",
            border: "none",
            padding: 0,
          }}
          className={"material-icons"}
          onClick={onHide}
        >
          close
        </button>
        <ul style={{ marginTop: "7vh" }}>
          {getProductTypeList().map((productType) => (
            <li
              key={productType.id}
              className={
                productTypesInWaitingList.has(productType)
                  ? "text-secondary"
                  : ""
              }
            >
              <span>
                {productType.name}
                {productTypesInWaitingList.has(productType) && " (Warteliste)"}
              </span>
              <ul>
                {isProductTypeOrdered(productType, shoppingCart) ? (
                  <>
                    {Object.entries(shoppingCart)
                      .filter(
                        ([productId, quantity]) =>
                          doesProductBelongsToProductType(
                            productId,
                            productType,
                          ) && quantity > 0,
                      )
                      .map(([productId, quantity]) => (
                        <li key={productId}>
                          {
                            productType.products.find(
                              (product) => product.id == productId,
                            )?.name
                          }
                          {" × "}
                          {quantity}
                        </li>
                      ))}
                    <li>
                      {formatCurrency(
                        getTotalPriceForProductType(productType, shoppingCart),
                      )}{" "}
                      pro Monat
                      {productTypesInWaitingList.has(productType) &&
                        " (erst nach einen Platz frei wird)"}
                    </li>
                  </>
                ) : (
                  <li>Nicht bestellt</li>
                )}
                {canEditProductTypeOrder(productType) && (
                  <li>
                    <TapirButton
                      variant={BUTTON_VARIANT}
                      size={"sm"}
                      text={"Bestellung anpassen"}
                      icon={"edit"}
                      onClick={() => {
                        goToProductTypeStep(productType);
                        onHide();
                      }}
                    />
                  </li>
                )}
              </ul>
            </li>
          ))}
          {associationMembershipType && (
            <li>
              Vereinsmitgliedschaft:
              <ul>
                <li>{associationMembershipType.name}</li>
                {getAssociationMembershipTypeCurrentPrice(
                  associationMembershipType,
                  contractStartDate,
                ) && (
                  <li>
                    {getAssociationMembershipTypeMonthlyPriceFormatted(
                      associationMembershipType,
                      contractStartDate,
                    )}
                  </li>
                )}
                {canEditAssociationMembership() && (
                  <li>
                    <TapirButton
                      variant={BUTTON_VARIANT}
                      size={"sm"}
                      text={"Mitgliedschaft anpassen"}
                      icon={"edit"}
                      onClick={() => {
                        setCurrentStep("6b_association_membership");
                        onHide();
                      }}
                    />
                  </li>
                )}
              </ul>
            </li>
          )}
          {showPickupLocations && (
            <li>
              <span>{settings.strings.pickupLocationLabel}</span>
              {selectedPickupLocations.length === 0 ? (
                <ul>
                  <li>Nicht ausgewählt</li>
                </ul>
              ) : (
                <ol>
                  {selectedPickupLocations.map((pickupLocation) => (
                    <li key={pickupLocation.id}>{pickupLocation.name}</li>
                  ))}
                </ol>
              )}
            </li>
          )}
          {solidarityContribution !== 0 && (
            <li>
              Solidarbeitrag: {formatCurrency(solidarityContribution)} pro Monat
            </li>
          )}
          {settings.showCoopContent && selectedNumberOfCoopShares > 0 && (
            <li>
              <span>Genossenschaftsanteile</span>
              <ul>
                <li>
                  {selectedNumberOfCoopShares} x{" "}
                  {formatCurrency(settings.priceOfAShare)} ={" "}
                  {formatCurrency(
                    selectedNumberOfCoopShares * settings.priceOfAShare,
                  )}
                </li>
                {canEditCoopShares() && (
                  <li>
                    <TapirButton
                      variant={BUTTON_VARIANT}
                      size={"sm"}
                      text={"Mitgliedschaft anpassen"}
                      icon={"edit"}
                      onClick={() => {
                        setCurrentStep("6b_coop_shares");
                        onHide();
                      }}
                    />
                  </li>
                )}
              </ul>
            </li>
          )}
        </ul>
      </div>
    </>
  );
};

export default BestellWizardShoppingCartOverlay;
