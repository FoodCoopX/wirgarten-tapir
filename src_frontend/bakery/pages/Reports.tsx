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
  const [previewByDay, setPreviewByDay] = useState<
    Record<number, SolverPreviewDetailResponse>
  >({});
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

  const handlePreviewDetail = (
    day: number,
    detail: SolverPreviewDetailResponse,
  ) => {
    setPreviewByDay((prev) => ({ ...prev, [day]: detail }));
  };

  const handleApplied = (day: number) => {
    const requestedFor = `${year}/${week}`;
    // Keep the preview until the applied plan has loaded, otherwise the old plan flashes up.
    void loadSolverResults().then(() => {
      if (isStale(requestedFor)) return;
      setPreviewByDay(({ [day]: _applied, ...otherDays }) => otherDays);
    });
    loadAllPickupLists();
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

  const selectionRef = useRef(`${year}/${week}`);
  const isStale = (requestedFor: string) =>
    selectionRef.current !== requestedFor;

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
    selectionRef.current = `${year}/${week}`;
    setPreviewByDay({});
    setBreadCountsByDay({});
    setStoveSessionsByDay({});
    setBreadsToBakeByDay({});
    setPickupListByDayByLocation({});
    setPickupListFailedDays([]);
    setOvenPlanFailedDays([]);
    setSelectedPickupLocationByDay({});
    setCheckedByDay({});
    void loadSolverResults();
    loadAllPickupLists();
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

  const loadSolverResults = () => {
    if (deliveryDays.length === 0 || allPickupLocations.length === 0)
      return Promise.resolve();
    const requestedFor = `${year}/${week}`;
    const sessionsLoaded = bakeryApi
      .bakeryBreadsPerPickupLocationPerWeekList({ year, deliveryWeek: week })
      .then((allBreadCounts) => {
        if (isStale(requestedFor)) return;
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

        return Promise.all(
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
        );
      })
      .then((sessionResults) => {
        if (isStale(requestedFor)) return;
        if (sessionResults) {
          const sessionsByDay: Record<number, StoveSessionGrouped[]> = {};
          sessionResults.forEach(({ day, sessions }) => {
            if (sessions.length > 0) sessionsByDay[day] = sessions;
          });
          setStoveSessionsByDay(sessionsByDay);
          setOvenPlanFailedDays(
            sessionResults.filter((r) => r.failed).map((r) => r.day),
          );
        }
      })
      .catch((error) => {
        if (isStale(requestedFor)) return;
        handleRequestError(error, "Fehler beim Laden der Backplanung");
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
            return { day, quantities };
          }),
      ),
    )
      .then((results) => {
        if (isStale(requestedFor)) return;
        const byDay: Record<number, Record<string, number>> = {};
        results.forEach(({ day, quantities }) => {
          byDay[day] = quantities;
        });
        setBreadsToBakeByDay(byDay);
      })
      .catch((error) => {
        if (isStale(requestedFor)) return;
        handleRequestError(error, "Fehler beim Laden der Backplanung");
      });

    return Promise.all([sessionsLoaded, breadsToBakeLoaded]);
  };

  const loadAllPickupLists = () => {
    const requestedFor = `${year}/${week}`;
    setPickupListLoadingByDay(
      deliveryDays.reduce((acc, day) => ({ ...acc, [day]: true }), {}),
    );
    Promise.all(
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
      if (isStale(requestedFor)) return;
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
    });
  };

  const computeDayData = (day: number) => {
    const preview = previewByDay[day];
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

    const displaySessions: StoveSessionGrouped[] = preview
      ? preview.stoveSessions.map((s) => ({
          session: s.session,
          layers: s.layers.map((l) => ({
            layer: l.layer,
            breadName: l.breadName || null,
            quantity: l.quantity,
          })),
        }))
      : daySessions;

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
      dayCounts,
      daySessions,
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
            const hasPreview = !!d.preview;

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
                      hasSavedPlan={
                        d.daySessions.length > 0 || d.dayCounts.length > 0
                      }
                      onPreviewDetail={(detail) =>
                        handlePreviewDetail(day, detail)
                      }
                      onApplied={() => handleApplied(day)}
                    />
                  </div>

                  <div className="card-body">
                    <BakingListSection
                      isOpen={isSectionOpen(`baking-list-${day}`)}
                      onToggle={() => toggleSection(`baking-list-${day}`)}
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
                      isLoading={pickupListLoadingByDay[day] || false}
                      loadFailed={pickupListFailedDays.includes(day)}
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
                        (d.displaySessions.length > 0 ? (
                          <MetricsCard
                            key={appliedPlans}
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
                      loadFailed={
                        !hasPreview && ovenPlanFailedDays.includes(day)
                      }
                      displaySessions={d.displaySessions}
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
