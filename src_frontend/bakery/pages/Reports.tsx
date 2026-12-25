import React, { useEffect, useRef, useState } from "react";
import { BakeryApi, PickupLocationsApi } from "../../api-client";
import type {
  PickupListForLocation,
  PickupLocation,
  SolverPreviewDetailResponse,
  SolverSettings,
} from "../../api-client/models";
import { useApi } from "../../hooks/useApi";
import { handleRequestError } from "../../utils/handleRequestError";
import { BakerySpinner } from "../components/BakerySpinner";
import {
  MetricsCard,
  RunSolverCard,
  SolverSettingsCard,
  YearWeekSelectorCard,
} from "../components/cards";
import {
  BakingListSection,
  DistributionListSection,
  OvenPlanSection,
  PickupListSection,
  SectionToggle,
} from "../components/reports_components";
import { LoadFailedAlert } from "../components/reports_components/LoadFailedAlert";
import type { StoveSessionGrouped } from "../components/reports_components/OvenPlanSection";
import "../styles/bakery_styles.css";
import {
  DAY_LABELS,
  currentIsoWeek,
  currentIsoYear,
  formatDeliveryDate,
} from "../utils/weekdays";

const currentWeek = currentIsoWeek();
const currentYear = currentIsoYear();

interface BreadCount {
  breadId: string;
  breadName: string;
  pickupLocationId: string;
  pickupLocationName: string;
  count: number;
}

interface DayPreview {
  previewId: string;
  detail: SolverPreviewDetailResponse;
}

const withoutEmptyLayers = (
  sessions: StoveSessionGrouped[],
): StoveSessionGrouped[] =>
  sessions
    .map((session) => ({
      ...session,
      layers: session.layers.filter(
        (layer) => layer.breadName && layer.quantity > 0,
      ),
    }))
    .filter((session) => session.layers.length > 0);

