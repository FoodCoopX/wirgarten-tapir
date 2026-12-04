import React, { useEffect, useState } from "react";
import { Container, Spinner } from "react-bootstrap";

import { BiddingRoundsApi } from "../api-client/apis/BiddingRoundsApi.ts";
import { GrowingPeriodOption } from "../api-client/models/GrowingPeriodOption.ts";
import { ProductTypeOption } from "../api-client/models/ProductTypeOption.ts";
import { Round } from "../api-client/models/Round.ts";
import TapirButton from "../components/TapirButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { addToast } from "../utils/addToast.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import RoundConfigModal from "./components/RoundConfigModal.tsx";
import RoundsTable from "./components/RoundsTable.tsx";
import { EMPTY_FORM, PriceDraft, RoundFormState } from "./types.ts";
import {
  buildCreateRequest,
  buildUpdateRequest,
  roundToForm,
} from "./utils/roundConfigForm.ts";

const BiddingRoundConfig: React.FC = () => {
  const api = useApi(BiddingRoundsApi);
  const [rounds, setRounds] = useState<Round[]>([]);
  const [periods, setPeriods] = useState<GrowingPeriodOption[]>([]);
  const [productTypes, setProductTypes] = useState<ProductTypeOption[]>([]);
  const [loadingProductTypes, setLoadingProductTypes] = useState(false);
  const [form, setForm] = useState<RoundFormState>(EMPTY_FORM);
  const [editingRoundId, setEditingRoundId] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  useEffect(() => {
    void load();
  }, []);

  async function load() {
    try {
      const [loadedRounds, loadedPeriods] = await Promise.all([
        api.biddingRoundsApiList(),
        api.biddingRoundsApiGrowingPeriodsList(),
      ]);
      setRounds(loadedRounds);
      setPeriods(loadedPeriods);
    } catch (error) {
      handleRequestError(
        error,
        "Die Beitragsrunden konnten nicht geladen werden.",
        setToastDatas,
      );
    } finally {
      setLoading(false);
    }
  }

  async function loadProductTypes(growingPeriodId: string) {
    if (!growingPeriodId) {
      setProductTypes([]);
      setLoadingProductTypes(false);
      return;
    }
    setLoadingProductTypes(true);
    try {
      const loadedProductTypes =
        await api.biddingRoundsApiAvailableProductTypesList({
          growingPeriodId,
        });
      setProductTypes(loadedProductTypes);
      setForm((current) => {
        if (!current.productTypeId) {
          return current;
        }
        const productType = loadedProductTypes.find(
          (type) => type.id === current.productTypeId,
        );
        if (!productType) {
          return current;
        }
        const prices = { ...current.prices };
        for (const product of productType.products) {
          const existing = prices[product.id];
          prices[product.id] = {
            referenceValue:
              product.referenceValue ?? existing?.referenceValue ?? "",
            minAmount: existing?.minAmount ?? "",
            size:
              existing?.size || (product.size != null ? String(product.size) : ""),
          };
        }
        return { ...current, prices };
      });
    } catch (error) {
      handleRequestError(
        error,
        "Die Produktanteile konnten nicht geladen werden.",
        setToastDatas,
      );
    } finally {
      setLoadingProductTypes(false);
    }
  }

  function updateForm(field: keyof RoundFormState, value: string | boolean) {
    setForm((current) => {
      const next: RoundFormState = { ...current, [field]: value };
      if (field === "biddingProcedure" && value === "bid_range") {
        next.bidLevels = "2";
      }
      if (field === "productTypeId") {
        const productType = productTypes.find((type) => type.id === value);
        const prices: Record<string, PriceDraft> = {};
        for (const product of productType?.products ?? []) {
          prices[product.id] = current.prices[product.id] ?? {
            referenceValue: product.referenceValue ?? "",
            minAmount: "",
            size: product.size != null ? String(product.size) : "",
          };
        }
        next.prices = prices;
      }
      return next;
    });
    if (field === "growingPeriodId") {
      void loadProductTypes(String(value));
    }
  }

  function updatePrice(
    productId: string,
    field: keyof PriceDraft,
    value: string,
  ) {
    setForm((current) => ({
      ...current,
      prices: {
        ...current.prices,
        [productId]: {
          ...current.prices[productId],
          [field]: value,
        },
      },
    }));
  }

  function resetForm() {
    setEditingRoundId(null);
    setForm(EMPTY_FORM);
    setProductTypes([]);
  }

  function openCreateModal() {
    resetForm();
    setShowModal(true);
  }

  function closeModal() {
    setShowModal(false);
    resetForm();
  }

  function editRound(round: Round) {
    setEditingRoundId(round.id);
    setForm(roundToForm(round));
    void loadProductTypes(round.growingPeriodId);
    setShowModal(true);
  }

  async function saveRound() {
    try {
      if (editingRoundId) {
        await api.biddingRoundsApiPartialUpdate({
          roundId: editingRoundId,
          patchedRoundConfigRequest: buildUpdateRequest(form),
        });
      } else {
        await api.biddingRoundsApiCreate({
          roundCreateRequest: buildCreateRequest(form),
        });
      }
      addToast(
        {
          title: "Gespeichert",
          variant: "success",
          id: crypto.randomUUID(),
        },
        setToastDatas,
      );
      setShowModal(false);
      resetForm();
      await load();
    } catch (error) {
      handleRequestError(
        error,
        "Die Beitragsrunde konnte nicht gespeichert werden.",
        setToastDatas,
      );
    }
  }

  async function runAction(
    action: () => Promise<unknown>,
    successMessage: string,
  ) {
    try {
      await action();
      addToast(
        {
          title: successMessage,
          variant: "success",
          id: crypto.randomUUID(),
        },
        setToastDatas,
      );
      await load();
    } catch (error) {
      handleRequestError(
        error,
        "Die Aktion ist fehlgeschlagen.",
        setToastDatas,
      );
    }
  }

  function startRound(round: Round) {
    void runAction(
      () => api.biddingRoundsApiStartCreate({ roundId: round.id }),
      "Beitragsrunde gestartet",
    );
  }

  function closeRound(round: Round) {
    void runAction(
      () => api.biddingRoundsApiCloseCreate({ roundId: round.id }),
      "Beitragsrunde geschlossen",
    );
  }

  function reopenRound(round: Round) {
    void runAction(
      () => api.biddingRoundsApiReopenCreate({ roundId: round.id }),
      "Beitragsrunde wieder geöffnet",
    );
  }

  function deleteRound(round: Round) {
    void runAction(
      () => api.biddingRoundsApiDestroy({ roundId: round.id }),
      "Beitragsrunde gelöscht",
    );
  }

  if (loading) {
    return (
      <Container className={"py-5 text-center"}>
        <Spinner animation={"border"} />
      </Container>
    );
  }

  const selectedProductType = productTypes.find(
    (type) => type.id === form.productTypeId,
  );
  const selectedPrices = selectedProductType
    ? selectedProductType.products
        .map((product) => form.prices[product.id])
        .filter((price) => price !== undefined)
    : [];
  const hasInvalidSize = selectedPrices.some(
    (price) => !price.size || Number.parseFloat(price.size) <= 0,
  );
  const canEditSensitive = !editingRoundId
    ? true
    : !(rounds.find((round) => round.id === editingRoundId)?.hasBids ?? false);

  return (
    <Container fluid className={"py-4"}>
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
      <div className={"d-flex justify-content-between align-items-center mb-4"}>
        <h1 className={"mb-0"}>Beitragsrunden</h1>
        <TapirButton
          variant={"outline-primary"}
          icon={"add"}
          text={"Neue Beitragsrunde"}
          onClick={openCreateModal}
        />
      </div>

      <RoundConfigModal
        show={showModal}
        editing={editingRoundId !== null}
        form={form}
        periods={periods}
        productTypes={productTypes}
        selectedProductType={selectedProductType}
        canEditProductType={canEditSensitive}
        hasInvalidSize={hasInvalidSize}
        onHide={closeModal}
        onSave={saveRound}
        onFormChange={updateForm}
        onPriceChange={updatePrice}
      />

      <RoundsTable
        rounds={rounds}
        onStart={startRound}
        onClose={closeRound}
        onReopen={reopenRound}
        onEdit={editRound}
        onDelete={deleteRound}
      />
    </Container>
  );
};

export default BiddingRoundConfig;
