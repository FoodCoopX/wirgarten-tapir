import "dayjs/locale/de";
import React, { Dispatch, SetStateAction, useEffect } from "react";
import { Form, Modal } from "react-bootstrap";
import {
  ProductForCancellation,
  SolidarityContributionCancellationData,
} from "../../../api-client";
import TapirButton from "../../../components/TapirButton.tsx";
import TapirHelpButton from "../../../components/TapirHelpButton.tsx";
import { fromApiDate } from "../../../utils/apiDate.ts";
import { formatDateNumeric } from "../../../utils/formatDateNumeric.ts";
import { formatDateText } from "../../../utils/formatDateText.ts";
import { formatDateTextLong } from "../../../utils/formatDateTextLong.ts";
import { negativeSolidarityCancellationIsRequired } from "../negativeSolidarityCancellationIsRequired.ts";

interface CancellationStepSubscriptionsProps {
  errors: string[];
  subscribedProducts: ProductForCancellation[];
  selectedProducts: ProductForCancellation[];
  setSelectedProducts: Dispatch<SetStateAction<ProductForCancellation[]>>;
  canCancelCoopMembership: boolean;
  canCancelAssociationMembership: boolean;
  cancelCoopMembershipSelected: boolean;
  setCancelCoopMembershipSelected: Dispatch<SetStateAction<boolean>>;
  cancelAssociationMembershipSelected: boolean;
  setCancelAssociationMembershipSelected: Dispatch<SetStateAction<boolean>>;
  goToNextStep: () => void;
  solidarityContributionData?: SolidarityContributionCancellationData;
  cancelSolidarityContribution: boolean;
  setCancelSolidarityContribution: (cancel: boolean) => void;
  trialPeriodIsFlexible: boolean;
  contactEmail: string;
  adminVersion: boolean;
}

function getCheckboxLabelProduct(subscribedProduct: ProductForCancellation) {
  let result =
    subscribedProduct.product.name +
    " zum " +
    formatDateText(subscribedProduct.cancellationDate) +
    " kündigen";
  if (subscribedProduct.isInTrial) {
    result += " (Probezeit)";
  }
  result += ".";
  return result;
}

function getCheckboxLabelSolidarityContribution(
  data: SolidarityContributionCancellationData,
) {
  let result =
    "Solidarbeitrag zum " + formatDateText(data.cancellationDate) + " kündigen";

  if (data.isInTrial) {
    result += " (Probezeit)";
  }
  result += ".";

  return result;
}

function buildNoticePeriodText(
  subscribedProduct: ProductForCancellation,
  adminVersion: boolean,
) {
  let unit;
  if (subscribedProduct.noticePeriodUnit === "months") {
    unit = subscribedProduct.noticePeriodDuration <= 1 ? "Monat" : "Monate";
  } else {
    unit = subscribedProduct.noticePeriodDuration <= 1 ? "Woche" : "Wochen";
  }

  if (adminVersion) {
    return (
      <p>
        Beachte: Nach Ablauf der Probezeit kann der Vertrag erst wieder unter
        Berücksichtigung der regulären Kündigungsfrist (
        {subscribedProduct.noticePeriodDuration} {unit}) zum{" "}
        {formatDateNumeric(subscribedProduct.postTrialSubscriptionEndDate)}{" "}
        gekündigt werden.
      </p>
    );
  }

  return (
    <p>
      Beachte: Nach Ablauf der Probezeit kannst du erst wieder unter
      Berücksichtigung der regulären Kündigungsfrist (
      {subscribedProduct.noticePeriodDuration} {unit}) zum{" "}
      {formatDateNumeric(subscribedProduct.postTrialSubscriptionEndDate)}{" "}
      kündigen.
    </p>
  );
}

function getWeekdayOfTrialLimit(subscribedProduct: ProductForCancellation) {
  if (!subscribedProduct.dateLimitForTrialCancellation) {
    return "Kein Datum";
  }
  return fromApiDate(
    subscribedProduct.dateLimitForTrialCancellation,
  ).toLocaleDateString("de-DE", { weekday: "long" });
}