export const Reports: React.FC = () => {
  const bakeryApi = useApi(BakeryApi);
  const pickupLocationsApi = useApi(PickupLocationsApi);

  const [year, setYear] = useState(currentYear);
  const [week, setWeek] = useState(currentWeek);
  const [loading, setLoading] = useState(true);
  const [initialDataLoaded, setInitialDataLoaded] = useState(false);

  const [deliveryDays, setDeliveryDays] = useState<number[]>([]);
  const [allPickupLocations, setAllPickupLocations] = useState<
    PickupLocation[]
  >([]);
  const [breadCountsByDay, setBreadCountsByDay] = useState<
    Record<number, BreadCount[]>
  >({});
  const [stoveSessionsByDay, setStoveSessionsByDay] = useState<
    Record<number, StoveSessionGrouped[]>
  >({});
  const [breadsToBakeByDay, setBreadsToBakeByDay] = useState<
    Record<number, Record<string, number>>
  >({});
  const [previewByDay, setPreviewByDay] = useState<Record<number, DayPreview>>(
    {},
  );
  const [pickupListByDayByLocation, setPickupListByDayByLocation] = useState<
    Record<number, Record<string, PickupListForLocation>>
  >({});
  const [selectedPickupLocationByDay, setSelectedPickupLocationByDay] =
    useState<Record<number, string>>({});
  const [pickupListLoadingByDay, setPickupListLoadingByDay] = useState<
    Record<number, boolean>
  >({});
  // Days whose lists or oven plan could not be loaded: they must not look empty.
  const [pickupListFailedDays, setPickupListFailedDays] = useState<number[]>(
    [],
  );
  const [ovenPlanFailedDays, setOvenPlanFailedDays] = useState<number[]>([]);
  const [breadsToBakeFailedDays, setBreadsToBakeFailedDays] = useState<
    number[]
  >([]);
  const [breadCountsFailed, setBreadCountsFailed] = useState(false);
  const [planLoading, setPlanLoading] = useState(false);
  // Reloads the satisfaction of a plan once another one is saved.
  const [appliedPlans, setAppliedPlans] = useState(0);
  const [checkedByDay, setCheckedByDay] = useState<
    Record<number, Record<string, boolean>>
  >({});
  const [openSections, setOpenSections] = useState<Record<string, boolean>>({});
  const [solverSettings, setSolverSettings] = useState<SolverSettings | null>(
    null,
  );

  const toggleSection = (key: string) =>
    setOpenSections((prev) => ({ ...prev, [key]: !prev[key] }));
  const isSectionOpen = (key: string) => openSections[key] ?? false;

  const getPickupLocationsForDay = (day: number) =>
    allPickupLocations.filter((pl) => pl.deliveryDay === day);
  const getDateForDay = (day: number) => formatDeliveryDate(year, week, day);

  const handlePreviewDetail = (day: number, preview: DayPreview) => {
    setPreviewByDay((prev) => ({ ...prev, [day]: preview }));
  };

  const closePreview = (day: number) =>
    setPreviewByDay(({ [day]: _closed, ...otherDays }) => otherDays);

  const handleApplied = (day: number) => {
    appliedPreviewsRef.current.push(previewByDay[day]);
    // Keep the preview until the applied plan has loaded, otherwise the old
    // plan flashes up. Another solution opened meanwhile stays on screen.
    void Promise.all([loadSolverResults(), loadAllPickupLists()]).then(
      (areLatest) => {
        if (!areLatest.every(Boolean)) return;
        const applied = appliedPreviewsRef.current;
        appliedPreviewsRef.current = [];
        setPreviewByDay((prev) =>
          Object.fromEntries(
            Object.entries(prev).filter(
              ([, preview]) => !applied.includes(preview),
            ),
          ),
        );
      },
    );
    setAppliedPlans((count) => count + 1);
  };

  const handlePickupLocationChange = (day: number, id: string) => {
    setSelectedPickupLocationByDay((prev) => ({ ...prev, [day]: id }));
    setCheckedByDay((prev) => ({ ...prev, [day]: {} }));
  };

  const handleCheckToggle = (day: number, memberId: string) => {
    setCheckedByDay((prev) => ({
      ...prev,
      [day]: { ...prev[day], [memberId]: !prev[day]?.[memberId] },
    }));
  };

  // Only the latest load counts: another week was selected since, or another
  // plan applied.
  const planLoadRef = useRef(0);
  const pickupListsLoadRef = useRef(0);
  // Applied, but shown until the saved plan has loaded.
  const appliedPreviewsRef = useRef<DayPreview[]>([]);

  useEffect(() => {
    loadInitialData();
    bakeryApi
      .bakeryApiBakerySolverSettingsRetrieve()
      .then(setSolverSettings)
      .catch((error) =>
        handleRequestError(error, "Fehler beim Laden der Solver-Einstellungen"),
      );
  }, []);

  useEffect(() => {
    if (!initialDataLoaded) return;
    appliedPreviewsRef.current = [];
    setPreviewByDay({});
    setBreadCountsByDay({});
    setStoveSessionsByDay({});
    setBreadsToBakeByDay({});
    setPickupListByDayByLocation({});
    setPickupListFailedDays([]);
    setOvenPlanFailedDays([]);
    setBreadsToBakeFailedDays([]);
    setBreadCountsFailed(false);
    setSelectedPickupLocationByDay({});
    setCheckedByDay({});
    void loadSolverResults();
    void loadAllPickupLists();
  }, [year, week, initialDataLoaded, deliveryDays, allPickupLocations]);

  const loadInitialData = () => {
    setLoading(true);
    Promise.all([
      bakeryApi.bakeryApiDeliveryDaysRetrieve(),
      pickupLocationsApi.pickupLocationsAdminPickupLocationsList(),
    ])
      .then(([deliveryDaysData, pickupLocations]) => {
        setDeliveryDays(deliveryDaysData.days);
        setAllPickupLocations(pickupLocations);
        setInitialDataLoaded(true);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden der Daten");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  const loadSolverResults = (): Promise<boolean> => {
    if (deliveryDays.length === 0 || allPickupLocations.length === 0)
      return Promise.resolve(true);
    const load = ++planLoadRef.current;
    const isLatest = () => planLoadRef.current === load;
    setPlanLoading(true);

    const breadCountsLoaded = bakeryApi
      .bakeryBreadsPerPickupLocationPerWeekList({ year, deliveryWeek: week })
      .then((allBreadCounts) => {
        if (!isLatest()) return;
        const countsByDay: Record<number, BreadCount[]> = {};
        for (const entry of allBreadCounts) {
          const pl = allPickupLocations.find(
            (p) => p.id === String(entry.pickupLocation),
          );
          if (pl?.deliveryDay == null) continue;
          countsByDay[pl.deliveryDay] ??= [];
          countsByDay[pl.deliveryDay].push({
            breadId: String(entry.bread),
            breadName: entry.breadName || "Unbekannt",
            pickupLocationId: String(entry.pickupLocation),
            pickupLocationName: pl.name,
            count: entry.count!,
          });
        }
        setBreadCountsByDay(countsByDay);
        setBreadCountsFailed(false);
      })
      .catch((error) => {
        if (!isLatest()) return;
        console.error(error);
        setBreadCountsByDay({});
        setBreadCountsFailed(true);
      });

    const sessionsLoaded = Promise.all(
      deliveryDays.map((day) =>
        bakeryApi
          .bakeryStoveSessionsList({
            year,
            deliveryWeek: week,
            deliveryDay: day,
          })
          .then((sessions) => {
            const grouped: Record<number, StoveSessionGrouped> = {};
            for (const s of sessions) {
              grouped[s.sessionNumber] ??= {
                session: s.sessionNumber,
                layers: [],
              };
              grouped[s.sessionNumber].layers.push({
                layer: s.layerNumber,
                breadName: s.breadName || null,
                quantity: s.quantity!,
              });
            }
            const sorted = Object.values(grouped).sort(
              (a, b) => a.session - b.session,
            );
            for (const s of sorted) {
              s.layers.sort((a, b) => a.layer - b.layer);
            }
            return { day, sessions: sorted, failed: false };
          })
          .catch((error) => {
            console.error(error);
            return {
              day,
              sessions: [] as StoveSessionGrouped[],
              failed: true,
            };
          }),
      ),
    ).then((results) => {
      if (!isLatest()) return;
      setStoveSessionsByDay(
        Object.fromEntries(results.map((r) => [r.day, r.sessions])),
      );
      setOvenPlanFailedDays(results.filter((r) => r.failed).map((r) => r.day));
    });

    const breadsToBakeLoaded = Promise.all(
      deliveryDays.map((day) =>
        bakeryApi
          .bakeryBreadsToBakePerWeekList({
            year,
            deliveryWeek: week,
            deliveryDay: day,
          })
          .then((rows) => {
            const quantities: Record<string, number> = {};
            for (const row of rows) {
              quantities[row.breadName] =
                (quantities[row.breadName] || 0) + row.quantity;
            }
            return { day, quantities, failed: false };
          })
          .catch((error) => {
            console.error(error);
            return {
              day,
              quantities: {} as Record<string, number>,
              failed: true,
            };
          }),
      ),
    ).then((results) => {
      if (!isLatest()) return;
      setBreadsToBakeByDay(
        Object.fromEntries(results.map((r) => [r.day, r.quantities])),
      );
      setBreadsToBakeFailedDays(
        results.filter((r) => r.failed).map((r) => r.day),
      );
    });

    return Promise.all([
      breadCountsLoaded,
      sessionsLoaded,
      breadsToBakeLoaded,
    ]).then(() => {
      if (isLatest()) setPlanLoading(false);
      return isLatest();
    });
  };

  const loadAllPickupLists = (): Promise<boolean> => {
    const load = ++pickupListsLoadRef.current;
    const isLatest = () => pickupListsLoadRef.current === load;
    setPickupListLoadingByDay(
      deliveryDays.reduce((acc, day) => ({ ...acc, [day]: true }), {}),
    );
    return Promise.all(
      deliveryDays.map((day) => {
        const stationIds = getPickupLocationsForDay(day).map((pl) => pl.id!);
        if (stationIds.length === 0)
          return Promise.resolve({ day, lists: [], failed: false });
        return bakeryApi
          .bakeryPickupListRetrieve({
            year,
            deliveryWeek: week,
            pickupLocationIds: stationIds,
          })
          .then((response) => ({ day, lists: response.lists, failed: false }))
          .catch((error) => {
            console.error(error);
            return { day, lists: [], failed: true };
          });
      }),
    ).then((allResults) => {
      if (!isLatest()) return false;
      const data: Record<number, Record<string, PickupListForLocation>> = {};
      for (const { day, lists } of allResults) {
        data[day] ??= {};
        for (const entry of lists) {
          data[day][entry.pickupLocationId] = entry;
        }
      }
      setPickupListByDayByLocation(data);
      setPickupListFailedDays(
        allResults.filter((r) => r.failed).map((r) => r.day),
      );
      setPickupListLoadingByDay(
        deliveryDays.reduce((acc, day) => ({ ...acc, [day]: false }), {}),
      );
      return true;
    });
  };

  const computeDayData = (day: number) => {
    const preview = previewByDay[day]?.detail;
    const dayCounts = breadCountsByDay[day] || [];
    const daySessions = stoveSessionsByDay[day] || [];
    const dayBreadsToBake = breadsToBakeByDay[day] || {};

    const breadDeliveries: Record<string, number> = {};
    const breadBaked: Record<string, number> = {};

    if (preview) {
      preview.quantities.forEach((q) => {
        breadBaked[q.breadName] = (breadBaked[q.breadName] || 0) + q.total;
        breadDeliveries[q.breadName] =
          (breadDeliveries[q.breadName] || 0) + q.deliveries;
      });
    } else {
      dayCounts.forEach((c) => {
        breadDeliveries[c.breadName] =
          (breadDeliveries[c.breadName] || 0) + c.count;
      });
      Object.assign(breadBaked, dayBreadsToBake);
    }

    const allBreadNames = [
      ...new Set([...Object.keys(breadDeliveries), ...Object.keys(breadBaked)]),
    ].sort();
    const totalDeliveries = Object.values(breadDeliveries).reduce(
      (s, c) => s + c,
      0,
    );
    const totalBaked = Object.values(breadBaked).reduce((s, c) => s + c, 0);

    const displaySessions = withoutEmptyLayers(
      preview
        ? preview.stoveSessions.map((s) => ({
            session: s.session,
            layers: s.layers.map((l) => ({
              layer: l.layer,
              breadName: l.breadName || null,
              quantity: l.quantity,
            })),
          }))
        : daySessions,
    );

    const onLayers: Record<string, number> = {};
    displaySessions
      .flatMap((session) => session.layers)
      .forEach((layer) => {
        const name = layer.breadName!;
        onLayers[name] = (onLayers[name] || 0) + layer.quantity;
      });
    // Fixed amounts are baked without a place in the oven plan.
    const bakedOutsideOvenPlan = Object.entries(breadBaked)
      .map(([name, baked]) => ({
        name,
        quantity: baked - (onLayers[name] || 0),
      }))
      .filter(({ quantity }) => quantity > 0)
      .sort((a, b) => a.name.localeCompare(b.name));

    const outdatedLocationNames = preview
      ? []
      : Object.entries(pickupListByDayByLocation[day] || {})
          .filter(([, list]) => list.planIsOutdated)
          .map(
            ([locationId]) =>
              allPickupLocations.find((pl) => pl.id === locationId)?.name ??
              locationId,
          )
          .sort((a, b) => a.localeCompare(b));

    const locationBreads: Record<
      string,
      Record<string, { baked: number; ordered: number; extra: number }>
    > = {};
    const locationTotals: Record<
      string,
      { totalBaked: number; totalOrdered: number; totalExtra: number }
    > = {};
    const hasSolverResults = !!preview || dayCounts.length > 0;

    if (preview || dayCounts.length > 0) {
      const bakedByLoc: Record<string, Record<string, number>> = {};
      const orderedByLoc: Record<string, Record<string, number>> = {};

      if (preview) {
        preview.distribution.forEach((d) => {
          bakedByLoc[d.pickupLocationName] ??= {};
          bakedByLoc[d.pickupLocationName][d.breadName] =
            (bakedByLoc[d.pickupLocationName][d.breadName] || 0) + d.count;
        });
      } else {
        dayCounts.forEach((c) => {
          bakedByLoc[c.pickupLocationName] ??= {};
          bakedByLoc[c.pickupLocationName][c.breadName] =
            (bakedByLoc[c.pickupLocationName][c.breadName] || 0) + c.count;
        });
      }

      const dayPickupLists = pickupListByDayByLocation[day] || {};
      Object.entries(dayPickupLists).forEach(([locationId, pickupListData]) => {
        if (!pickupListData) return;
        const location = allPickupLocations.find((pl) => pl.id === locationId);
        if (!location) return;
        const bt = pickupListData.breadTotals;
        if (bt) orderedByLoc[location.name] = { ...bt };
      });

      new Set([
        ...Object.keys(bakedByLoc),
        ...Object.keys(orderedByLoc),
      ]).forEach((locName) => {
        const baked = bakedByLoc[locName] || {};
        const ordered = orderedByLoc[locName] || {};
        locationBreads[locName] = {};
        new Set([...Object.keys(baked), ...Object.keys(ordered)]).forEach(
          (breadName) => {
            const b = baked[breadName] || 0;
            const o = ordered[breadName] || 0;
            locationBreads[locName][breadName] = {
              baked: b,
              ordered: o,
              extra: b - o,
            };
          },
        );
      });
    } else {
      const dayPickupLists = pickupListByDayByLocation[day] || {};
      Object.entries(dayPickupLists).forEach(([locationId, pickupListData]) => {
        if (!pickupListData) return;
        const location = allPickupLocations.find((pl) => pl.id === locationId);
        if (!location) return;
        const bt = pickupListData.breadTotals;
        const grandTotal = pickupListData.grandTotal ?? 0;
        locationBreads[location.name] = {};
        let locTotalOrdered = 0;
        if (bt) {
          Object.entries(bt).forEach(([breadName, count]) => {
            locationBreads[location.name][breadName] = {
              baked: 0,
              ordered: count,
              extra: 0,
            };
            locTotalOrdered += count;
          });
        }
        locationTotals[location.name] = {
          totalBaked: grandTotal,
          totalOrdered: locTotalOrdered,
          totalExtra: grandTotal - locTotalOrdered,
        };
      });
    }

    const distBreadNames = [
      ...new Set(Object.values(locationBreads).flatMap((b) => Object.keys(b))),
    ].sort();

    return {
      preview,
      hasPlan: hasSolverResults || totalBaked > 0,
      bakedOutsideOvenPlan,
      outdatedLocationNames,
      breadDeliveries,
      breadBaked,
      allBreadNames,
      totalDeliveries,
      totalBaked,
      totalExtra: totalBaked - totalDeliveries,
      displaySessions,
      locationBreads,
      locationTotals,
      hasSolverResults,
      distBreadNames,
    };
  };

  return (
    <div className="container-fluid mt-4 px-5">
      <h2 className="mb-4">Berichte & Listen</h2>

      <div className="card mb-4">
        <div className="card-body">
          <YearWeekSelectorCard
            selectedYear={year}
            selectedWeek={week}
            onYearChange={setYear}
            onWeekChange={setWeek}
          />
        </div>
      </div>

      <div className="mb-4">
        <SolverSettingsCard
          settings={solverSettings}
          onSaved={setSolverSettings}
        />
      </div>

      <div className="row">
        {loading ? (
          <div className="col-12 text-center py-5">
            <BakerySpinner className="spinner-bakery-primary" />
            <p className="mt-2 text-muted">Lade Liefertage...</p>
          </div>
        ) : deliveryDays.length === 0 ? (
          <div className="col-12 text-center py-5">
            <p className="text-muted">Keine Liefertage konfiguriert</p>
          </div>
        ) : (
          deliveryDays.map((day) => {
            const d = computeDayData(day);
            const selectedLocation = selectedPickupLocationByDay[day] || "";
            const preview = previewByDay[day];
            const hasPreview = !!preview;
            // A preview is complete without the saved plan.
            const isPlanLoading = !hasPreview && planLoading;
            const planFailed =
              !hasPreview &&
              (breadCountsFailed || breadsToBakeFailedDays.includes(day));

            return (
              <div key={day} className="col-lg-4 mb-4">
                <div className="card h-100">
                  <div className="card-header header-white-on-middle-brown">
                    <div className="d-flex justify-content-between align-items-center">
                      <div>
                        <h5 className="mb-0">
                          {DAY_LABELS[day] || `Tag ${day}`}
                        </h5>
                        <small className="opacity-75">
                          {getDateForDay(day)}
                        </small>
                      </div>
                      <small>KW {week}</small>
                    </div>
                    <RunSolverCard
                      key={`solver-${year}-${week}-${day}`}
                      year={year}
                      deliveryWeek={week}
                      deliveryDay={day}
                      timeLimitSeconds={solverSettings?.timeLimitSeconds}
                      hasSavedPlan={!hasPreview && d.hasPlan}
                      onPreviewDetail={(detail, previewId) =>
                        handlePreviewDetail(day, { previewId, detail })
                      }
                      onPreviewClosed={() => closePreview(day)}
                      onApplied={() => handleApplied(day)}
                    />
                  </div>

                  <div className="card-body">
                    {hasPreview && (
                      <div
                        className="alert alert-warning py-2 px-2 small"
                        role="status"
                      >
                        <strong>Vorschau, noch nicht gespeichert.</strong> Unten
                        steht Lösung {preview.detail.solutionIndex + 1}, nur die
                        Abholliste zeigt noch den gespeicherten Stand.
                      </div>
                    )}
                    {d.outdatedLocationNames.length > 0 && (
                      <div
                        className="alert alert-warning py-2 px-2 small"
                        role="status"
                      >
                        <strong>Der Backplan ist veraltet.</strong> Seit der
                        Berechnung haben sich Lieferungen oder Brotwahlen
                        geändert: {d.outdatedLocationNames.join(", ")}. Bitte
                        neu berechnen.
                      </div>
                    )}
                    <BakingListSection
                      isOpen={isSectionOpen(`baking-list-${day}`)}
                      onToggle={() => toggleSection(`baking-list-${day}`)}
                      isLoading={isPlanLoading}
                      loadFailed={planFailed}
                      allBreadNames={d.allBreadNames}
                      breadDeliveries={d.breadDeliveries}
                      breadBaked={d.breadBaked}
                      totalDeliveries={d.totalDeliveries}
                      totalBaked={d.totalBaked}
                      totalExtra={d.totalExtra}
                      pdfUrl={`/bakery/pdf/baking-list/${year}/${week}/${day}/`}
                      hasPreview={hasPreview}
                      onEmail={() => {}}
                    />
                    <hr />

                    <DistributionListSection
                      isOpen={isSectionOpen(`distribution-list-${day}`)}
                      onToggle={() => toggleSection(`distribution-list-${day}`)}
                      isLoading={isPlanLoading || pickupListLoadingByDay[day]}
                      loadFailed={
                        planFailed || pickupListFailedDays.includes(day)
                      }
                      hasPreview={hasPreview}
                      hasSolverResults={d.hasSolverResults}
                      locationBreads={d.locationBreads}
                      locationTotals={d.locationTotals}
                      distBreadNames={d.distBreadNames}
                      pdfUrl={`/bakery/pdf/distribution-list/${year}/${week}/${day}/`}
                      onEmail={() => {}}
                    />
                    <hr />

                    <PickupListSection
                      isOpen={isSectionOpen(`pickup-list-${day}`)}
                      onToggle={() => toggleSection(`pickup-list-${day}`)}
                      isLoading={pickupListLoadingByDay[day] || false}
                      loadFailed={pickupListFailedDays.includes(day)}
                      hasPreview={hasPreview}
                      dayPickupLocations={getPickupLocationsForDay(day)}
                      selectedLocation={selectedLocation}
                      onPickupLocationChange={(id) =>
                        handlePickupLocationChange(day, id)
                      }
                      pickupListData={
                        pickupListByDayByLocation[day]?.[selectedLocation] ||
                        null
                      }
                      checkedMembers={checkedByDay[day] || {}}
                      onCheckToggle={(memberId) =>
                        handleCheckToggle(day, memberId)
                      }
                      pdfUrl={
                        selectedLocation
                          ? `/bakery/pdf/pickup-list/${year}/${week}/${day}/${selectedLocation}/`
                          : null
                      }
                      allPdfUrl={`/bakery/pdf/pickup-lists-all/${year}/${week}/${day}/`}
                      onEmail={() => {}}
                    />
                    <hr />

                    <div className="mb-3">
                      <SectionToggle
                        isOpen={isSectionOpen(`metrics-${day}`)}
                        onToggle={() => toggleSection(`metrics-${day}`)}
                        title="Präferenz-Zufriedenheit"
                        icon="favorite"
                      />
                      <p className="text-muted small mb-2">
                        Wie gut entspricht der Backplan den Mitgliederwünschen?
                      </p>
                      {isSectionOpen(`metrics-${day}`) &&
                        (isPlanLoading ? (
                          <div className="text-center py-3">
                            <BakerySpinner className="spinner-border-sm spinner-bakery-primary" />
                            <p className="mt-1 text-muted small">
                              Lade Daten...
                            </p>
                          </div>
                        ) : planFailed ? (
                          <LoadFailedAlert name="Daten des Backplans" />
                        ) : d.hasPlan ? (
                          <MetricsCard
                            key={appliedPlans}
                            preview={
                              preview && {
                                previewId: preview.previewId,
                                solutionIndex: preview.detail.solutionIndex,
                              }
                            }
                            year={year}
                            week={week}
                            deliveryDay={day}
                          />
                        ) : (
                          <p className="text-muted small text-center py-2">
                            Noch kein Backplan berechnet.
                          </p>
                        ))}
                    </div>
                    <hr />

                    <OvenPlanSection
                      isOpen={isSectionOpen(`oven-plan-${day}`)}
                      onToggle={() => toggleSection(`oven-plan-${day}`)}
                      isLoading={isPlanLoading}
                      loadFailed={
                        planFailed ||
                        (!hasPreview && ovenPlanFailedDays.includes(day))
                      }
                      displaySessions={d.displaySessions}
                      bakedOutsideOvenPlan={d.bakedOutsideOvenPlan}
                    />
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
