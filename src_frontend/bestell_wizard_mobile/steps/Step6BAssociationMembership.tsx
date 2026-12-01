import React, { useEffect, useState } from "react";
import { Accordion } from "react-bootstrap";
import { AssociationMembershipType } from "../../api-client";
import { getAssociationMembershipTypeCurrentPrice } from "../../association_memberships_config/getAssociationMembershipTypeCurrentPrice.ts";
import { BestellWizardSettings } from "../../bestell_wizard/types/BestellWizardSettings.ts";
import NextStepButton from "../../components/mobile_wizard/NextStepButton.tsx";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import TapirCheckbox from "../components/TapirCheckbox.tsx";
import "../utils/flexColOnSmallScreen.css";
import { getDisplayedAssociationMembershipTypes } from "../utils/getDisplayedAssociationMembershipTypes.ts";
import { scrollIntoView } from "../utils/scrollIntoView.ts";

interface Step6BAssociationMembershipsProps {
  goToNextStep: () => void;
  settings: BestellWizardSettings;
  selectedAssociationMembershipType: AssociationMembershipType | undefined;
  setSelectedAssociationMembershipType: React.Dispatch<
    React.SetStateAction<AssociationMembershipType | undefined>
  >;
  contractStartDate: Date;
  stepActive: boolean;
  isOrderStep: boolean;
  investingMembership?: boolean;
}

function buildLabel(type: AssociationMembershipType, contractStartDate: Date) {
  const currentPrice = getAssociationMembershipTypeCurrentPrice(
    type,
    contractStartDate,
  );

  if (!currentPrice) {
    return type.name;
  }

  return type.name + " " + formatCurrency(currentPrice.priceAsFloat) + "/Monat";
}

const Step6BAssociationMemberships: React.FC<
  Step6BAssociationMembershipsProps
> = ({
  goToNextStep,
  settings,
  selectedAssociationMembershipType,
  setSelectedAssociationMembershipType,
  contractStartDate,
  stepActive,
  isOrderStep,
  investingMembership = false,
}) => {
  const [showError, setShowError] = useState(false);
  const [statuteAccepted, setStatuteAccepted] = useState(false);
  const displayedMembershipTypes = getDisplayedAssociationMembershipTypes(
    settings.associationMembershipTypes,
    investingMembership,
  );
  const isSingleDisplayedSupportingType =
    investingMembership && displayedMembershipTypes.length === 1;
  const selectedTypeIsDisplayed =
    selectedAssociationMembershipType !== undefined &&
    displayedMembershipTypes.includes(selectedAssociationMembershipType);

  useEffect(() => {
    setShowError(false);
  }, [selectedAssociationMembershipType]);

  useEffect(() => {
    if (!stepActive) return;
    if (displayedMembershipTypes.length === 0) return;

    if (
      investingMembership ||
      selectedAssociationMembershipType === undefined ||
      !selectedTypeIsDisplayed
    ) {
      setSelectedAssociationMembershipType(displayedMembershipTypes[0]);
    }
  }, [stepActive, investingMembership, selectedAssociationMembershipType]);

  function onNextClicked() {
    if (
      selectedAssociationMembershipType === undefined ||
      !displayedMembershipTypes.includes(selectedAssociationMembershipType) ||
      !statuteAccepted
    ) {
      setShowError(true);
      return;
    }

    goToNextStep();
  }

  if (displayedMembershipTypes.length === 0) {
    return (
      <p className={"text-danger text-center"}>
        Es ist kein passender Mitgliedschaftstyp konfiguriert. Bitte wende dich
        an die Verwaltung.
      </p>
    );
  }

  return (
    <>
      <div style={{ width: "100%" }} className={"d-flex flex-column gap-2"}>
        {displayedMembershipTypes.map((type) => (
          <Accordion style={{ width: "100%" }} key={type.id}>
            <Accordion.Item eventKey={type.id!} onClick={scrollIntoView}>
              <Accordion.Header>
                <TapirCheckbox
                  controlId={type.id!}
                  checked={type === selectedAssociationMembershipType}
                  onChange={(checked) => {
                    if (isSingleDisplayedSupportingType) {
                      return;
                    }
                    if (checked) {
                      setSelectedAssociationMembershipType(type);
                    } else {
                      setSelectedAssociationMembershipType(undefined);
                    }
                  }}
                  label={buildLabel(type, contractStartDate)}
                  showError={
                    showError && selectedAssociationMembershipType === undefined
                  }
                  disabled={isSingleDisplayedSupportingType}
                />
              </Accordion.Header>
              <Accordion.Body>
                <span
                  dangerouslySetInnerHTML={{
                    __html: type.descriptionInBestellWizard,
                  }}
                />
              </Accordion.Body>
            </Accordion.Item>
          </Accordion>
        ))}
        <div
          className={"d-flex justify-content-center"}
          style={{ width: "100%" }}
        >
          <TapirCheckbox
            onChange={setStatuteAccepted}
            checked={statuteAccepted}
            label={settings.strings.step6bCheckboxStatuteAssociations}
            controlId={"statuteAssociations"}
            showError={showError && !statuteAccepted}
          />
        </div>
      </div>

      <NextStepButton
        onClick={onNextClicked}
        isOrderStep={isOrderStep}
        text={isOrderStep ? "Vereinsmitgliedschaft bestätigen" : undefined}
        stepActive={stepActive}
      />
    </>
  );
};

export default Step6BAssociationMemberships;