function buildHelpTextAdmin(
  subscribedProduct: ProductForCancellation,
  trialPeriodIsFlexible: boolean,
) {
  if (!subscribedProduct.isInTrial) {
    return (
      <p>
        Der Vertrag des Mitglieds läuft bis zum{" "}
        {formatDateNumeric(subscribedProduct.cancellationDate)}. Soll er sich
        nicht verlängern, muss er spätestens am{" "}
        {formatDateNumeric(subscribedProduct.lastDayToGiveNotice)} gekündigt
        werden. Sonst verlängert er sich automatisch um die nächste
        Vertragsperiode.
      </p>
    );
  }

  return (
    <>
      {trialPeriodIsFlexible ? (
        <p>
          Der Vertrag des Mitglieds kann frühestens am{" "}
          {formatDateTextLong(subscribedProduct.cancellationDate)} enden. Dafür
          muss er spätestens am{" "}
          {formatDateTextLong(subscribedProduct.dateLimitForTrialCancellation)}{" "}
          um 23:59 Uhr gekündigt werden. Soll das Mitglied seine komplette
          Probezeit nutzen können, kündige in der letzten Lieferwoche bis zum{" "}
          {getWeekdayOfTrialLimit(subscribedProduct)} um 23:59 Uhr.
        </p>
      ) : (
        <p>
          Der Vertrag des Mitglieds kann bis zum Ende der Probezeit am{" "}
          {formatDateTextLong(subscribedProduct.dateLimitForTrialCancellation)}{" "}
          um 23:59 Uhr gekündigt werden. Er endet dann am{" "}
          {formatDateTextLong(subscribedProduct.cancellationDate)}.
        </p>
      )}

      {buildNoticePeriodText(subscribedProduct, true)}
    </>
  );
}

function buildHelpTextMember(
  subscribedProduct: ProductForCancellation,
  trialPeriodIsFlexible: boolean,
) {
  if (!subscribedProduct.isInTrial) {
    return (
      <p>
        Dein Vertrag läuft bis zum{" "}
        {formatDateNumeric(subscribedProduct.cancellationDate)}. Möchtest du ihn
        nicht verlängern, kündige bitte spätestens am{" "}
        {formatDateNumeric(subscribedProduct.lastDayToGiveNotice)}. Sonst
        verlängert er sich automatisch um die nächste Vertragsperiode.
      </p>
    );
  }

  if (trialPeriodIsFlexible) {
    return (
      <>
        <p>
          Dein Vertrag kann frühestens am{" "}
          {formatDateTextLong(subscribedProduct.cancellationDate)} enden.
          Kündige dafür bitte spätestens am{" "}
          {formatDateTextLong(subscribedProduct.dateLimitForTrialCancellation)}{" "}
          um 23:59 Uhr. Wenn du deine komplette Probezeit nutzen willst, dann
          kündige in der letzten Lieferwoche bis zum{" "}
          {getWeekdayOfTrialLimit(subscribedProduct)} um 23:59 Uhr.
        </p>

        {buildNoticePeriodText(subscribedProduct, false)}
      </>
    );
  }

  return (
    <>
      <p>
        Du kannst deinen Vertrag bis zum Ende deiner Probezeit am{" "}
        {formatDateTextLong(subscribedProduct.dateLimitForTrialCancellation)} um
        23:59 Uhr kündigen. Dein Vertrag endet dann am{" "}
        {formatDateTextLong(subscribedProduct.cancellationDate)}.
      </p>

      {buildNoticePeriodText(subscribedProduct, false)}
    </>
  );
}

const CancellationStepSubscriptions: React.FC<
  CancellationStepSubscriptionsProps
