import React, { useEffect, useState } from "react";
import { Form, Modal } from "react-bootstrap";
import { PublicProductType } from "../../api-client";
import { BestellWizardSettings } from "../../bestell_wizard/types/BestellWizardSettings.ts";
import { ShoppingCart } from "../../bestell_wizard/types/ShoppingCart.ts";
import { buildEmptyShoppingCart } from "../../bestell_wizard/utils/buildEmptyShoppingCart.ts";
import { selectAllRequiredProductTypes } from "../../bestell_wizard/utils/selectAllRequiredProductTypes.ts";
import { sortProductTypes } from "../../bestell_wizard/utils/sortProductTypes.ts";
import NextStepButton from "../../components/mobile_wizard/NextStepButton.tsx";
import { BUTTON_VARIANT } from "../../components/mobile_wizard/utils/BUTTON_VARIANT.ts";
import { replaceTokens } from "../../components/mobile_wizard/utils/replaceTokens.ts";
import TapirButton from "../../components/TapirButton.tsx";
import { getHtmlDescription } from "../../utils/getHtmlDescription.ts";
import { getSupportingMembershipLabel } from "../utils/getSupportingMembershipLabel.ts";
import "./Step3ProductTypesChoice.css";

interface Step3ProductTypeChoiceProps {
  settings: BestellWizardSettings;
  goToNextStep: () => void;
  firstName: string;
  selectedProductTypes: PublicProductType[];
  setSelectedProductTypes: (types: PublicProductType[]) => void;
  investingMembership: boolean;
  setInvestingMembership: (investing: boolean) => void;
  setShoppingCart: (cart: ShoppingCart) => void;
  stepActive: boolean;
}

const Step3ProductTypesChoice: React.FC<Step3ProductTypeChoiceProps> = ({
  settings,
  goToNextStep,
  firstName,
  selectedProductTypes,
  setSelectedProductTypes,
  investingMembership,
  setInvestingMembership,
  setShoppingCart,
  stepActive,
}) => {
  const [helpModalContent, setHelpModalContent] = useState<{
    title: string;
    text: string;
  }>();
  const [showError, setShowError] = useState(false);

  useEffect(() => {
    if (investingMembership) {
      setSelectedProductTypes([]);
      setShoppingCart(buildEmptyShoppingCart(settings.productTypes));
    } else {
      selectAllRequiredProductTypes(
        settings.productTypes,
        selectedProductTypes,
        setSelectedProductTypes,
      );
    }
  }, [investingMembership]);

  useEffect(() => {
    if (selectedProductTypes.length > 0) {
      setInvestingMembership(false);
    }
  }, [selectedProductTypes]);

  useEffect(() => {
    setShowError(false);
  }, [selectedProductTypes, investingMembership]);

  function updateSelection(productType: PublicProductType, selected: boolean) {
    let selection;
    if (selected) {
      if (selectedProductTypes.includes(productType)) {
        return;
      }
      selection = [...selectedProductTypes, productType];
    } else {
      selection = selectedProductTypes.filter((pt) => productType.id !== pt.id);
    }
    setSelectedProductTypes(sortProductTypes(selection));
  }

  function validate() {
    if (selectedProductTypes.length === 0 && !investingMembership) {
      setShowError(true);
    } else {
      goToNextStep();
    }
  }

  function showInvestingMembership() {
    switch (settings.legalStatus) {
      case "association":
        return settings.associationsAllowInvestingMembership;
      case "coop":
        return settings.allowInvestingMembership;
      case "company":
        return false;
    }
  }

  return (
    <>
      {settings.strings.step3Text && (
        <p
          className={"text-center"}
          dangerouslySetInnerHTML={{
            __html: replaceTokens(settings.strings.step3Text, firstName),
          }}
        />
      )}

      <div>
        <div
          id={"product_types_choice"}
          className={"d-flex gap-2 justify-content-center align-items-center"}
        >
          {settings.productTypes.map((productType) => (
            <div key={productType.id}>
              <input
                type="checkbox"
                className="btn-check"
                id={productType.id}
                autoComplete="off"
                onChange={(event) =>
                  updateSelection(productType, event.target.checked)
                }
                checked={selectedProductTypes.includes(productType)}
                disabled={
                  productType.mustBeSubscribedTo && !investingMembership
                }
              />
              <label
                className={"btn btn-" + BUTTON_VARIANT}
                htmlFor={productType.id}
              >
                <div className={"d-flex flex-row gap-2 align-items-center"}>
                  <Form.Check
                    checked={selectedProductTypes.includes(productType)}
                    readOnly={true}
                    style={{ pointerEvents: "none" }}
                  />
                  {productType.iconLink && (
                    <img
                      src={productType.iconLink}
                      alt={"Produkt-Icon"}
                      style={{ height: "1.5rem" }}
                    />
                  )}
                  <span>{productType.name}</span>
                  {productType.descriptionBestellwizardShort && (
                    <TapirButton
                      variant={"outline-secondary"}
                      icon={"help"}
                      size={"sm"}
                      onClick={() => {
                        setHelpModalContent({
                          title: productType.name,
                          text: productType.descriptionBestellwizardShort ?? "",
                        });
                      }}
                      style={{ pointerEvents: "auto" }}
                    />
                  )}
                </div>
              </label>
            </div>
          ))}
        </div>
        {showInvestingMembership() && (
          <>
            <hr />
            <div className={"d-flex justify-content-center"}>
              <input
                type="checkbox"
                className="btn-check"
                id={"investing"}
                autoComplete="off"
                onChange={(event) =>
                  setInvestingMembership(event.target.checked)
                }
                checked={investingMembership}
              />
              <label
                className={"btn btn-" + BUTTON_VARIANT}
                htmlFor={"investing"}
              >
                <div className={"d-flex flex-row gap-2 align-items-center"}>
                  <Form.Check
                    checked={investingMembership}
                    style={{ pointerEvents: "none" }}
                    readOnly={true}
                  />
                  <span>{getSupportingMembershipLabel(settings)}</span>
                  {settings.strings.step3SupportingMembershipHelpText && (
                    <TapirButton
                      variant={"outline-secondary"}
                      icon={"help"}
                      size={"sm"}
                      onClick={() => {
                        setHelpModalContent({
                          title: getSupportingMembershipLabel(settings),
                          text: settings.strings
                            .step3SupportingMembershipHelpText,
                        });
                      }}
                      style={{ pointerEvents: "auto" }}
                    />
                  )}
                </div>
              </label>
            </div>
          </>
        )}
        {showError && (
          <>
            <hr />
            <div className={"text-danger text-center"}>
              Wähle mindestens eine Option.
            </div>
          </>
        )}
      </div>
      <NextStepButton onClick={validate} stepActive={stepActive} />
      <Modal
        show={helpModalContent !== undefined}
        fullscreen={"md-down"}
        centered={true}
        onHide={() => setHelpModalContent(undefined)}
      >
        <Modal.Header closeButton={true}>
          {helpModalContent?.title}
        </Modal.Header>
        <Modal.Body>
          <span
            dangerouslySetInnerHTML={getHtmlDescription(
              helpModalContent?.text ?? "",
            )}
          />
        </Modal.Body>
      </Modal>
    </>
  );
};

export default Step3ProductTypesChoice;
