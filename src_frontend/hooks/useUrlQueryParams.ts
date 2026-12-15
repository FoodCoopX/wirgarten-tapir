import { useEffect, useState } from "react";

export type UrlQueryParamChanges = Record<string, string | undefined>;

export function useUrlQueryParams(): [
  URLSearchParams,
  (changes: UrlQueryParamChanges) => void,
] {
  const [params, setParams] = useState(
    () => new URLSearchParams(window.location.search),
  );

  useEffect(() => {
    const query = params.toString();
    window.history.replaceState(
      null,
      "",
      query ? `?${query}` : window.location.pathname,
    );
  }, [params]);

  function updateParams(changes: UrlQueryParamChanges) {
    setParams((previousParams) => {
      const newParams = new URLSearchParams(previousParams);
      for (const [key, value] of Object.entries(changes)) {
        if (value === undefined || value === "") {
          newParams.delete(key);
        } else {
          newParams.set(key, value);
        }
      }
      return newParams;
    });
  }

  return [params, updateParams];
}
