import React, { useEffect, useMemo, useState } from "react";
import { Spinner } from "react-bootstrap";
import { v4 as uuidv4 } from "uuid";
import "../../tapir/core/static/core/bootstrap/5.3.8/css/bootstrap.min.css";
import "../../tapir/core/static/core/css/base.css";
import {
  AssociationDepositPaymentOptionEnum,
  AssociationMembershipType,
  BestellWizardApi,
  BestellWizardGrowingPeriodChoice,
  DeliveryAddressRequest,
  OrderConfirmationResponse,
  PublicPickupLocation,
  type PublicProductType,
  PublicWaitingListEntryDetails,
  WaitingListApi,
} from "../api-client";
import { BestellWizardSettings } from "../bestell_wizard/types/BestellWizardSettings.ts";
import { PersonalData } from "../bestell_wizard/types/PersonalData.ts";
import { ShoppingCart } from "../bestell_wizard/types/ShoppingCart.ts";
import { applyGrowingPeriod } from "../bestell_wizard/utils/applyGrowingPeriod.ts";
import { areAllOrderedProductsInWaitingList } from "../bestell_wizard/utils/areAllOrderedProductsInWaitingList.ts";
import { buildEmptySettings } from "../bestell_wizard/utils/buildEmptySettings.ts";
import { buildEmptyShoppingCart } from "../bestell_wizard/utils/buildEmptyShoppingCart.ts";
import { buildFilteredShoppingCart } from "../bestell_wizard/utils/buildFilteredShoppingCart.ts";
import { buildSettings } from "../bestell_wizard/utils/buildSettings.ts";
import { evaluateOrder } from "../bestell_wizard/utils/evaluateOrder.ts";
import { getEmptyPersonalData } from "../bestell_wizard/utils/getEmptyPersonalData.ts";
import { getMinimumNumberOfShares } from "../bestell_wizard/utils/getMinimumNumberOfShares.ts";
import { getTestPersonalData } from "../bestell_wizard/utils/getTestPersonalData.ts";
import { isAtLeastOneOrderedProductWithDelivery } from "../bestell_wizard/utils/isAtLeastOneOrderedProductWithDelivery.ts";
import { isAtLeastOneProductOrdered } from "../bestell_wizard/utils/isAtLeastOneProductOrdered.ts";
import { onGrowingPeriodSelected } from "../bestell_wizard/utils/onGrowingPeriodSelected.ts";
import { selectAllRequiredProductTypes } from "../bestell_wizard/utils/selectAllRequiredProductTypes.ts";
import { sortProductTypes } from "../bestell_wizard/utils/sortProductTypes.ts";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { addToast } from "../utils/addToast.ts";
import { fromApiDate } from "../utils/apiDate.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import BestellWizardMobileBase from "./components/BestellWizardMobileBase.tsx";
import Step10OrderSummary from "./steps/Step10OrderSummary.tsx";
import Step11Legal from "./steps/Step11Legal.tsx";
import Step12Channel from "./steps/Step12Channel.tsx";
import Step13Feedback from "./steps/Step13Feedback.tsx";
import Step14BConfirmationWaitingList from "./steps/Step14BConfirmationWaitingList.tsx";
import Step14Confirmation from "./steps/Step14Confirmation.tsx";
import Step1AWelcome from "./steps/Step1AWelcome.tsx";
import Step1BWelcome from "./steps/Step1BWelcome.tsx";
import Step2FirstName from "./steps/Step2FirstName.tsx";
import Step3BGrowingPeriodChoice from "./steps/Step3BGrowingPeriodChoice.tsx";
import Step3ProductTypesChoice from "./steps/Step3ProductTypesChoice.tsx";
import Step4BProductTypeOrder from "./steps/Step4BProductTypeOrder.tsx";
import Step5BDeliveryModeChoice from "./steps/Step5BDeliveryModeChoice.tsx";
import Step5CPickupLocationChoice from "./steps/Step5CPickupLocationChoice.tsx";
import Step5DHomeDeliveryChoice from "./steps/Step5DHomeDeliveryChoice.tsx";
import Step5EPickupLocationConfirmWaitingList from "./steps/Step5EPickupLocationConfirmWaitingList.tsx";
import Step6BAssociationMembership from "./steps/Step6BAssociationMembership.tsx";
import Step6BCoopShares from "./steps/Step6BCoopShares.tsx";
import Step6CCoopMemberNow from "./steps/Step6CCoopMemberNow.tsx";
import Step6DAssociationDeposit from "./steps/Step6DAssociationDeposit.tsx";
import Step7SolidarityContribution from "./steps/Step7SolidarityContribution.tsx";
import Step8BDeliveryAddress from "./steps/Step8BDeliveryAddress.tsx";
import Step8PersonalData from "./steps/Step8PersonalData.tsx";
import Step9BankingData from "./steps/Step9BankingData.tsx";
import StepGenericIntro from "./steps/StepGenericIntro.tsx";
import { DeliveryMode } from "./types/DeliveryMode.ts";
import { Phase } from "./types/Phase.ts";
import { PickupLocationTab } from "./types/PickupLocationTab.ts";
import { Step } from "./types/Step.ts";
import { buildSteps } from "./utils/buildSteps.ts";
import { getGrowingPeriodForWaitingListEntry } from "./utils/getGrowingPeriodForWaitingListEntry.ts";
import { getPhase } from "./utils/getPhase.ts";
import { getPickupLocationsForDeliveryMode } from "./utils/getPickupLocationsForDeliveryMode.ts";
import { getProductTypeByProductId } from "./utils/getProductTypeByProductId.ts";
import { getProductTypeFromStep } from "./utils/getProductTypeFromStep.ts";
import { getPublicPickupLocationById } from "./utils/getPublicPickupLocationById.ts";
import { getVisibleAssociationMembershipTypes } from "./utils/getVisibleAssociationMembershipTypes.ts";
import { isOrderWaitingListOnly } from "./utils/isOrderWaitingListOnly.ts";
import { isSolidarityContributionSkipped } from "./utils/isSolidarityContributionSkipped.ts";
import { updateWaitingList } from "./utils/updateWaitingList.ts";
import { willBecomeMemberNow } from "./utils/willBecomeMemberNow.ts";