> = ({
  errors,
  subscribedProducts,
  selectedProducts,
  setSelectedProducts,
  canCancelCoopMembership,
  cancelCoopMembershipSelected,
  setCancelCoopMembershipSelected,
  canCancelAssociationMembership,
  cancelAssociationMembershipSelected,
  setCancelAssociationMembershipSelected,
  goToNextStep,
  solidarityContributionData,
  cancelSolidarityContribution,
  setCancelSolidarityContribution,
  trialPeriodIsFlexible,
  contactEmail,
  adminVersion,
}) => {
  function changeSelection(product: ProductForCancellation, selected: boolean) {
    if (selected && !selectedProducts.includes(product)) {
      setSelectedProducts([...selectedProducts, product]);
    } else if (!selected && selectedProducts.includes(product)) {
      setSelectedProducts(
        selectedProducts.filter((p: ProductForCancellation) => p !== product),
      );
    }
  }

  const negativeSolidarityMustBeCancelled =
    negativeSolidarityCancellationIsRequired(
      subscribedProducts,
      selectedProducts,
      canCancelAssociationMembership,
      cancelAssociationMembershipSelected,
      solidarityContributionData,
    );

  useEffect(() => {
    if (selectedProducts.length !== subscribedProducts.length) {
      setCancelAssociationMembershipSelected(false);
    }
  }, [selectedProducts, subscribedProducts]);

  return (
    <>
      <Modal.Body>
        <Form
          className={"d-flex flex-column gap-2"}
          id={"subscriptionCancellationModalForm"}
        >
          {errors.map((error, index) => (
            <div className={"text-danger"} key={index}>
              {error}
            </div>
          ))}

          <div>Welche Verträge möchtest du kündigen?</div>

          <Form.Text>
            {adminVersion ? (
              "Soll ein Vertrag früher enden, kannst du das unter „Mitglieder“ > „Verträge“ mit „Vertragsstart-anpassen/Sonderkündigung“ einstellen."
            ) : (
              <>
                Wenn du früher kündigen möchtest, wende dich bitte an die
                Verwaltung (
                <a href={`mailto:${contactEmail}`}>{contactEmail}</a>
                ).
              </>
            )}
          </Form.Text>

          {subscribedProducts.map(
            (subscribedProduct: ProductForCancellation) => {
              return (
                <Form.Group
                  key={subscribedProduct.product.id}
                  controlId={subscribedProduct.product.id}
                  className={"d-flex flex-row gap-2 align-items-center"}
                >
                  <Form.Check
                    onChange={(event) =>
                      changeSelection(subscribedProduct, event.target.checked)
                    }
                    required={false}
                    checked={selectedProducts.includes(subscribedProduct)}
                    label={getCheckboxLabelProduct(subscribedProduct)}
                    className={"mb-0"}
                  />
                  <TapirHelpButton
                    text={
                      adminVersion
                        ? buildHelpTextAdmin(
                            subscribedProduct,
                            trialPeriodIsFlexible,
                          )
                        : buildHelpTextMember(
                            subscribedProduct,
                            trialPeriodIsFlexible,
                          )
                    }
                    buttonSize={"sm"}
                  />
                </Form.Group>
              );
            },
          )}
          {solidarityContributionData?._exists && (
            <Form.Group controlId="cancelSolidarityContribution">
              <Form.Check
                onChange={(event) =>
                  setCancelSolidarityContribution(event.target.checked)
                }
                required={false}
                checked={
                  cancelSolidarityContribution ||
                  negativeSolidarityMustBeCancelled
                }
                disabled={negativeSolidarityMustBeCancelled}
                label={getCheckboxLabelSolidarityContribution(
                  solidarityContributionData,
                )}
              />
              {negativeSolidarityMustBeCancelled && (
                <Form.Text>
                  Der negative Solidarbeitrag wird automatisch mitgekündigt,
                  weil alle Verträge gekündigt werden.
                </Form.Text>
              )}
            </Form.Group>
          )}
          {canCancelCoopMembership && (
            <Form.Group controlId="cancelCoopMembership">
              <Form.Check
                onChange={(event) =>
                  setCancelCoopMembershipSelected(event.target.checked)
                }
                required={false}
                checked={cancelCoopMembershipSelected}
                label={"Beitrittserklärung zur Genossenschaft widerrufen"}
              />
            </Form.Group>
          )}
          {canCancelAssociationMembership && (
            <Form.Group controlId="cancelAssociationMembership">
              <Form.Check
                onChange={(event) =>
                  setCancelAssociationMembershipSelected(event.target.checked)
                }
                required={false}
                checked={cancelAssociationMembershipSelected}
                label={"Beitrittserklärung zum Verein widerrufen"}
                disabled={selectedProducts.length !== subscribedProducts.length}
              />
            </Form.Group>
          )}
        </Form>
      </Modal.Body>
      <Modal.Footer>
        <TapirButton
          variant={"outline-danger"}
          icon={"contract_delete"}
          text={"Weiter"}
          onClick={goToNextStep}
          disabled={
            !cancelCoopMembershipSelected &&
            !cancelSolidarityContribution &&
            !cancelAssociationMembershipSelected &&
            selectedProducts.length === 0
          }
        />
      </Modal.Footer>
    </>
  );
};

export default CancellationStepSubscriptions;
