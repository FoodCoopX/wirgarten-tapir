import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Modal, Spinner } from "react-bootstrap";
import {
  LegalStatusEnum,
  ProductForCancellation,
  SolidarityContributionCancellationData,
  SubscriptionsApi,
} from "../../api-client";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import { negativeSolidarityCancellationIsRequired } from "./negativeSolidarityCancellationIsRequired.ts";
import CancellationStepConfirmation from "./steps/CancellationStepConfirmation.tsx";
import CancellationStepReasons from "./steps/CancellationStepReasons.tsx";
import CancellationStepSubscriptions from "./steps/CancellationStepSubscriptions.tsx";

interface SubscriptionCancellationModalProps {
  onHide: () => void;
  show: boolean;
  memberId: string;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  adminVersion: boolean;
}

type CancellationStep = "subscriptions" | "reasons" | "confirmation";

const SubscriptionCancellationModal: React.FC<
  SubscriptionCancellationModalProps
> = ({ onHide, show, memberId, setToastDatas, adminVersion }) => {
  const api = useApi(SubscriptionsApi);
  const [subscribedProducts, setSubscribedProducts] = useState<
    ProductForCancellation[]
  >([]);
  const [solidarityContributionData, setSolidarityContributionData] =
    useState<SolidarityContributionCancellationData>();
  const [cancelSolidarityContribution, setCancelSolidarityContribution] =
    useState(false);

  const [legalStatus, setLegalStatus] = useState<LegalStatusEnum>();
  const [loading, setLoading] = useState(true);
  const [showConfirmationModal, setShowConfirmationModal] = useState(false);
  const [selectedProducts, setSelectedProducts] = useState<
    ProductForCancellation[]
  >([]);
  const [canCancelCoopMembership, setCanCancelCoopMembership] = useState(false);
  const [cancelCoopMembershipSelected, setCancelCoopMembershipSelected] =
    useState(false);
  const [canCancelAssociationMembership, setCanCancelAssociationMembership] =
    useState(false);
  const [
    cancelAssociationMembershipSelected,
    setCancelAssociationMembershipSelected,
  ] = useState(false);
  const [confirmationLoading, setConfirmationLoading] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [defaultCancellationReasons, setDefaultCancellationReasons] = useState<
    string[]
  >([]);
  const [currentStep, setCurrentStep] =
    useState<CancellationStep>("subscriptions");
  const [selectedCancellationReasons, setSelectedCancellationReasons] =
    useState<string[]>([]);
  const [customCancellationReason, setCustomCancellationReason] = useState<
    string | undefined
  >();
  const [trialPeriodDuration, setTrialPeriodDuration] = useState<number>();
  const [trialPeriodIsFlexible, setTrialPeriodIsFlexible] = useState(false);
  const [contactEmail, setContactEmail] = useState("");
  const solidarityContributionWillBeCancelled =
    cancelSolidarityContribution ||
    negativeSolidarityCancellationIsRequired(
      subscribedProducts,
      selectedProducts,
      canCancelAssociationMembership,
      cancelAssociationMembershipSelected,
      solidarityContributionData,
    );

  useEffect(() => {
    if (!show) {
      return;
    }

    setSelectedProducts([]);
    setErrors([]);
    setCurrentStep("subscriptions");

    setLoading(true);
    api
      .subscriptionsCancellationDataRetrieve({ memberId: memberId })
      .then((data) => {
        setSubscribedProducts(data.subscribedProducts);
        setCanCancelCoopMembership(data.canCancelCoopMembership);
        setCanCancelAssociationMembership(data.canCancelAssociationMembership);
        setLegalStatus(data.legalStatus);
        setDefaultCancellationReasons(data.defaultCancellationReasons);
        setSolidarityContributionData(data.solidarityContributionData);
        setTrialPeriodIsFlexible(data.trialPeriodIsFlexible);
        setContactEmail(data.contactEmail);
        if (data.showTrialPeriodHelpText) {
          setTrialPeriodDuration(data.trialPeriodDuration);
        }
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Kündigungsdaten",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }, [show]);

  function getMembershipText() {
    if (legalStatus === LegalStatusEnum.Association) {
      return "Beitrittserklärung zum Verein";
    }
    return "Beitrittserklärung zur Genossenschaft";
  }

  function onConfirm() {
    setConfirmationLoading(true);

    const productIds = selectedProducts.map(
      (productForCancellation) => productForCancellation.product.id!,
    );

    api
      .subscriptionsCancelSubscriptionsCreate({
        cancelSubscriptionsRequestRequest: {
          memberId: memberId,
          productIds: productIds,
          cancelCoopMembership: cancelCoopMembershipSelected,
          cancelAssociationMembership: cancelAssociationMembershipSelected,
          cancellationReasons: selectedCancellationReasons,
          customCancellationReason: customCancellationReason,
          cancelSolidarityContribution: solidarityContributionWillBeCancelled,
        },
      })
      .then((response) => {
        if (response.subscriptionsCancelled) {
          location.reload();
          setShowConfirmationModal(false);
          onHide();
        } else {
          setErrors(response.errors);
          setCurrentStep("subscriptions");
        }
      })
      .catch((error) =>
        handleRequestError(error, "Fehler beim Kündigen", setToastDatas),
      )
      .finally(() => setConfirmationLoading(false));
  }

  return (
    <Modal
      onHide={onHide}
      show={show && !showConfirmationModal}
      centered={true}
      size={"lg"}
    >
      <Modal.Header closeButton>
        <span
          className={
            "d-flex flex-row justify-content-between align-items-center"
          }
          style={{ width: "100%" }}
        >
          <Modal.Title>Verträge kündigen</Modal.Title>
          {trialPeriodDuration && (
            <TapirHelpButton
              text={
                "Um zu bestimmen, wann die Probezeit endet, werden die " +
                trialPeriodDuration +
                " Wochen ab dem Montag vor der ersten Abholung berechnet, nicht ab dem Vertragsstartdatum."
              }
            />
          )}
        </span>
      </Modal.Header>
      {loading ? (
        <>
          <Modal.Body>
            <Spinner />
          </Modal.Body>
          <Modal.Footer />
        </>
      ) : (
        <>
          {currentStep === "subscriptions" && (
            <CancellationStepSubscriptions
              errors={errors}
              subscribedProducts={subscribedProducts}
              selectedProducts={selectedProducts}
              setSelectedProducts={setSelectedProducts}
              canCancelCoopMembership={canCancelCoopMembership}
              cancelCoopMembershipSelected={cancelCoopMembershipSelected}
              setCancelCoopMembershipSelected={setCancelCoopMembershipSelected}
              canCancelAssociationMembership={canCancelAssociationMembership}
              cancelAssociationMembershipSelected={
                cancelAssociationMembershipSelected
              }
              setCancelAssociationMembershipSelected={
                setCancelAssociationMembershipSelected
              }
              goToNextStep={() => setCurrentStep("reasons")}
              solidarityContributionData={solidarityContributionData}
              cancelSolidarityContribution={cancelSolidarityContribution}
              setCancelSolidarityContribution={setCancelSolidarityContribution}
              trialPeriodIsFlexible={trialPeriodIsFlexible}
              contactEmail={contactEmail}
              adminVersion={adminVersion}
            />
          )}
          {currentStep === "reasons" && (
            <CancellationStepReasons
              goToNextStep={() => setCurrentStep("confirmation")}
              selectedCancellationReasons={selectedCancellationReasons}
              setSelectedCancellationReasons={setSelectedCancellationReasons}
              defaultCancellationReasons={defaultCancellationReasons}
              customCancellationReason={customCancellationReason}
              setCustomCancellationReason={setCustomCancellationReason}
              goToPreviousStep={() => setCurrentStep("subscriptions")}
              adminVersion={adminVersion}
            />
          )}
          {currentStep === "confirmation" && (
            <CancellationStepConfirmation
              selectedCancellationReasons={selectedCancellationReasons}
              selectedProducts={selectedProducts}
              onConfirm={onConfirm}
              cancelCoopMembershipSelected={cancelCoopMembershipSelected}
              cancelAssociationMembershipSelected={
                cancelAssociationMembershipSelected
              }
              cancelSolidarityContribution={
                solidarityContributionWillBeCancelled
              }
              solidarityContributionData={solidarityContributionData}
              customCancellationReasons={customCancellationReason}
              goToPreviousStep={() => setCurrentStep("reasons")}
              confirmationLoading={confirmationLoading}
              adminVersion={adminVersion}
            />
          )}
        </>
      )}
    </Modal>
  );
};

export default SubscriptionCancellationModal;