interface BestellWizardMobileProps {
  combineShareSelection?: boolean;
  waitingListEntryDetails?: PublicWaitingListEntryDetails;
}

const BestellWizardMobile: React.FC<Readonly<BestellWizardMobileProps>> = ({
  combineShareSelection = false,
  waitingListEntryDetails,
}) => {
  const bestellWizardApi = useApi(BestellWizardApi);
  const waitingListApi = useApi(WaitingListApi);

  const [baseSettings, setBaseSettings] =
    useState<BestellWizardSettings>(buildEmptySettings());
  const [settingsLoaded, setSettingsLoaded] = useState(false);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [steps, setSteps] = useState<Step[]>(["loading"]);
  const [currentStep, setCurrentStep] = useState<Step>("loading");
  const [phases, setPhases] = useState<Phase[]>([]);
  const [personalData, setPersonalData] = useState<PersonalData>(
    getEmptyPersonalData(),
  );
  const [selectedProductTypes, setSelectedProductTypes] = useState<
    PublicProductType[]
  >([]);
  const [shoppingCart, setShoppingCart] = useState<ShoppingCart>({});
  const [investingMembership, setInvestingMembership] = useState(false);

  const [selectedPickupLocations, setSelectedPickupLocations] = useState<
    PublicPickupLocation[]
  >([]);
  const [pickupLocationsWithCapacityFull, setPickupLocationsWithCapacityFull] =
    useState<Set<PublicPickupLocation>>(new Set<PublicPickupLocation>());
  const [associationDepositAmount, setAssociationDepositAmount] = useState<
    number | null
  >(null);
  const [associationDepositPaymentOption, setAssociationDepositPaymentOption] =
    useState<AssociationDepositPaymentOptionEnum>(
      AssociationDepositPaymentOptionEnum.Once,
    );
  const [selectedNumberOfCoopShares, setSelectedNumberOfCoopShares] =
    useState(0);
  const [statuteAccepted, setStatuteAccepted] = useState(false);
  const [studentStatusEnabled, setStudentStatusEnabled] = useState(false);
  const [payCoopSharesInInstalments, setPayCoopSharesInInstalments] =
    useState(false);
  const [sepaAllowed, setSepaAllowed] = useState(false);
  const [contractAccepted, setContractAccepted] = useState(false);
  const [
    firstDeliveryDatesByPickupLocationAndProductType,
    setFirstDeliveryDatesByPickupLocationAndProductType,
  ] = useState<{ [key: string]: { [key: string]: string } }>({});
  const [cancellationPolicyRead, setCancellationPolicyRead] = useState(false);
  const [privacyPolicyRead, setPrivacyPolicyRead] = useState(false);
  const [selectedDistributionChannels, setSelectedDistributionChannels] =
    useState<Set<string>>(new Set<string>());
  const [solidarityContribution, setSolidarityContribution] = useState(0);
  const [emailAddressAlreadyInUse, setEmailAddressAlreadyInUse] =
    useState(false);
  const [emailAddressAlreadyInUseLoading, setEmailAddressAlreadyInUseLoading] =
    useState(false);
  const [orderEvaluationLoading, setOrderEvaluationLoading] = useState(false);
  const [productIdsOverCapacity, setProductIdsOverCapacity] = useState<
    string[]
  >([]);
  const [productTypeIdsOverCapacity, setProductTypeIdsOverCapacity] = useState<
    string[]
  >([]);
  const [productTypesInWaitingList, setProductTypesInWaitingList] = useState<
    Set<PublicProductType>
  >(new Set<PublicProductType>());
  const [memberNowChoice, setMemberNowChoice] = useState<boolean | null>(null);
  const [currentPickupLocationTab, setCurrentPickupLocationTab] =
    useState<PickupLocationTab>("map");
  const [selectedGrowingPeriod, setSelectedGrowingPeriod] =
    useState<BestellWizardGrowingPeriodChoice>();
  const settings = useMemo(
    () => applyGrowingPeriod(baseSettings, selectedGrowingPeriod),
    [baseSettings, selectedGrowingPeriod],
  );
  const minimumNumberOfShares = useMemo(
    () =>
      getMinimumNumberOfShares(
        settings,
        shoppingCart,
        productTypesInWaitingList,
      ),
    [settings, shoppingCart, productTypesInWaitingList],
  );
  const contractStartDate = useMemo(
    () =>
      selectedGrowingPeriod
        ? fromApiDate(selectedGrowingPeriod.contractStartDate)
        : new Date(),
    [selectedGrowingPeriod],
  );
  const [confirmOrderLoading, setConfirmOrderLoading] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [
    selectedAssociationMembershipType,
    setSelectedAssociationMembershipType,
  ] = useState<AssociationMembershipType>();
  const [deliveryMode, setDeliveryMode] = useState<DeliveryMode>("pickup");
  const [deliveryAddress, setDeliveryAddress] =
    useState<DeliveryAddressRequest>({
      sameAsBillingAddress: true,
      street: "",
      street2: "",
      postcode: "",
      city: "",
      country: "DE",
      dropOffLocation: "",
    });

  const combinedShareSelection =
    combineShareSelection &&
    waitingListEntryDetails === undefined &&
    settings.productTypes.length > 0 &&
    settings.productTypes.every(
      (type) =>
        type.singleSubscriptionOnly &&
        (!type.mustBeSubscribedTo ||
          type.products.some((product) => !product.hiddenInBestellWizard)),
    );
  const becomeMemberNow =
    combinedShareSelection &&
    !settings.associationsAllowInvestingMembership &&
    areAllOrderedProductsInWaitingList(shoppingCart, productTypesInWaitingList)
      ? false
      : memberNowChoice;

  useEffect(() => {
    bestellWizardApi
      .bestellWizardApiBestellWizardBaseDataRetrieve()
      .then((baseData) => {
        const initialGrowingPeriod = waitingListEntryDetails
          ? getGrowingPeriodForWaitingListEntry(
              baseData.growingPeriodChoices,
              waitingListEntryDetails,
            )
          : baseData.growingPeriodChoices[0];
        const newSettings = applyGrowingPeriod(
          buildSettings(baseData),
          initialGrowingPeriod,
        );
        if (waitingListEntryDetails) {
          newSettings.forceWaitingList = false;
        }
        setBaseSettings(newSettings);
        setSettingsLoaded(true);
        setSelectedProductTypes(
          newSettings.introEnabled ? [] : newSettings.productTypes,
        );
        if (waitingListEntryDetails) {
          setShoppingCart(
            buildShoppingCartFromWaitingListEntry(
              newSettings,
              waitingListEntryDetails,
              setSelectedProductTypes,
            ),
          );

          const productTypesFromWishes = (
            waitingListEntryDetails.productWishes ?? []
          )
            .map((productWish) =>
              getProductTypeByProductId(productWish.product.id!, newSettings),
            )
            .filter((productType) => productType !== undefined);
          setSelectedProductTypes(
            sortProductTypes([...new Set(productTypesFromWishes)]),
          );
        } else {
          setShoppingCart(buildEmptyShoppingCart(newSettings.productTypes));
        }

        personalData.paymentRhythm = baseData.defaultPaymentRhythm;

        if (waitingListEntryDetails) {
          personalData.firstName = waitingListEntryDetails.firstName;
          personalData.lastName = waitingListEntryDetails.lastName;
          personalData.email = waitingListEntryDetails.email;
          personalData.emailConfirm = waitingListEntryDetails.email;
          personalData.phoneNumber = waitingListEntryDetails.phoneNumber;
          personalData.street = waitingListEntryDetails.street;
          personalData.street2 = waitingListEntryDetails.street2;
          personalData.postcode = waitingListEntryDetails.postcode;
          personalData.city = waitingListEntryDetails.city;
          personalData.pseudonym = waitingListEntryDetails.pseudonym;
          personalData.iban = waitingListEntryDetails.iban ?? "";
          personalData.accountOwner =
            waitingListEntryDetails.accountOwner ?? "";
          personalData.paymentRhythm =
            waitingListEntryDetails.paymentRhythm ??
            baseData.defaultPaymentRhythm;

          setSelectedPickupLocations(
            (waitingListEntryDetails.pickupLocationWishes ?? [])
              .map((pickupLocation) =>
                getPublicPickupLocationById(pickupLocation.id, newSettings),
              )
              .filter((pl) => pl !== undefined),
          );
          if (
            waitingListEntryDetails.pickupLocationWishes?.[0]?.isHomeDelivery
          ) {
            setDeliveryMode("home_delivery");
          }
        }

        setPersonalData({ ...personalData });

        if (initialGrowingPeriod) {
          setSelectedGrowingPeriod(initialGrowingPeriod);
        }

        setSolidarityContribution(settings.solidarityContributionDefault);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der BestellWizard",
          setToastDatas,
        ),
      );
  }, []);

  useEffect(() => {
    if (!selectedGrowingPeriod) {
      return;
    }

    if (waitingListEntryDetails !== undefined) {
      return;
    }

    if (!settings.introEnabled) {
      setSelectedProductTypes(selectedGrowingPeriod.productTypes);
    } else if (investingMembership) {
      setSelectedProductTypes([]);
    } else {
      selectAllRequiredProductTypes(
        selectedGrowingPeriod.productTypes,
        [],
        setSelectedProductTypes,
      );
    }
  }, [selectedGrowingPeriod]);

  useEffect(() => {
    function handleBeforeUnload(event: BeforeUnloadEvent) {
      if (
        isAtLeastOneProductOrdered(shoppingCart) &&
        currentStep !== steps.at(-1)
      ) {
        event.preventDefault();
      }
    }

    addEventListener("beforeunload", handleBeforeUnload);

    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [shoppingCart, currentStep]);

  useEffect(() => {
    const element = document.getElementById(currentStep);
    element?.scrollIntoView({
      behavior: "smooth",
    });
  }, [currentStep, steps]);

  function onWindowResize() {
    const element = document.getElementById(currentStep);
    element?.scrollIntoView({
      behavior: "instant",
    });
  }

  useEffect(() => {
    window.addEventListener("resize", onWindowResize, { capture: false });
  }, [onWindowResize]);

  useEffect(() => {
    if (!settingsLoaded) return;
    const newSteps = buildStepsFor(deliveryMode, selectedPickupLocations);

    setSteps(newSteps);
    if (waitingListEntryDetails) {
      const index = newSteps.indexOf("2_first_name");
      setCurrentStep(newSteps[index + 1]);
    } else if (!newSteps.includes(currentStep)) {
      setCurrentStep(newSteps[0]);
    }
  }, [
    settings,
    selectedProductTypes,
    shoppingCart,
    studentStatusEnabled,
    becomeMemberNow,
    productTypesInWaitingList,
    selectedPickupLocations,
    pickupLocationsWithCapacityFull,
    deliveryMode,
    waitingListEntryDetails,
  ]);

  useEffect(() => {
    const newPhases: Phase[] = [];
    for (const step of steps) {
      const stepPhase = getPhase(step);
      if (!newPhases.includes(stepPhase)) {
        newPhases.push(stepPhase);
      }
    }
    setPhases(newPhases);
  }, [steps, currentStep, shoppingCart, settings]);

  useEffect(() => {
    if (!selectedGrowingPeriod) {
      return;
    }

    let ignore = false;
    evaluateOrder(
      bestellWizardApi,
      shoppingCart,
      selectedGrowingPeriod,
      settings.pickupLocations,
      waitingListEntryDetails !== undefined,
      setOrderEvaluationLoading,
      setProductIdsOverCapacity,
      setProductTypeIdsOverCapacity,
      setPickupLocationsWithCapacityFull,
      setFirstDeliveryDatesByPickupLocationAndProductType,
      setToastDatas,
      () => ignore,
    );

    return () => {
      ignore = true;
    };
  }, [shoppingCart, selectedGrowingPeriod]);

  useEffect(() => {
    setSelectedNumberOfCoopShares(minimumNumberOfShares);
  }, [minimumNumberOfShares]);

  useEffect(() => {
    if (waitingListEntryDetails !== undefined) {
      return;
    }

    updateWaitingList(
      selectedPickupLocations,
      pickupLocationsWithCapacityFull,
      settings,
      shoppingCart,
      productTypeIdsOverCapacity,
      productIdsOverCapacity,
      setProductTypesInWaitingList,
    );
  }, [
    settings,
    productTypeIdsOverCapacity,
    productIdsOverCapacity,
    pickupLocationsWithCapacityFull,
    selectedPickupLocations,
    shoppingCart,
    waitingListEntryDetails,
  ]);

  useEffect(() => {
    setMemberNowChoice(null);
  }, [shoppingCart]);

  function buildShoppingCartFromWaitingListEntry(
    settings: BestellWizardSettings,
    waitingListEntryDetails: PublicWaitingListEntryDetails,
    setSelectedProductTypes: (types: PublicProductType[]) => void,
  ) {
    const newShoppingCart = buildEmptyShoppingCart(settings.productTypes);
    const selectedProductTypes = new Set<PublicProductType>();
    for (const wish of waitingListEntryDetails.productWishes ?? []) {
      newShoppingCart[wish.product.id!] = wish.quantity;

      const publicProductType = getProductTypeByProductId(
        wish.product.id!,
        settings,
      );
      if (publicProductType) {
        selectedProductTypes.add(publicProductType);
      }
    }
    setSelectedProductTypes(sortProductTypes([...selectedProductTypes]));
    return newShoppingCart;
  }

  function buildStepsFor(
    deliveryMode: DeliveryMode,
    selectedPickupLocations: PublicPickupLocation[],
  ) {
    return buildSteps(
      settings,
      selectedProductTypes,
      shoppingCart,
      becomeMemberNow,
      productTypesInWaitingList,
      selectedPickupLocations,
      pickupLocationsWithCapacityFull,
      deliveryMode,
      combinedShareSelection,
      waitingListEntryDetails,
    );
  }

  function onDeliveryModeChosen(newDeliveryMode: DeliveryMode) {
    let newSelection = selectedPickupLocations;
    if (newDeliveryMode !== deliveryMode) {
      const locations = getPickupLocationsForDeliveryMode(
        settings.pickupLocations,
        newDeliveryMode,
      );
      newSelection =
        newDeliveryMode === "home_delivery" && locations.length === 1
          ? locations
          : [];
    }
    setDeliveryMode(newDeliveryMode);
    setSelectedPickupLocations(newSelection);

    const newSteps = buildStepsFor(newDeliveryMode, newSelection);
    setCurrentStep(newSteps[newSteps.indexOf("5b_delivery_mode_choice") + 1]);
  }

  function goToNextStep() {
    const currentIndex = steps.indexOf(currentStep);
    if (currentIndex + 1 >= steps.length) {
      return;
    }

    setCurrentStep(steps[steps.indexOf(currentStep) + 1]);
  }

  function setTestData() {
    setPersonalData(getTestPersonalData());
    setSelectedProductTypes(selectedGrowingPeriod?.productTypes ?? []);
    const newShoppingCart: ShoppingCart = {};
    for (const productType of selectedGrowingPeriod?.productTypes ??
      settings.productTypes) {
      for (const product of productType.products) {
        newShoppingCart[product.id!] = 1;
      }
    }
    setShoppingCart(newShoppingCart);
    setSelectedPickupLocations([
      getPickupLocationsForDeliveryMode(
        settings.pickupLocations,
        deliveryMode,
      )[0],
    ]);
    switch (settings.legalStatus) {
      case "coop":
        setSelectedNumberOfCoopShares(7);
        break;
      case "association":
        setSelectedAssociationMembershipType(
          getVisibleAssociationMembershipTypes(
            settings.associationMembershipTypes,
          )[0],
        );
    }
    setSepaAllowed(true);
    setContractAccepted(true);
    setStatuteAccepted(true);
    setCancellationPolicyRead(true);
    setPrivacyPolicyRead(true);
  }

  function isPayingCoopSharesInInstalments() {
    // The minimum can change after the choice was made, for example if the shopping cart changes
    return (
      payCoopSharesInInstalments &&
      !studentStatusEnabled &&
      selectedNumberOfCoopShares === minimumNumberOfShares
    );
  }

  function getEffectiveSolidarityContribution() {
    if (
      isSolidarityContributionSkipped(
        settings,
        shoppingCart,
        productTypesInWaitingList,
        becomeMemberNow,
        waitingListEntryDetails,
      )
    ) {
      return 0;
    }
    return solidarityContribution;
  }

  function onConfirmOrder() {
    setConfirmOrderLoading(true);

    if (waitingListEntryDetails !== undefined) {
      waitingListApi
        .waitingListApiPublicConfirmWaitingListEntryCreate({
          publicConfirmWaitingListEntryRequestRequest: {
            entryId: waitingListEntryDetails.entryId,
            associationDepositAmount: selectedDepositAmount ?? 0,
            associationDepositPaymentOption: selectedDepositPaymentOption,
            accountOwner: personalData.accountOwner,
            contractAccepted:
              contractAccepted || waitingListEntryDetails.memberAlreadyExists,
            iban: personalData.iban,
            sepaAllowed:
              sepaAllowed || waitingListEntryDetails.memberAlreadyExists,
            linkKey: waitingListEntryDetails.linkKey,
            numberOfCoopShares: selectedNumberOfCoopShares,
            payCoopSharesInInstalments: isPayingCoopSharesInInstalments(),
            paymentRhythm: personalData.paymentRhythm,
            solidarityContribution: solidarityContribution,
            associationMembershipTypeId:
              selectedAssociationMembershipType?.id ?? null,
          },
        })
        .then(handleOrderResponse)
        .catch((error) => {
          handleRequestError(
            error,
            "Fehler bei der Bestätigung der Warteliste-Eintrag",
            setToastDatas,
          );
        })
        .finally(() => setConfirmOrderLoading(false));
      return;
    }

    bestellWizardApi
      .bestellWizardBestellWizardConfirmOrderCreate({
        bestellWizardConfirmOrderRequestRequest: {
          personalData: {
            accountOwner: personalData.accountOwner,
            city: personalData.city,
            country: personalData.country,
            email: personalData.email,
            iban: personalData.iban,
            firstName: personalData.firstName,
            lastName: personalData.lastName,
            phoneNumber: personalData.phoneNumber,
            postcode: personalData.postcode,
            street: personalData.street,
            street2: personalData.street2,
            pseudonym: personalData.pseudonym,
          },
          sepaAllowed: sepaAllowed,
          contractAccepted: contractAccepted,
          statuteAccepted: statuteAccepted,
          numberOfCoopShares: selectedNumberOfCoopShares,
          payCoopSharesInInstalments: isPayingCoopSharesInInstalments(),
          pickupLocationIds: selectedPickupLocations.map(
            (locations) => locations.id,
          ),
          shoppingCartOrder: buildFilteredShoppingCart(
            shoppingCart,
            false,
            productTypesInWaitingList,
          ),
          shoppingCartWaitingList: buildFilteredShoppingCart(
            shoppingCart,
            true,
            productTypesInWaitingList,
          ),
          studentStatusEnabled: studentStatusEnabled,
          paymentRhythm: personalData.paymentRhythm,
          becomeMemberNow: willBecomeMemberNow(settings, becomeMemberNow),
          privacyPolicyRead: privacyPolicyRead,
          cancellationPolicyRead: cancellationPolicyRead,
          growingPeriodId: selectedGrowingPeriod!.id!,
          solidarityContribution: getEffectiveSolidarityContribution(),
          distributionChannels: [...selectedDistributionChannels],
          feedback: feedback,
          associationMembershipTypeId: selectedAssociationMembershipType?.id,
          deliveryAddress: selectedPickupLocations.some(
            (pickupLocation) => pickupLocation.isHomeDelivery,
          )
            ? deliveryAddress
            : undefined,
          associationDepositAmount: selectedDepositAmount ?? 0,
          associationDepositPaymentOption: selectedDepositPaymentOption,
        },
      })
      .then(handleOrderResponse)
      .catch((error) => {
        handleRequestError(
          error,
          "Fehler bei der Bestätigung der Bestellung",
          setToastDatas,
        );
      })
      .finally(() => setConfirmOrderLoading(false));
  }

  function handleOrderResponse(response: OrderConfirmationResponse) {
    if (!response.orderConfirmed) {
      addToast(
        {
          title: "Fehler beim Bestellen",
          message: response.error ?? undefined,
          variant: "danger",
          id: uuidv4(),
        },
        setToastDatas,
      );
      return;
    }

    if (
      isOrderWaitingListOnly(
        settings,
        shoppingCart,
        productTypesInWaitingList,
        becomeMemberNow,
      )
    ) {
      setCurrentStep("14b_confirmation_waiting_list");
    } else {
      setCurrentStep("14_confirmation");
    }
  }

  function goToProductTypeStep(productType: PublicProductType) {
    if (combinedShareSelection) {
      setCurrentStep("3_product_type_choice");
      return;
    }
    if (!selectedProductTypes.includes(productType)) {
      setSelectedProductTypes([...selectedProductTypes, productType]);
    }
    setCurrentStep(`${productType.id!}_order`);
  }

  const hasDepositStep = steps.includes("6d_association_deposit");
  const selectedDepositAmount = hasDepositStep
    ? associationDepositAmount
    : null;
  const selectedDepositPaymentOption = hasDepositStep
    ? associationDepositPaymentOption
    : AssociationDepositPaymentOptionEnum.Once;

  function getStepComponent(step: Step) {
    switch (step) {
      case "1a_welcome":
        return (
          <Step1AWelcome
            goToNextStep={goToNextStep}
            settings={settings}
            stepActive={step === currentStep}
          />
        );
      case "1b_welcome_waiting_list":
        return (
          <Step1BWelcome goToNextStep={goToNextStep} settings={settings} />
        );
      case "2_first_name":
        return (
          <Step2FirstName
            goToNextStep={goToNextStep}
            personalData={personalData}
            setPersonalData={setPersonalData}
            settings={settings}
            stepActive={currentStep === step}
          />
        );
      case "3_product_type_choice":
        return (
          <Step3ProductTypesChoice
            goToNextStep={goToNextStep}
            settings={settings}
            firstName={personalData.firstName}
            selectedProductTypes={selectedProductTypes}
            setSelectedProductTypes={setSelectedProductTypes}
            investingMembership={investingMembership}
            setInvestingMembership={setInvestingMembership}
            setShoppingCart={(cart) => {
              setShoppingCart(cart);
              if (
                combinedShareSelection &&
                !isAtLeastOneOrderedProductWithDelivery(
                  cart,
                  settings.productTypes,
                )
              ) {
                setSelectedPickupLocations([]);
                setDeliveryMode("pickup");
              }
            }}
            shoppingCart={shoppingCart}
            combinedShareSelection={combinedShareSelection}
            checkingCapacities={orderEvaluationLoading}
            productTypesInWaitingList={productTypesInWaitingList}
            stepActive={step === currentStep}
          />
        );
      case "3b_growing_period_choice":
        return (
          <Step3BGrowingPeriodChoice
            goToNextStep={goToNextStep}
            settings={settings}
            selectedGrowingPeriod={selectedGrowingPeriod}
            onGrowingPeriodSelected={(growingPeriod) =>
              onGrowingPeriodSelected(
                growingPeriod,
                shoppingCart,
                setSelectedGrowingPeriod,
                setSelectedPickupLocations,
                setShoppingCart,
              )
            }
            stepActive={step === currentStep}
          />
        );
      case "5a_pickup_location_intro":
        return (
          <StepGenericIntro
            content={{
              text: settings.strings.step5aText,
            }}
            goToNextStep={goToNextStep}
            stepActive={step === currentStep}
          />
        );
      case "5b_delivery_mode_choice":
        return (
          <Step5BDeliveryModeChoice
            settings={settings}
            onDeliveryModeChosen={onDeliveryModeChosen}
          />
        );
      case "5d_home_delivery_choice":
        return (
          <Step5DHomeDeliveryChoice
            settings={settings}
            selectedPickupLocations={selectedPickupLocations}
            setSelectedPickupLocations={setSelectedPickupLocations}
            pickupLocationsCapacityCheckLoading={orderEvaluationLoading}
            pickupLocationsWithCapacityFull={pickupLocationsWithCapacityFull}
            goToNextStep={goToNextStep}
            firstDeliveryDatesByPickupLocationAndProductType={
              firstDeliveryDatesByPickupLocationAndProductType
            }
            stepActive={currentStep === step}
            productTypesInWaitingList={productTypesInWaitingList}
            shoppingCart={shoppingCart}
            productTypeIdsOverCapacity={productTypeIdsOverCapacity}
            productIdsOverCapacity={productIdsOverCapacity}
            changesDisabled={
              (waitingListEntryDetails?.pickupLocationWishes ?? []).length > 0
            }
          />
        );
      case "5c_pickup_location_choice":
        return (
          <Step5CPickupLocationChoice
            settings={settings}
            selectedPickupLocations={selectedPickupLocations}
            setSelectedPickupLocations={setSelectedPickupLocations}
            pickupLocationsCapacityCheckLoading={orderEvaluationLoading}
            pickupLocationsWithCapacityFull={pickupLocationsWithCapacityFull}
            goToNextStep={goToNextStep}
            stepIsActive={step === "5c_pickup_location_choice"}
            firstDeliveryDatesByPickupLocationAndProductType={
              firstDeliveryDatesByPickupLocationAndProductType
            }
            stepActive={currentStep === step}
            productTypesInWaitingList={productTypesInWaitingList}
            shoppingCart={shoppingCart}
            currentTab={currentPickupLocationTab}
            setCurrentTab={setCurrentPickupLocationTab}
            productTypeIdsOverCapacity={productTypeIdsOverCapacity}
            productIdsOverCapacity={productIdsOverCapacity}
            isOrderStep={false}
            orderLoading={false}
            changesDisabled={
              (waitingListEntryDetails?.pickupLocationWishes ?? []).length > 0
            }
          />
        );
      case "5e_pickup_location_confirm_waiting_list":
        return (
          <Step5EPickupLocationConfirmWaitingList
            settings={settings}
            setCurrentStep={setCurrentStep}
            goToNextStep={goToNextStep}
            setCurrentTab={setCurrentPickupLocationTab}
            pickupLocationChoiceStep={
              deliveryMode === "home_delivery"
                ? "5d_home_delivery_choice"
                : "5c_pickup_location_choice"
            }
          />
        );
      case "6a_coop_intro":
        return (
          <StepGenericIntro
            goToNextStep={goToNextStep}
            content={{
              text: settings.strings.step6aText,
            }}
            stepActive={step === currentStep}
          />
        );
      case "6b_coop_shares":
        return (
          <Step6BCoopShares
            goToNextStep={goToNextStep}
            settings={settings}
            selectedNumberOfCoopShares={selectedNumberOfCoopShares}
            setSelectedNumberOfCoopShares={setSelectedNumberOfCoopShares}
            minimumNumberOfShares={minimumNumberOfShares}
            studentStatusEnabled={studentStatusEnabled}
            setStudentStatusEnabled={setStudentStatusEnabled}
            statuteAccepted={statuteAccepted}
            setStatuteAccepted={setStatuteAccepted}
            stepActive={currentStep === step}
            isOrderStep={false}
            orderLoading={false}
            canChangeNumberOfShares={
              !waitingListEntryDetails?.memberAlreadyExists
            }
            forceHideStudentCheckbox={!isAtLeastOneProductOrdered(shoppingCart)}
            payInInstalments={payCoopSharesInInstalments}
            setPayInInstalments={setPayCoopSharesInInstalments}
          />
        );
      case "6d_association_deposit":
        return (
          <Step6DAssociationDeposit
            settings={settings}
            depositRequired={
              settings.associationDeposit.depositRequiredForSupportingMembers ||
              isAtLeastOneProductOrdered(shoppingCart)
            }
            amount={associationDepositAmount}
            paymentOption={associationDepositPaymentOption}
            setPaymentOption={setAssociationDepositPaymentOption}
            setAmount={setAssociationDepositAmount}
            stepActive={currentStep === step}
            goToNextStep={goToNextStep}
          />
        );
      case "6b_association_membership":
        return (
          <Step6BAssociationMembership
            goToNextStep={goToNextStep}
            settings={settings}
            selectedAssociationMembershipType={
              selectedAssociationMembershipType
            }
            setSelectedAssociationMembershipType={
              setSelectedAssociationMembershipType
            }
            contractStartDate={contractStartDate}
            stepActive={currentStep === step}
            isOrderStep={false}
          />
        );
      case "6c_coop_member_now":
        return (
          <Step6CCoopMemberNow
            settings={settings}
            setCurrentStep={setCurrentStep}
            setBecomeMemberNow={setMemberNowChoice}
          />
        );
      case "7_solidarity_contribution":
        return (
          <Step7SolidarityContribution
            settings={settings}
            goToNextStep={goToNextStep}
            setSolidarityContribution={setSolidarityContribution}
            solidarityContribution={solidarityContribution}
            stepActive={currentStep === step}
            shoppingCart={shoppingCart}
            productTypesInWaitingList={productTypesInWaitingList}
            associationMembershipType={selectedAssociationMembershipType}
            contractStartDate={contractStartDate}
          />
        );
      case "8_personal_data":
        return (
          <Step8PersonalData
            settings={settings}
            goToNextStep={goToNextStep}
            personalData={personalData}
            setPersonalData={setPersonalData}
            stepActive={currentStep === step}
            emailAddressAlreadyInUse={emailAddressAlreadyInUse}
            setEmailAddressAlreadyInUse={setEmailAddressAlreadyInUse}
            emailAddressAlreadyInUseLoading={emailAddressAlreadyInUseLoading}
            setEmailAddressAlreadyInUseLoading={
              setEmailAddressAlreadyInUseLoading
            }
            setToastDatas={setToastDatas}
            changesDisabled={waitingListEntryDetails !== undefined}
          />
        );
      case "8b_delivery_address":
        return (
          <Step8BDeliveryAddress
            settings={settings}
            goToNextStep={goToNextStep}
            deliveryAddress={deliveryAddress}
            setDeliveryAddress={setDeliveryAddress}
            stepActive={currentStep === step}
          />
        );
      case "9_banking_data":
        return (
          <Step9BankingData
            goToNextStep={goToNextStep}
            personalData={personalData}
            setPersonalData={setPersonalData}
            sepaAllowed={sepaAllowed}
            setSepaAllowed={setSepaAllowed}
            contractAccepted={contractAccepted}
            setContractAccepted={setContractAccepted}
            settings={settings}
            shoppingCart={shoppingCart}
            solidarityContribution={getEffectiveSolidarityContribution()}
            stepActive={currentStep === step}
            productTypesInWaitingList={productTypesInWaitingList}
            isOrderStep={false}
            orderLoading={false}
            canChangePaymentRhythm={true}
            autoFillAccountOwnerFromName={true}
          />
        );
      case "10_summary":
        return (
          <Step10OrderSummary
            associationDepositAmount={selectedDepositAmount}
            associationDepositPaymentOption={selectedDepositPaymentOption}
            goToNextStep={goToNextStep}
            settings={settings}
            studentStatusEnabled={studentStatusEnabled}
            numberOfCoopShares={selectedNumberOfCoopShares}
            payCoopSharesInInstalments={isPayingCoopSharesInInstalments()}
            shoppingCart={shoppingCart}
            contractStartDate={contractStartDate}
            firstDeliveryDatesByPickupLocationAndProductType={
              firstDeliveryDatesByPickupLocationAndProductType
            }
            goToProductTypeStep={goToProductTypeStep}
            selectedPickupLocations={selectedPickupLocations}
            solidarityContribution={getEffectiveSolidarityContribution()}
            personalData={personalData}
            productTypesInWaitingList={productTypesInWaitingList}
            becomeMemberNow={becomeMemberNow}
            pickupLocationsWithCapacityFull={pickupLocationsWithCapacityFull}
            confirmOrderLoading={confirmOrderLoading}
            isOrderStep={waitingListEntryDetails !== undefined}
            confirmOrder={onConfirmOrder}
            waitingListEntryDetails={waitingListEntryDetails}
            associationMembershipType={selectedAssociationMembershipType}
            selectedGrowingPeriod={selectedGrowingPeriod}
            hideTrialPeriod={false}
            stepActive={step === currentStep}
            setCurrentStep={setCurrentStep}
            deliveryAddress={deliveryAddress}
          />
        );
      case "11_legal":
        return (
          <Step11Legal
            goToNextStep={goToNextStep}
            settings={settings}
            cancellationPolicyRead={cancellationPolicyRead}
            setCancellationPolicyRead={setCancellationPolicyRead}
            privacyPolicyRead={privacyPolicyRead}
            setPrivacyPolicyRead={setPrivacyPolicyRead}
            stepActive={step === currentStep}
            productTypesInWaitingList={productTypesInWaitingList}
            shoppingCart={shoppingCart}
            solidarityContribution={getEffectiveSolidarityContribution()}
            isOrderStep={false}
          />
        );
      case "12_channel":
        return (
          <Step12Channel
            goToNextStep={goToNextStep}
            settings={settings}
            selectedDistributionChannels={selectedDistributionChannels}
            setSelectedDistributionChannels={setSelectedDistributionChannels}
            confirmOrder={
              settings.feedbackStepEnabled ? undefined : onConfirmOrder
            }
            confirmOrderLoading={
              settings.feedbackStepEnabled ? false : confirmOrderLoading
            }
            stepActive={step === currentStep}
          />
        );
      case "13_feedback":
        return (
          <Step13Feedback
            goToNextStep={goToNextStep}
            settings={settings}
            confirmOrder={onConfirmOrder}
            confirmOrderLoading={confirmOrderLoading}
            feedback={feedback}
            setFeedback={setFeedback}
            stepActive={step === currentStep}
          />
        );
      case "14_confirmation":
        return (
          <Step14Confirmation
            settings={settings}
            memberMail={personalData.email}
          />
        );
      case "14b_confirmation_waiting_list":
        return (
          <Step14BConfirmationWaitingList
            settings={settings}
            memberMail={personalData.email}
          />
        );
      case "loading":
        return (
          <div
            style={{ width: "100%", height: "100%" }}
            className={"d-flex justify-content-center align-items-center"}
          >
            <Spinner />
          </div>
        );
      default: {
        // If the step is not one of the predefined ones, then it's a product type step
        const [productType, subStep] = getProductTypeFromStep(step, settings);
        if (productType === undefined) {
          return <div>Fehler: ungültiges Schritt {step}</div>;
        }
        switch (subStep) {
          case "intro":
            return (
              <StepGenericIntro
                content={{
                  text: productType.descriptionBestellwizardLong,
                  accordions: productType.accordions,
                }}
                goToNextStep={goToNextStep}
                stepActive={step === currentStep}
              />
            );
          case "order":
            return (
              <Step4BProductTypeOrder
                settings={settings}
                productType={productType}
                goToNextStep={goToNextStep}
                shoppingCart={shoppingCart}
                setShoppingCart={setShoppingCart}
                stepActive={step === currentStep}
                checkingCapacities={orderEvaluationLoading}
                productTypeIdsOverCapacity={productTypeIdsOverCapacity}
                productIdsOverCapacity={productIdsOverCapacity}
                waitingListLinkConfirmationModeEnabled={
                  waitingListEntryDetails !== undefined
                }
                waitingListEntryDetails={waitingListEntryDetails}
                productTypesInWaitingList={productTypesInWaitingList}
                isOrderStep={false}
                orderLoading={false}
              />
            );
        }
      }
    }
  }

  return (
    <BestellWizardMobileBase
      settings={settings}
      steps={steps}
      currentStep={currentStep}
      setCurrentStep={setCurrentStep}
      shoppingCart={shoppingCart}
      phases={phases}
      selectedPickupLocations={selectedPickupLocations}
      solidarityContribution={getEffectiveSolidarityContribution()}
      productTypesInWaitingList={productTypesInWaitingList}
      personalData={personalData}
      getStepComponent={getStepComponent}
      setTestData={setTestData}
      toastDatas={toastDatas}
      setToastDatas={setToastDatas}
      showProgress={true}
      hideFooterButtonsOnLastStep={true}
      selectedNumberOfCoopShares={selectedNumberOfCoopShares}
      goToProductTypeStep={goToProductTypeStep}
      associationMembershipType={selectedAssociationMembershipType}
      contractStartDate={contractStartDate}
      selectedGrowingPeriod={selectedGrowingPeriod}
    />
  );
};

export default BestellWizardMobile;
