import React, { useEffect, useState } from "react";
import { Modal, Spinner } from "react-bootstrap";
import { v4 as uuidv4 } from "uuid";
import {
  DeliveriesApi,
  DeliveryCycleEnum,
  GrowingPeriod,
  NoticePeriodUnitEnum,
  ProductsApi,
  TaxCategoryF2bEnum,
  type ProductTypeAccordionInBestellWizard,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import { CustomCycleDeliveryWeeks } from "../types/CustomCycleDeliveryWeeks.ts";
import { ToastData } from "../types/ToastData.ts";
import { addToast } from "../utils/addToast.ts";
import { fromApiDate, toApiDate } from "../utils/apiDate.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import {
  getPeriodIdFromUrl,
  getProductTypeIdFromUrl,
} from "./get_parameter_from_url.ts";
import ProductTypeForm from "./ProductTypeForm.tsx";

interface ProductTypeEditModalProps {
  show: boolean;
  onHide: () => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const ProductTypeEditModal: React.FC<ProductTypeEditModalProps> = ({
  show,
  onHide,
  setToastDatas,
}) => {
  const productsApi = useApi(ProductsApi);
  const deliveriesApi = useApi(DeliveriesApi);
  const [dataLoading, setDataLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showJokers, setShowJokers] = useState(false);
  const [showNoticePeriod, setShowNoticePeriod] = useState(false);
  const [canUpdateNoticePeriod, setCanUpdateNoticePeriod] = useState(false);
  const [name, setName] = useState("");
  const [descriptionBestellwizardShort, setDescriptionBestellwizardShort] =
    useState("");
  const [descriptionBestellwizardLong, setDescriptionBestellwizardLong] =
    useState("");
  const [orderInBestellwizard, setOrderInBestellwizard] = useState(0);
  const [iconLink, setIconLink] = useState("");
  const [contractLink, setContractLink] = useState("");
  const [capacity, setCapacity] = useState(0);
  const [deliveryCycle, setDeliveryCycle] = useState<DeliveryCycleEnum>(
    DeliveryCycleEnum.NoDelivery,
  );
  const [deliveryCycleOptions, setDeliveryCycleOptions] = useState<{
    [key: string]: string;
  }>({});
  const [customNoticePeriodEnabled, setCustomNoticePeriodEnabled] =
    useState<boolean>(false);
  const [noticePeriodDuration, setNoticePeriodDuration] = useState<number>(2);
  const [noticePeriodUnit, setNoticePeriodUnit] =
    useState<NoticePeriodUnitEnum>(NoticePeriodUnitEnum.Months);
  const [taxCategory, setTaxCategory] = useState<TaxCategoryF2bEnum>(
    TaxCategoryF2bEnum.TaxRate,
  );
  const [taxRatePercent, setTaxRatePercent] = useState<number | undefined>(
    undefined,
  );
  const [taxRateChangeDate, setTaxRateChangeDate] = useState(new Date());
  const [singleSubscriptionOnly, setSingleSubscriptionOnly] = useState(false);
  const [isAffectedByJokers, setIsAffectedByJokers] = useState(false);
  const [mustBeSubscribedTo, setMustBeSubscribedTo] = useState(false);
  const [forceWaitingList, setForceWaitingList] = useState(false);
  const [growingPeriod, setGrowingPeriod] = useState<GrowingPeriod>();
  const [accordions, setAccordions] = useState<
    ProductTypeAccordionInBestellWizard[]
  >([]);
  const [
    titleBestellWizardProductChoices,
    setTitleBestellWizardProductChoices,
  ] = useState("");
  const [titleBestellWizardIntro, setTitleBestellWizardIntro] = useState("");
  const [backgroundImageInBestellWizard, setBackgroundImageInBestellWizard] =
    useState("");
  const [deliveryWeeks, setDeliveryWeeks] = useState<CustomCycleDeliveryWeeks>(
    {},
  );
  const [allGrowingPeriods, setAllGrowingPeriods] = useState<GrowingPeriod[]>(
    [],
  );

  useEffect(() => {
    if (!show) return;

    setDataLoading(true);

    if (!getProductTypeIdFromUrl()) return;
    if (!getPeriodIdFromUrl()) return;

    productsApi
      .productsApiExtendedProductTypeRetrieve({
        productTypeId: getProductTypeIdFromUrl(),
        growingPeriodId: getPeriodIdFromUrl(),
      })
      .then((result) => {
        setShowJokers(result.showJokers);
        setShowNoticePeriod(result.showNoticePeriod);
        setCanUpdateNoticePeriod(result.canUpdateNoticePeriod);
        setDeliveryCycleOptions(result.deliveryCycleOptions);
        setName(result.extendedProductType.name);
        setDescriptionBestellwizardLong(
          result.extendedProductType.descriptionBestellwizardLong ?? "",
        );
        setDescriptionBestellwizardShort(
          result.extendedProductType.descriptionBestellwizardShort ?? "",
        );
        setOrderInBestellwizard(
          result.extendedProductType.orderInBestellwizard,
        );
        setIconLink(result.extendedProductType.iconLink ?? "");
        setContractLink(result.extendedProductType.contractLink ?? "");
        setCapacity(result.extendedProductType.capacity);
        setDeliveryCycle(result.extendedProductType.deliveryCycle);
        setCustomNoticePeriodEnabled(
          result.extendedProductType.noticePeriodDuration !== undefined,
        );
        setNoticePeriodDuration(
          result.extendedProductType.noticePeriodDuration ?? 2,
        );
        setNoticePeriodUnit(
          result.extendedProductType.noticePeriodUnit ??
            NoticePeriodUnitEnum.Months,
        );
        setTaxCategory(
          result.extendedProductType.taxCategory ?? TaxCategoryF2bEnum.TaxRate,
        );
        setTaxRatePercent(
          result.extendedProductType.taxRatePercent ?? undefined,
        );
        setTaxRateChangeDate(
          fromApiDate(result.extendedProductType.taxRateChangeDate),
        );
        setSingleSubscriptionOnly(
          result.extendedProductType.singleSubscriptionOnly,
        );
        setIsAffectedByJokers(result.extendedProductType.isAffectedByJokers);
        setMustBeSubscribedTo(result.extendedProductType.mustBeSubscribedTo);
        setForceWaitingList(result.extendedProductType.forceWaitingList);
        setAccordions(result.extendedProductType.accordionsInBestellWizard);
        setTitleBestellWizardProductChoices(
          result.extendedProductType.titleBestellwizardProductChoice,
        );
        setTitleBestellWizardIntro(
          result.extendedProductType.titleBestellwizardIntro,
        );
        setBackgroundImageInBestellWizard(
          result.extendedProductType.backgroundImageInBestellwizard,
        );
        setDeliveryWeeks(result.extendedProductType.customCycleDeliveryWeeks);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Daten des Produktanteils",
          setToastDatas,
        ),
      )
      .finally(() => setDataLoading(false));

    deliveriesApi
      .deliveriesGrowingPeriodsRetrieve({ id: getPeriodIdFromUrl() })
      .then(setGrowingPeriod)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Vertragsperiode",
          setToastDatas,
        ),
      );

    deliveriesApi
      .deliveriesGrowingPeriodsList()
      .then(setAllGrowingPeriods)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Vertragsperioden",
          setToastDatas,
        ),
      );
  }, [show]);

  function onSave() {
    setSaving(true);

    productsApi
      .productsApiExtendedProductTypePartialUpdate({
        patchedSaveExtendedProductTypeRequest: {
          productTypeId: getProductTypeIdFromUrl(),
          growingPeriodId: getPeriodIdFromUrl(),
          extendedProductType: {
            name: name,
            iconLink: iconLink,
            capacity: capacity,
            deliveryCycle: deliveryCycle,
            isAffectedByJokers: isAffectedByJokers,
            noticePeriodDuration: customNoticePeriodEnabled
              ? noticePeriodDuration
              : undefined,
            noticePeriodUnit: customNoticePeriodEnabled
              ? noticePeriodUnit
              : undefined,
            taxCategory: taxCategory,
            taxRatePercent: taxRatePercent,
            taxRateChangeDate: toApiDate(taxRateChangeDate),
            singleSubscriptionOnly: singleSubscriptionOnly,
            mustBeSubscribedTo: mustBeSubscribedTo,
            descriptionBestellwizardShort: descriptionBestellwizardShort,
            descriptionBestellwizardLong: descriptionBestellwizardLong,
            orderInBestellwizard: orderInBestellwizard,
            contractLink: contractLink,
            forceWaitingList: forceWaitingList,
            accordionsInBestellWizard: accordions,
            titleBestellwizardProductChoice: titleBestellWizardProductChoices,
            titleBestellwizardIntro: titleBestellWizardIntro,
            backgroundImageInBestellwizard: backgroundImageInBestellWizard,
            customCycleDeliveryWeeks: deliveryWeeks,
          },
        },
      })
      .then((response) => {
        if (response.orderConfirmed) {
          location.reload();
        } else {
          addToast(
            {
              id: uuidv4(),
              variant: "danger",
              message: response.error!,
              title: "Fehler beim Speichern des Produktanteils",
            },
            setToastDatas,
          );
        }
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Speichern des Produktanteils",
          setToastDatas,
        ),
      )
      .finally(() => setSaving(false));
  }

  function getModalBody() {
    if (dataLoading || growingPeriod === undefined) {
      return (
        <Modal.Body>
          <Spinner />
        </Modal.Body>
      );
    }

    return (
      <Modal.Body>
        <ProductTypeForm
          setContractLink={setContractLink}
          name={name}
          setName={setName}
          iconLink={iconLink}
          setIconLink={setIconLink}
          globalSelectedGrowingPeriod={growingPeriod}
          capacity={capacity}
          setCapacity={setCapacity}
          deliveryCycle={deliveryCycle}
          setDeliveryCycle={setDeliveryCycle}
          deliveryCycleOptions={deliveryCycleOptions}
          showJokers={showJokers}
          isAffectedByJokers={isAffectedByJokers}
          setIsAffectedByJokers={setIsAffectedByJokers}
          showNoticePeriod={showNoticePeriod}
          canUpdateNoticePeriod={canUpdateNoticePeriod}
          noticePeriodDuration={noticePeriodDuration}
          setNoticePeriodDuration={setNoticePeriodDuration}
          noticePeriodEnabled={customNoticePeriodEnabled}
          setNoticePeriodEnabled={setCustomNoticePeriodEnabled}
          noticePeriodUnit={noticePeriodUnit}
          setNoticePeriodUnit={setNoticePeriodUnit}
          taxCategory={taxCategory}
          setTaxCategory={setTaxCategory}
          taxRatePercent={taxRatePercent}
          setTaxRatePercent={setTaxRatePercent}
          taxRateChangeDate={taxRateChangeDate}
          setTaxRateChangeDate={setTaxRateChangeDate}
          singleSubscriptionOnly={singleSubscriptionOnly}
          setSingleSubscriptionOnly={setSingleSubscriptionOnly}
          mustBeSubscribedTo={mustBeSubscribedTo}
          setMustBeSubscribedTo={setMustBeSubscribedTo}
          descriptionBestellwizardShort={descriptionBestellwizardShort}
          setDescriptionBestellwizardShort={setDescriptionBestellwizardShort}
          descriptionBestellwizardLong={descriptionBestellwizardLong}
          setDescriptionBestellwizardLong={setDescriptionBestellwizardLong}
          orderInBestellwizard={orderInBestellwizard}
          setOrderInBestellwizard={setOrderInBestellwizard}
          contractLink={contractLink}
          forceWaitingList={forceWaitingList}
          setForceWaitingList={setForceWaitingList}
          accordions={accordions}
          setAccordions={setAccordions}
          titleBestellWizardProductChoices={titleBestellWizardProductChoices}
          setTitleBestellWizardProductChoices={
            setTitleBestellWizardProductChoices
          }
          titleBestellWizardIntro={titleBestellWizardIntro}
          setTitleBestellWizardIntro={setTitleBestellWizardIntro}
          backgroundImageInBestellWizard={backgroundImageInBestellWizard}
          setBackgroundImageInBestellWizard={setBackgroundImageInBestellWizard}
          deliveryWeeks={deliveryWeeks}
          setDeliveryWeeks={setDeliveryWeeks}
          allGrowingPeriods={allGrowingPeriods}
        />
      </Modal.Body>
    );
  }

  return (
    <Modal show={show} onHide={onHide} centered={true} size={"xl"}>
      <Modal.Header closeButton>
        <h5 className={"mb-0"}>Produktanteil bearbeiten</h5>
      </Modal.Header>
      {getModalBody()}
      <Modal.Footer>
        <TapirButton
          text={"Speichern"}
          icon={"save"}
          variant={"primary"}
          loading={saving}
          onClick={onSave}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default ProductTypeEditModal;
